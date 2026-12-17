import base64
from io import BytesIO
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from mvp.providers import PROVIDER_DETAILS, ProviderError, load_provider


VERTEX_ENV = {
    "MVP_PROVIDER": "vertex",
    "MVP_ENABLE_LIVE": "1",
    "GOOGLE_CLOUD_PROJECT": "test-proj",
    "GOOGLE_CLOUD_LOCATION": "us-central1",
    "GOOGLE_CLOUD_ACCESS_TOKEN": "fixture",
}
VERTEX_URL = (
    "https://us-central1-aiplatform.googleapis.com/v1/projects/test-proj"
    "/locations/us-central1/publishers/google/models/virtual-try-on-001:predict"
)


class ProviderTests(unittest.TestCase):
    def test_only_supported_providers_are_advertised(self):
        self.assertEqual(set(PROVIDER_DETAILS), {"demo", "vertex", "genlook"})
        provider = load_provider({"MVP_PROVIDER": "unsupported"})
        self.assertFalse(provider.ready)
        self.assertEqual(provider.message, "Invalid server mode. Set MVP_PROVIDER to one of: demo, vertex, genlook.")

    @patch("mvp.providers.build_opener")
    def test_genlook_requires_a_server_key_and_live_opt_in(self, build_opener):
        for settings in (
            {"MVP_ENABLE_LIVE": "1"},
            {"MVP_ENABLE_LIVE": "1", "GENLOOK_API_KEY": "bad key"},
            {"GENLOOK_API_KEY": "fixture-key"},
        ):
            with self.subTest(settings=settings):
                provider = load_provider({"MVP_PROVIDER": "genlook", **settings})
                self.assertEqual(provider.mode, "genlook")
                self.assertFalse(provider.ready)
                with self.assertRaises(ProviderError) as caught:
                    provider.generate(b"person", b"saree")
                self.assertEqual(caught.exception.status, 503)
        build_opener.assert_not_called()

    @patch("mvp.providers.build_opener")
    def test_demo_bypasses_network_even_with_credentials(self, build_opener):
        provider = load_provider({**VERTEX_ENV, "MVP_PROVIDER": "demo"})
        data, mime = provider.generate(b"person", b"saree")
        self.assertEqual((provider.mode, mime), ("demo", "image/png"))
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        build_opener.assert_not_called()

    @patch("mvp.providers.build_opener")
    def test_live_requires_credentials_and_enable_gate(self, build_opener):
        for overrides in (
            {"GOOGLE_CLOUD_PROJECT": ""},
            {"GOOGLE_CLOUD_LOCATION": "bad.example"},
            {"GOOGLE_CLOUD_ACCESS_TOKEN": ""},
            {"GOOGLE_CLOUD_ACCESS_TOKEN": "invalid token"},
            {"MVP_ENABLE_LIVE": "0"},
        ):
            with self.subTest(overrides=overrides):
                provider = load_provider({**VERTEX_ENV, **overrides})
                self.assertEqual(provider.mode, "vertex")
                self.assertFalse(provider.ready)
                with self.assertRaises(ProviderError) as caught:
                    provider.generate(b"person", b"saree")
                self.assertEqual(caught.exception.status, 503)
        build_opener.assert_not_called()

    def test_vertex_contract_is_inline_single_prediction(self):
        result = {"predictions": [{"mimeType": "image/jpeg", "bytesBase64Encoded": "eQ=="}]}
        with patch("mvp.providers._post", return_value=result) as post:
            self.assertEqual(load_provider(VERTEX_ENV).generate(b"person", b"saree"), (b"y", "image/jpeg"))
        url, headers, payload = post.call_args.args
        self.assertEqual(url, VERTEX_URL)
        self.assertEqual(headers["Authorization"], "Bearer fixture")
        self.assertEqual(payload["parameters"], {"sampleCount": 1})
        instance = payload["instances"][0]
        self.assertEqual(base64.b64decode(instance["personImage"]["image"]["bytesBase64Encoded"]), b"person")
        self.assertEqual(base64.b64decode(instance["productImages"][0]["image"]["bytesBase64Encoded"]), b"saree")

    def test_missing_or_invalid_image_is_a_safe_error(self):
        for bad in ({}, {"predictions": []}, {"predictions": [
            {"bytesBase64Encoded": "not base64!", "mimeType": "image/png"}
        ]}):
            with (self.subTest(reply=bad), patch("mvp.providers._post", return_value=bad),
                  self.assertRaises(ProviderError) as caught):
                load_provider(VERTEX_ENV).generate(b"person", b"saree")
            self.assertEqual(caught.exception.status, 502)
            self.assertNotIn("not base64", str(caught.exception))

    @patch("mvp.providers.build_opener")
    def test_billing_and_quota_errors_are_safe_and_not_retried(self, build_opener):
        opener = build_opener.return_value
        for code, message in ((402, "billing"), (429, "quota")):
            with self.subTest(code=code):
                opener.reset_mock()
                response = BytesIO(b"private provider details")
                opener.open.side_effect = HTTPError(VERTEX_URL, code, "private reason", {}, response)
                with self.assertRaises(ProviderError) as caught:
                    load_provider(VERTEX_ENV).generate(b"person", b"saree")
                self.assertEqual(caught.exception.status, code)
                self.assertIn(message, str(caught.exception).lower())
                self.assertNotIn("private", str(caught.exception))
                self.assertTrue(response.closed)
                opener.open.assert_called_once()
                self.assertEqual(opener.open.call_args.args[0].get_method(), "POST")

    @patch("mvp.providers.build_opener")
    def test_transport_timeout_is_safe_and_not_retried(self, build_opener):
        opener = build_opener.return_value
        opener.open.side_effect = TimeoutError("private timeout details")
        with self.assertRaises(ProviderError) as caught:
            load_provider(VERTEX_ENV).generate(b"person", b"saree")
        self.assertEqual(caught.exception.status, 504)
        self.assertNotIn("private", str(caught.exception))
        opener.open.assert_called_once()
        self.assertGreater(opener.open.call_args.kwargs["timeout"], 0)
        self.assertLessEqual(opener.open.call_args.kwargs["timeout"], 90)
