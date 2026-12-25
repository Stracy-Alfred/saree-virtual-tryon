from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image

from mvp.genlook import GenlookAdapter
from mvp.providers import ProviderError


API_BASE = "https://api.genlook.app/tryon/v1"
RESULT_URL = "https://storage.googleapis.com/genlook-fixtures/preview.png?signature=synthetic"
IMAGE_ID = "ephemeral/customer/ttl-7d/acc_fixture/customer.jpeg"
GENERATION_ID = "cm8gen456xyz"
TEST_KEY = "gk_test_fixture_only"


def fixture_image(format, color):
    with Image.new("RGB", (8, 12), color) as image, BytesIO() as output:
        image.save(output, format)
        return output.getvalue()


def response(data, content_type="application/json"):
    if content_type == "application/json" and not isinstance(data, bytes):
        data = json.dumps(data).encode()
    reply = BytesIO(data)
    reply.headers = EmailMessage()
    reply.headers["Content-Type"] = content_type
    return reply


def multipart_fields(request):
    content_type = request.get_header("Content-type")
    message = BytesParser(policy=default).parsebytes(
        f"Content-Type: {content_type}\r\n\r\n".encode("ascii") + request.data
    )
    return {part.get_param("name", header="content-disposition"): part
            for part in message.iter_parts()}


def status(state, **fields):
    return response({
        "generationId": GENERATION_ID,
        "status": state,
        "createdAt": "2026-12-15T00:00:00.000Z",
        "updatedAt": "2026-12-15T00:00:01.000Z",
        **fields,
    })


class GenlookTests(unittest.TestCase):
    def setUp(self):
        opener = self.enterContext(patch("mvp.providers.build_opener"))
        self.open = opener.return_value.open
        self.sleep = self.enterContext(patch("mvp.genlook.sleep"))
        self.adapter = GenlookAdapter(TEST_KEY)
        self.person = fixture_image("JPEG", "blue")
        self.saree = fixture_image("JPEG", "red")
        self.preview = fixture_image("PNG", "green")

    def generate(self):
        return self.adapter.generate(self.person, self.saree)

    def set_replies(self, *replies):
        self.open.reset_mock()
        self.sleep.reset_mock()
        self.open.side_effect = [
            response({"imageId": IMAGE_ID}),
            response({"generationId": GENERATION_ID, "status": "PENDING"}),
            *replies,
        ]

    def requests(self):
        return [call.args[0] for call in self.open.call_args_list]

    def assert_safe_error(self, status_code):
        with self.assertRaises(ProviderError) as caught:
            self.generate()
        self.assertEqual(caught.exception.status, status_code)
        self.assertNotIn(TEST_KEY, str(caught.exception))
        self.assertNotIn("private fixture provider details", str(caught.exception))

    def test_sends_current_images_polls_once_per_second_and_downloads_without_key(self):
        self.set_replies(
            status("PENDING"),
            status("PROCESSING"),
            status("COMPLETED", resultImageUrl=RESULT_URL),
            response(self.preview, "image/png"),
        )
        self.assertEqual(self.generate(), (self.preview, "image/png"))
        upload, submit, *polls, download = self.requests()
        self.assertEqual((upload.get_method(), upload.full_url), ("POST", API_BASE + "/images/upload"))
        uploaded = multipart_fields(upload)
        self.assertEqual(set(uploaded), {"file", "crop"})
        self.assertEqual(uploaded["file"].get_content_type(), "image/jpeg")
        self.assertEqual(uploaded["file"].get_payload(decode=True), self.person)
        self.assertEqual(uploaded["crop"].get_payload(decode=True), b"false")

        self.assertEqual((submit.get_method(), submit.full_url), ("POST", API_BASE + "/try-on"))
        submitted = multipart_fields(submit)
        self.assertEqual(set(submitted), {"data", "product"})
        self.assertEqual(submitted["product"].get_content_type(), "image/jpeg")
        self.assertEqual(submitted["product"].get_payload(decode=True), self.saree)
        body = json.loads(submitted["data"].get_payload(decode=True))
        self.assertEqual(body["person"]["image"]["source"], {"id": IMAGE_ID})
        self.assertIs(body.get("mock", False), False)
        self.assertEqual(len(body["products"]), 1)
        product, = body["products"]
        self.assertEqual(product["images"], [{"source": {"fileKey": "product"}}])
        self.assertIn("saree", product["title"].lower())
        self.assertNotIn("externalId", product)

        self.assertEqual(len(polls), 3)
        for poll in polls:
            self.assertEqual((poll.get_method(), poll.full_url), ("GET", f"{API_BASE}/generations/{GENERATION_ID}"))
        self.assertGreaterEqual(self.sleep.call_count, 2)
        self.assertTrue(all(0 < call.args[0] <= 1 for call in self.sleep.call_args_list))
        for request in (upload, submit, *polls):
            self.assertEqual(request.get_header("X-api-key"), TEST_KEY)
        self.assertEqual((download.get_method(), download.full_url), ("GET", RESULT_URL))
        self.assertIsNone(download.get_header("X-api-key"))
        self.assertIsNone(download.get_header("Authorization"))

    def test_downloads_from_genlook_result_bucket_without_credentials(self):
        result_url = "https://genlook-cabin.storage.googleapis.com/fixtures/preview.png?signature=synthetic"
        self.set_replies(
            status("COMPLETED", resultImageUrl=result_url),
            response(self.preview, "image/png"),
        )
        self.assertEqual(self.generate(), (self.preview, "image/png"))
        upload, submit, poll, download = self.requests()
        self.assertEqual([request.get_method() for request in (upload, submit, poll, download)],
                         ["POST", "POST", "GET", "GET"])
        self.assertEqual(download.full_url, result_url)
        self.assertIsNone(download.get_header("X-api-key"))
        self.assertIsNone(download.get_header("Authorization"))

    def test_provider_failure_is_sanitized_and_never_resubmitted(self):
        self.set_replies(status("FAILED", errorCode="GENERATION_FAILED",
                                errorMessage="private fixture provider details"))
        self.assert_safe_error(502)
        self.assertEqual([request.get_method() for request in self.requests()], ["POST", "POST", "GET"])

    def test_payment_failure_is_sanitized_and_never_resubmitted(self):
        details = response({"message": "private fixture provider details"})
        self.open.side_effect = [
            response({"imageId": IMAGE_ID}),
            HTTPError(API_BASE + "/try-on", 402, "private fixture provider details", {}, details),
        ]
        self.assert_safe_error(402)
        self.assertTrue(details.closed)
        self.assertEqual([request.full_url for request in self.requests()],
                         [API_BASE + "/images/upload", API_BASE + "/try-on"])

    def test_credit_failure_in_polling_returns_safe_action_and_stops(self):
        self.set_replies(status("FAILED", errorCode="INSUFFICIENT_CREDITS",
                                errorMessage="private fixture provider details"))
        with self.assertLogs("mvp.genlook", level="WARNING"), self.assertRaises(ProviderError) as caught:
            self.generate()
        self.assertEqual(caught.exception.status, 402)
        self.assertIn("Check the account balance", str(caught.exception))
        self.assertNotIn("private fixture provider details", str(caught.exception))
        self.assertEqual([request.get_method() for request in self.requests()], ["POST", "POST", "GET"])

    def test_bad_upload_reply_stops_before_try_on(self):
        for bad_reply in ([], {}, {"imageId": 20}, {"imageId": ""}, b"{invalid json"):
            with self.subTest(bad_reply=bad_reply):
                self.open.reset_mock()
                self.open.side_effect = [response(bad_reply)]
                self.assert_safe_error(502)
                self.assertEqual([request.full_url for request in self.requests()], [API_BASE + "/images/upload"])

    def test_unsafe_generation_id_is_rejected_before_polling(self):
        for unsafe_id in (None, "", "../images/upload", "job?parameter=elsewhere"):
            with self.subTest(unsafe_id=unsafe_id):
                self.open.reset_mock()
                self.open.side_effect = [response({"imageId": IMAGE_ID}),
                                         response({"generationId": unsafe_id, "status": "PENDING"})]
                self.assert_safe_error(502)
                self.assertEqual(len(self.requests()), 2)

    def test_invalid_status_stops_before_download(self):
        for bad_status in ([], {}, {"generationId": "another-job", "status": "COMPLETED",
                                     "resultImageUrl": RESULT_URL},
                           {"generationId": GENERATION_ID, "status": "UNKNOWN"},
                           {"generationId": GENERATION_ID, "status": "COMPLETED"}):
            with self.subTest(bad_status=bad_status):
                self.set_replies(response(bad_status))
                self.assert_safe_error(502)
                self.assertEqual(len(self.requests()), 3)

    def test_unsafe_result_links_are_never_fetched(self):
        for url in (
            "http://storage.googleapis.com/image.png",
            "https://storage.googleapis.com.evil.example/image.png",
            "https://genlook-cabin.storage.googleapis.com.evil.example/image.png",
            "https://another-bucket.storage.googleapis.com/image.png",
            "https://genlook-cabin.storage.googleapis.com:8443/image.png",
            "https://evil.example@genlook-cabin.storage.googleapis.com/image.png",
            "https://storage.googleapis.com@evil.example/image.png",
            "https://evil.example@storage.googleapis.com/image.png",
            "https://storage.googleapis.com:8443/image.png",
            "https://storage.googleapis.com/image.png#fragment",
            "https://storage.googleapis.com/\nimage.png",
            "https://127.0.0.1/result.png",
        ):
            with self.subTest(url=url):
                self.set_replies(status("COMPLETED", resultImageUrl=url))
                self.assert_safe_error(502)
                self.assertEqual(len(self.requests()), 3)

    def test_wrong_content_type_is_not_returned_as_an_image(self):
        for media_type in ("text/html", "image/webp"):
            with self.subTest(media_type=media_type):
                self.set_replies(
                    status("COMPLETED", resultImageUrl=RESULT_URL),
                    response(b"private fixture provider details", media_type),
                )
                self.assert_safe_error(502)
                self.assertEqual(len(self.requests()), 4)

    def test_result_download_is_size_limited(self):
        self.set_replies(
            status("COMPLETED", resultImageUrl=RESULT_URL),
            response(self.preview, "image/png"),
        )
        with patch("mvp.genlook.MAX_RESULT_BYTES", 16):
            self.assert_safe_error(502)
        self.assertEqual(len(self.requests()), 4)

    def test_network_timeout_is_not_retried(self):
        self.open.side_effect = [response({"imageId": IMAGE_ID}), TimeoutError("private fixture provider details")]
        self.assert_safe_error(504)
        self.assertEqual([request.full_url for request in self.requests()],
                         [API_BASE + "/images/upload", API_BASE + "/try-on"])

    def test_poll_budget_expiry_prevents_further_network_calls(self):
        self.set_replies(status("PENDING"))
        elapsed = [0.0]

        def clock():
            return elapsed[0]

        def advance_past_deadline(_seconds):
            elapsed[0] = 91.0

        self.sleep.side_effect = advance_past_deadline
        with patch("mvp.genlook.monotonic", clock), patch("mvp.providers.monotonic", clock):
            self.assert_safe_error(504)
        self.assertEqual(len(self.requests()), 3)
