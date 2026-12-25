"""Explicit server-side adapters for the local MVP. Network access is opt-in."""

import base64
import binascii
from dataclasses import dataclass, field
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
from time import monotonic
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


VERTEX_REGIONS = frozenset(
    "us-central1 us-east1 us-east4 us-east5 us-south1 us-west1 us-west4 "
    "northamerica-northeast1 europe-west1 europe-west4 europe-west8 europe-west9 "
    "europe-southwest1 europe-north1".split()
)
IMAGE_LIMIT = 10_000_000
RESPONSE_LIMIT = 15_000_000
TIMEOUT = 90
PROVIDER_DETAILS = {
    "demo": (
        "Demo mode",
        "Demo mode uses a sample illustration. Your uploads stay on this computer.",
    ),
    "vertex": (
        "Google Virtual Try-On",
        "Both images go to Google. Google Virtual Try-On has no Nivi control, so the drape may differ.",
    ),
    "genlook": (
        "Genlook",
        "Both images go to Genlook for processing. Nivi draping from one undraped saree photo is unverified.",
    ),
}


class ProviderError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Provider:
    mode: str
    message: str
    _generate: Callable[[bytes, bytes], tuple[bytes, str]] | None = field(
        default=None, repr=False
    )
    _conditioned: Callable[[bytes, bytes, str], tuple[bytes, str]] | None = field(
        default=None, repr=False
    )

    @property
    def ready(self):
        return self._generate is not None

    @property
    def supports_reference_notes(self):
        return self.ready and self.mode == "genlook" and self._conditioned is not None

    def generate(self, person, saree, *, reference_description=None):
        if self._generate is None:
            raise ProviderError(self.message, 503)
        if reference_description is not None:
            if not self.supports_reference_notes:
                raise ProviderError("Saree reference details are only supported in Genlook mode.", 400)
            return self._conditioned(person, saree, reference_description)
        return self._generate(person, saree)


def load_provider(env=None):
    settings = os.environ if env is None else env
    mode = settings.get("MVP_PROVIDER", "demo").strip().lower()
    if mode == "demo":
        return Provider("demo", "Demo mode. The preview is a sample illustration.", _demo)
    if mode == "genlook":
        key = settings.get("GENLOOK_API_KEY", "").strip()
        if not _credential(key):
            return Provider(mode, "Genlook is not configured. Set GENLOOK_API_KEY on the server.")
        if settings.get("MVP_ENABLE_LIVE") != "1":
            return Provider(mode, "Live requests are disabled. Enable them only after approval.")
        from .genlook import GenlookAdapter

        generate = GenlookAdapter(key).generate
        return Provider(mode, "Live mode sends both images to Genlook.", generate, _conditioned=generate)
    if mode != "vertex":
        modes = ", ".join(PROVIDER_DETAILS)
        return Provider("demo", f"Invalid server mode. Set MVP_PROVIDER to one of: {modes}.")

    project = settings.get("GOOGLE_CLOUD_PROJECT", "").strip()
    region = settings.get("GOOGLE_CLOUD_LOCATION", "").strip()
    token = settings.get("GOOGLE_CLOUD_ACCESS_TOKEN", "").strip()
    if (not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project)
            or region not in VERTEX_REGIONS or not _credential(token)):
        return Provider(mode, "Vertex is not configured. Set the project, supported region and access token on the server.")
    if settings.get("MVP_ENABLE_LIVE") != "1":
        return Provider(mode, "Live requests are disabled. Enable them only after approval.")

    def generate(person, saree):
        return _vertex(project, region, token, person, saree)

    return Provider(mode, "Live mode sends both images to Google Virtual Try-On.", generate)


def _credential(value):
    return bool(re.fullmatch(r"[!-~]{1,8192}", value))


def _demo(_person, _saree):
    path = Path(__file__).with_name("demo-result.png")
    try:
        return path.read_bytes(), "image/png"
    except OSError:
        raise ProviderError("The demo illustration is unavailable.", 500) from None


def _encoded(data):
    return base64.b64encode(data).decode("ascii")


def _vertex(project, region, token, person, saree):
    url = (f"https://{region}-aiplatform.googleapis.com/v1/projects/{project}"
           f"/locations/{region}/publishers/google/models/virtual-try-on-001:predict")
    payload = {
        "instances": [{
            "personImage": {"image": {"bytesBase64Encoded": _encoded(person)}},
            "productImages": [{"image": {"bytesBase64Encoded": _encoded(saree)}}],
        }],
        "parameters": {"sampleCount": 1},
    }
    answer = _post(url, {"Authorization": f"Bearer {token}"}, payload)
    try:
        image = answer["predictions"][0]
        return _image_result(image["bytesBase64Encoded"], image["mimeType"])
    except (KeyError, IndexError, TypeError):
        raise ProviderError("Vertex did not return an inline image.") from None


def _image_result(encoded, mime):
    if (mime not in ("image/jpeg", "image/png") or not isinstance(encoded, str)
            or len(encoded) > 4 * ((IMAGE_LIMIT + 2) // 3)):
        raise ProviderError("The provider returned an unsupported image.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ProviderError("The provider returned an unreadable image.") from None
    if not data or len(data) > IMAGE_LIMIT:
        raise ProviderError("The provider image falls outside the size limit.")
    return data, mime


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post(url, headers, payload):
    request_headers = {"Accept": "application/json", "Content-Type": "application/json", **headers}
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = Request(url, data, request_headers, method="POST")
    return _read_json(request, monotonic() + TIMEOUT)


def _read_json(request, deadline, *, on_http_error=None):
    data, _ = _read_response(request, deadline, RESPONSE_LIMIT, on_http_error=on_http_error)
    try:
        return json.loads(data)
    except (ValueError, RecursionError):
        raise ProviderError("Could not read the provider response.") from None


def _read_response(request, deadline, limit, *, content_types=(), on_http_error=None):
    # No ambient proxy, redirects or retries. No provider body/credentials in errors.
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        with opener.open(request, timeout=min(TIMEOUT, remaining)) as response:
            mime = None
            if content_types:
                mime = response.headers.get_content_type()
                if mime not in content_types:
                    raise ProviderError("The provider returned an unsupported image format.")
            received = bytearray()
            while len(received) <= limit:
                if monotonic() >= deadline:
                    raise TimeoutError
                chunk = response.read1(min(65536, limit + 1 - len(received)))
                if not chunk:
                    break
                received.extend(chunk)
            if monotonic() >= deadline:
                raise TimeoutError
            if len(received) > limit:
                raise ProviderError("The provider response exceeded the size limit.")
            return bytes(received), mime
    except HTTPError as error:
        code = error.code
        try:
            message = on_http_error(error) if on_http_error is not None else None
        finally:
            try:
                error.close()
            except OSError:
                # Keep the original HTTP status if closing a failed response also fails.
                pass
        if code in (401, 403):
            raise ProviderError(message or "The provider refused access. Check the server credentials and permissions.") from None
        if code == 402:
            raise ProviderError(
                message or "The provider reports that payment is required. Check billing for the selected project.", 402
            ) from None
        if code == 429:
            raise ProviderError("The provider rate or quota limit was reached.", 429) from None
        if code in (408, 504):
            raise ProviderError("The provider timed out.", 504) from None
        raise ProviderError(message or "The provider could not complete this request.") from None
    except TimeoutError:
        raise ProviderError("The provider timed out.", 504) from None
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise ProviderError("The provider timed out.", 504) from None
        raise ProviderError("Could not reach the provider.") from None
    except (OSError, ValueError, HTTPException):
        raise ProviderError("Could not read the provider response.") from None
