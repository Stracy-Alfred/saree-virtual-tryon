"""Genlook REST adapter for the try-on MVP."""

from email.message import Message
from functools import partial
from http.client import HTTPException, HTTPResponse
from io import BytesIO
import json
import logging
import re
from socket import socket
from time import monotonic, sleep
from urllib.parse import urlsplit
from urllib.request import Request
from uuid import uuid4

from .images import MAX_RESULT_BYTES
from .providers import TIMEOUT, ProviderError, _read_json, _read_response
from .reference_conditioning import REFERENCE_DESCRIPTION


_API_URL = "https://api.genlook.app/tryon/v1"
_IMAGE_TYPES = ("image/jpeg", "image/png")
_RESULT_HOSTS = frozenset({"storage.googleapis.com", "genlook-cabin.storage.googleapis.com"})
_POLL_INTERVAL = 1
_GENERATION_ID = re.compile(r"[A-Za-z0-9_-]{1,256}")
_LOGGER = logging.getLogger(__name__)
_ERROR_BODY_BYTES = 4096
_ERROR_BODY_SECONDS = 0.25
_CREDITS_MESSAGE = "Genlook reports insufficient credits. Check the account balance in the Genlook dashboard."
_STAGE_MESSAGES = {
    "customer_upload": "Genlook could not upload the customer photo. Check the photo before trying again.",
    "try_on_submission": "Genlook could not submit the try-on. Check the saree photo and the server diagnostic.",
    "generation_poll": "Genlook could not check the preview status. Check the dashboard before starting another try-on.",
    "result_download": "Genlook could not download the preview image. Check the dashboard before starting another try-on.",
}
_PHOTO_CODES = frozenset({
    "INVALID_IMAGE", "UNSUPPORTED_IMAGE_TYPE", "PERSON_IMAGE_TOO_SMALL",
    "PERSON_TOO_FAR", "PERSON_IMAGE_BLANK", "NO_PERSON_DETECTED", "FILE_TOO_LARGE",
})
_ERROR_CODES = _PHOTO_CODES | frozenset({
    "MISSING_API_KEY", "INVALID_API_KEY", "FORBIDDEN", "VALIDATION_FAILED",
    "PRODUCT_IMAGES_REQUIRED", "CUSTOMER_IMAGE_REQUIRED", "FILE_REQUIRED",
    "MULTIPART_FILE_NOT_FOUND", "INVALID_IMAGE_INPUT", "CUSTOMER_IMAGE_FETCH_FAILED",
    "PRODUCT_IMAGE_FETCH_FAILED", "MISSING_REQUIRED_CLASSIFICATION",
    "CONTENT_POLICY_VIOLATION", "MULTI_PRODUCT_NOT_SUPPORTED", "INSUFFICIENT_CREDITS",
    "API_KEY_LIMIT_REACHED", "QUOTA_EXCEEDED", "RATE_LIMITED", "PRODUCT_NOT_FOUND",
    "GENERATION_NOT_FOUND", "GENERATION_FAILED", "GENERATION_TIMEOUT",
})


class GenlookAdapter:
    def __init__(self, key: str):
        self._key = key

    def generate(self, person: bytes, saree: bytes, reference_description: str | None = None) -> tuple[bytes, str]:
        deadline = monotonic() + TIMEOUT
        upload = _multipart_request(
            "/images/upload", self._key, {"crop": "false"}, file_field="file", image=person
        )
        uploaded = _read_json(
            upload, deadline, on_http_error=partial(_report_http_error, "customer_upload", deadline)
        )
        image_id = uploaded.get("imageId") if isinstance(uploaded, dict) else None
        if not isinstance(image_id, str) or not image_id.strip() or len(image_id) > 4096:
            raise ProviderError("Genlook did not confirm the customer photo upload.")

        # The product photo remains the source of truth. Confirmed details are extra context.
        description = REFERENCE_DESCRIPTION
        if reference_description:
            description += " " + reference_description
        payload = {
            "products": [{
                "title": "Undraped saree",
                "description": description,
                "images": [{"source": {"fileKey": "product"}}],
            }],
            "person": {"image": {"source": {"id": image_id}}},
        }
        submission = _multipart_request(
            "/try-on", self._key, {"data": json.dumps(payload)}, file_field="product", image=saree
        )
        submitted = _read_json(
            submission, deadline, on_http_error=partial(_report_http_error, "try_on_submission", deadline)
        )
        generation_id = submitted.get("generationId") if isinstance(submitted, dict) else None
        if not isinstance(generation_id, str) or not _GENERATION_ID.fullmatch(generation_id):
            raise ProviderError("Genlook did not return a valid generation ID.")

        result_url = self._wait_for_result(generation_id, deadline)
        # Signed storage URLs need no Genlook credential. The transport disallows redirects.
        request = Request(result_url, headers={"Accept": ", ".join(_IMAGE_TYPES)})
        data, mime = _read_response(
            request, deadline, MAX_RESULT_BYTES, content_types=_IMAGE_TYPES,
            on_http_error=partial(_report_http_error, "result_download", deadline),
        )
        if not data or mime is None:
            raise ProviderError("Genlook returned an empty image.")
        return data, mime

    def _wait_for_result(self, generation_id: str, deadline: float) -> str:
        request = Request(
            f"{_API_URL}/generations/{generation_id}",
            headers={"x-api-key": self._key, "Accept": "application/json"},
        )
        while True:
            if monotonic() >= deadline:
                raise ProviderError("Genlook did not finish before the local timeout.", 504)
            status = _read_json(
                request, deadline, on_http_error=partial(_report_http_error, "generation_poll", deadline)
            )
            if not isinstance(status, dict) or status.get("generationId") != generation_id:
                raise ProviderError("Genlook returned an invalid generation status.")
            state = status.get("status")
            if state == "COMPLETED":
                return _validated_result_url(status.get("resultImageUrl"))
            if state == "FAILED":
                code = _known_code(status.get("errorCode"))
                _log_failure("generation_poll", None, code)
                if code == "INSUFFICIENT_CREDITS":
                    raise ProviderError(_CREDITS_MESSAGE, 402)
                message = _actionable_message("generation_poll", code) or "Genlook could not complete the try-on."
                raise ProviderError(message)
            if state not in ("PENDING", "PROCESSING"):
                raise ProviderError("Genlook returned an invalid generation status.")
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ProviderError("Genlook did not finish before the local timeout.", 504)
            sleep(min(_POLL_INTERVAL, remaining))


def _known_code(value):
    return value if isinstance(value, str) and value in _ERROR_CODES else "UNKNOWN"


def _log_failure(stage, status, code):
    upstream_status = status if type(status) is int and 100 <= status <= 599 else "unknown"
    _LOGGER.warning("Genlook request failed stage=%s upstream_status=%s error_code=%s", stage, upstream_status, code)


def _actionable_message(stage, code):
    if code in _PHOTO_CODES:
        if stage == "customer_upload":
            return "Genlook rejected the customer photo. Use a clear, full-body photo."
        if stage == "try_on_submission":
            return "Genlook rejected an input photo. Check the customer and saree photos."
    if code == "MISSING_REQUIRED_CLASSIFICATION":
        return "Genlook needs a different saree photo. Check the required garment view before trying again."
    return None


def _report_http_error(stage, deadline, error):
    # Storage errors may contain private data from the signed request.
    code = "UNKNOWN" if stage == "result_download" else _http_error_code(error, deadline)
    _log_failure(stage, error.code, code)
    if stage != "result_download" and error.code == 402:
        return _CREDITS_MESSAGE
    if stage != "result_download" and error.code in (401, 403):
        return None
    return _actionable_message(stage, code) or _STAGE_MESSAGES[stage]


def _http_error_code(error, deadline):
    try:
        headers = error.headers
        if not isinstance(headers, Message) or headers.get_content_type() != "application/json":
            return "UNKNOWN"
        lengths = headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,4}", lengths[0]):
            return "UNKNOWN"
        length = int(lengths[0])
        if not 0 < length <= _ERROR_BODY_BYTES or headers.get_all("Transfer-Encoding"):
            return "UNKNOWN"
        if headers.get("Content-Encoding", "identity").strip().lower() != "identity":
            return "UNKNOWN"

        stream = error.fp
        connection = None
        if isinstance(stream, HTTPResponse):
            # The non-chunked CPython response uses one bounded socket read per read1.
            # Chunk framing and streams without an enforceable socket timeout are skipped.
            if stream.chunked or stream.length != length:
                return "UNKNOWN"
            connection = getattr(getattr(getattr(stream, "fp", None), "raw", None), "_sock", None)
            if not isinstance(connection, socket):
                return "UNKNOWN"
        elif not isinstance(stream, BytesIO):
            return "UNKNOWN"

        cutoff = min(deadline, monotonic() + _ERROR_BODY_SECONDS)
        payload = bytearray()
        while len(payload) < length:
            remaining = cutoff - monotonic()
            if remaining <= 0:
                return "UNKNOWN"
            if connection is not None:
                connection.settimeout(remaining)
            chunk = stream.read1(length - len(payload))
            if not chunk or len(chunk) > length - len(payload):
                return "UNKNOWN"
            payload.extend(chunk)
        if monotonic() >= cutoff:
            return "UNKNOWN"
        body = json.loads(payload)
        return _known_code(body.get("code")) if isinstance(body, dict) else "UNKNOWN"
    except (OSError, HTTPException, ValueError, TypeError, RecursionError):
        # Diagnostic extraction must not replace the original HTTP failure.
        return "UNKNOWN"


def _multipart_request(path, key, fields, *, file_field, image):
    boundary = uuid4().hex
    parts = []
    for name, value in fields.items():
        prefix = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
        parts.extend((prefix.encode("ascii"), value.encode("utf-8"), b"\r\n"))
    prefix = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
        'filename="image.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'
    )
    parts.extend((prefix.encode("ascii"), image, f"\r\n--{boundary}--\r\n".encode("ascii")))
    return Request(
        _API_URL + path,
        data=b"".join(parts),
        headers={
            "Accept": "application/json",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "x-api-key": key,
        },
        method="POST",
    )


def _validated_result_url(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[!-~]{1,8192}", value)
        or "\\" in value
        or "#" in value
    ):
        raise ProviderError("Genlook returned an invalid result URL.")
    try:
        parts = urlsplit(value)
    except ValueError:
        raise ProviderError("Genlook returned an invalid result URL.") from None
    if parts.scheme != "https" or parts.netloc not in _RESULT_HOSTS or not parts.path.strip("/"):
        raise ProviderError("Genlook returned an unsupported result URL.")
    return value
