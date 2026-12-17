"""Regression checks for privacy-safe Genlook diagnostics. All I/O is mocked."""

from email.message import Message
from http.client import HTTPResponse
from io import BufferedReader, BytesIO
import json
from socket import SocketIO, socket
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from mvp.genlook import GenlookAdapter
from mvp.providers import ProviderError


API_BASE = "https://api.genlook.app/tryon/v1"
GENERATION_ID = "fixture-generation"
RESULT_URL = "https://storage.googleapis.com/test-fixture/result.png?signature=fixture-private-signature"
KEY = "fixture-private-api-key"
PERSON = b"fixture-private-person-bytes"
SAREE = b"fixture-private-saree-bytes"
PRIVATE_MESSAGE = "fixture-private-message and fixture@example.invalid"
PRIVATE_HEADER = "fixture-private-header"


class TrackedBody(BytesIO):
    def __init__(self, value):
        super().__init__(value)
        self.read_sizes = []

    def read(self, size=-1):
        self.read_sizes.append(size)
        return super().read(size)

    def read1(self, size=-1):
        return self.read(size)


def _json_response(**fields):
    return BytesIO(json.dumps(fields).encode("utf-8"))


def _http_failure(url, status, body, *, length=None, media_type="application/json"):
    body_stream = TrackedBody(body)
    headers = Message()
    headers["Content-Type"] = media_type
    headers["Content-Length"] = str(len(body) if length is None else length)
    headers["Authorization"] = PRIVATE_HEADER
    return HTTPError(url, status, PRIVATE_MESSAGE, headers, body_stream), body_stream


def _prior_responses():
    return (
        _json_response(imageId="fixture-image"),
        _json_response(generationId=GENERATION_ID, status="PENDING"),
        _json_response(generationId=GENERATION_ID, status="COMPLETED", resultImageUrl=RESULT_URL),
    )


class GenlookDiagnosticsTests(unittest.TestCase):
    def _generate_failure(self, replies, stage, upstream_status, code, *, expected_status=502):
        with patch("mvp.providers.build_opener") as factory:
            opened = factory.return_value.open
            opened.side_effect = replies
            with self.assertLogs("mvp.genlook", level="WARNING") as capture:
                with self.assertRaises(ProviderError) as err:
                    GenlookAdapter(KEY).generate(PERSON, SAREE)
            self.assertEqual(opened.call_count, len(replies))
            self.assertLessEqual(sum(
                call.args[0].full_url == API_BASE + "/try-on"
                for call in opened.call_args_list
            ), 1)

        self.assertEqual(err.exception.status, expected_status)
        self.assertEqual(len(capture.records), 1)
        message = capture.records[0].getMessage()
        self.assertIn(f"stage={stage}", message)
        self.assertIn(f"upstream_status={upstream_status}", message)
        self.assertIn(f"error_code={code}", message)
        self.assertIsNone(capture.records[0].exc_info)
        for value in (KEY, PERSON.decode(), SAREE.decode(), PRIVATE_MESSAGE, PRIVATE_HEADER,
                      RESULT_URL, "fixture-private-signature", "fixture@example.invalid"):
            self.assertNotIn(value, message)
            self.assertNotIn(value, str(err.exception))
        return str(err.exception)

    def test_customer_upload_reports_recognized_code_without_private_response_fields(self):
        raw = json.dumps({
            "code": "PERSON_IMAGE_TOO_SMALL", "message": PRIVATE_MESSAGE,
            "details": {"key": KEY, "image": PERSON.decode(), "url": RESULT_URL},
        }).encode("utf-8")
        error, body = _http_failure(API_BASE + "/images/upload", 400, raw)
        message = self._generate_failure([error], "customer_upload", 400, "PERSON_IMAGE_TOO_SMALL")
        self.assertIn("photo", message.lower())
        self.assertTrue(body.closed)
        self.assertTrue(body.read_sizes)
        self.assertTrue(all(0 < size <= 4097 for size in body.read_sizes))

    def test_try_on_submission_reports_recognized_code_without_retry(self):
        raw = b'{"code":"MISSING_REQUIRED_CLASSIFICATION"}'
        error, body = _http_failure(API_BASE + "/try-on", 422, raw)
        self._generate_failure([_prior_responses()[0], error],
                               "try_on_submission", 422, "MISSING_REQUIRED_CLASSIFICATION")
        self.assertTrue(body.closed)

    def test_poll_http_failure_reports_upstream_status(self):
        error, body = _http_failure(API_BASE + "/generations/" + GENERATION_ID, 404, b"{}")
        self._generate_failure([*_prior_responses()[:2], error], "generation_poll", 404, "UNKNOWN")
        self.assertTrue(body.closed)

    def test_failed_generation_is_distinguished_from_an_http_failure(self):
        failed = _json_response(generationId=GENERATION_ID, status="FAILED",
                                errorCode="GENERATION_FAILED", errorMessage=PRIVATE_MESSAGE)
        self._generate_failure([*_prior_responses()[:2], failed],
                               "generation_poll", "unknown", "GENERATION_FAILED")

    def test_download_redirect_and_forbidden_failures_ignore_storage_bodies(self):
        for status in (302, 403):
            with self.subTest(status=status):
                error, body = _http_failure(RESULT_URL, status, b'{"code":"PERSON_IMAGE_TOO_SMALL"}')
                message = self._generate_failure([*_prior_responses(), error],
                                                 "result_download", status, "UNKNOWN")
                self.assertNotIn("credentials", message.lower())
                self.assertTrue(body.closed)
                self.assertEqual(body.read_sizes, [])

    def test_malformed_non_object_or_unrecognized_error_bodies_are_redacted(self):
        for raw in (b"{broken", b'["PERSON_IMAGE_TOO_SMALL"]',
                    b'{"code":{"nested":"PERSON_IMAGE_TOO_SMALL"}}',
                    json.dumps({"code": KEY, "message": PRIVATE_MESSAGE}).encode("utf-8")):
            with self.subTest(raw=raw[:12]):
                error, body = _http_failure(API_BASE + "/images/upload", 400, raw)
                self._generate_failure([error], "customer_upload", 400, "UNKNOWN")
                self.assertTrue(body.closed)

    def test_oversized_error_body_is_closed_without_reading(self):
        raw = json.dumps({"code": "PERSON_IMAGE_TOO_SMALL", "message": "x" * 8192}).encode("utf-8")
        error, body = _http_failure(API_BASE + "/images/upload", 400, raw)
        self._generate_failure([error], "customer_upload", 400, "UNKNOWN")
        self.assertEqual(body.read_sizes, [])
        self.assertTrue(body.closed)

    def test_chunked_error_body_is_closed_without_reading(self):
        error, body = _http_failure(API_BASE + "/images/upload", 400,
                                    b'{"code":"PERSON_IMAGE_TOO_SMALL"}')
        error.headers["Transfer-Encoding"] = "chunked"
        self._generate_failure([error], "customer_upload", 400, "UNKNOWN")
        self.assertEqual(body.read_sizes, [])
        self.assertTrue(body.closed)

    def test_error_body_timeout_preserves_original_upstream_status(self):
        headers = BytesIO(
            b"HTTP/1.1 400 Bad Request\r\nContent-Type: application/json\r\nContent-Length: 32\r\n\r\n"
        )
        connection = Mock(spec=socket)

        def recv_into(buffer):
            data = headers.read(len(buffer))
            if not data:
                raise TimeoutError(PRIVATE_MESSAGE)
            buffer[:len(data)] = data
            return len(data)

        connection.recv_into.side_effect = recv_into
        connection.makefile.return_value = BufferedReader(SocketIO(connection, "rb"))
        response = HTTPResponse(connection)
        response.begin()
        error = HTTPError(API_BASE + "/images/upload", 400, PRIVATE_MESSAGE, response.headers, response)
        with (patch("mvp.genlook.monotonic", side_effect=[42.0, 131.875, 131.875]),
              patch("mvp.providers.monotonic", return_value=42.0)):
            self._generate_failure([error], "customer_upload", 400, "UNKNOWN")
        connection.settimeout.assert_called_once_with(0.125)
        self.assertTrue(response.closed)


if __name__ == "__main__":
    unittest.main()
