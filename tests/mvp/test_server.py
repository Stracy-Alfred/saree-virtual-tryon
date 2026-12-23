import base64
from contextlib import redirect_stderr, redirect_stdout
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image, PngImagePlugin

from mvp.server import make_server
from mvp.images import ImageError, normalize_upload
from mvp.providers import load_provider


def image_bytes(colour, size=(24, 32), *, png=True, marked=False):
    with Image.new("RGB", size, colour) as image, io.BytesIO() as buffer:
        if png:
            metadata = PngImagePlugin.PngInfo()
            if marked:
                metadata.add_text("Author", "FAKE-PRIVATE-METADATA")
            image.save(buffer, format="PNG", pnginfo=metadata)
        else:
            image.save(buffer, format="JPEG")
        return buffer.getvalue()


def encode(value):
    return base64.b64encode(value).decode("ascii")


class FakeProvider:
    mode = "demo"
    ready = True
    message = "Demo provider for the test."

    def __init__(self):
        self.inputs = []
        self.output = image_bytes("red")

    def generate(self, person, saree):
        self.inputs.append((person, saree))
        if isinstance(self.output, Exception):
            raise self.output
        return self.output, "image/png"


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeProvider()
        self.server = make_server(port=0, provider=self.provider)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.port = self.server.server_address[1]
        self.person = image_bytes("green", marked=True)
        self.saree = image_bytes("blue", png=False)

    def stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=2)
        self.server.server_close()
        self.assertFalse(self.thread.is_alive())

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            with conn.getresponse() as response:
                return response.status, dict(response.getheaders()), json.loads(response.read())
        finally:
            conn.close()

    def post(self, *, headers=None, **changes):
        payload = {"person": encode(self.person), "saree": encode(self.saree), "drape": "nivi"}
        payload.update(changes)
        default_headers = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}"}
        return self.request("POST", "/api/generate", json.dumps(payload), default_headers | (headers or {}))

    def test_startup_status_and_no_cache(self):
        status, headers, data = self.request("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(data, {
            "mode": "demo", "ready": True, "message": self.provider.message,
            "provider_name": "Demo mode",
            "notice": "Demo mode uses a sample illustration. Your uploads stay on this computer.",
        })
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_a_second_mvp_cannot_listen_on_the_same_port(self):
        with self.assertRaises(OSError):
            with make_server(port=self.port, provider=self.provider):
                pass

    def test_demo_post_validates_inputs_and_strips_metadata_before_provider(self):
        status, headers, data = self.post()
        self.assertEqual(status, 200)
        self.assertIs(data["demo"], True)
        self.assertEqual(data["mime"], "image/png")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(len(self.provider.inputs), 1)
        for original in self.provider.inputs[0]:
            with Image.open(io.BytesIO(original)) as decoded:
                self.assertEqual(decoded.format, "JPEG")
                self.assertEqual(decoded.size, (24, 32))
                self.assertNotIn("exif", decoded.info)
                self.assertNotIn("icc_profile", decoded.info)
                self.assertNotIn(b"FAKE-PRIVATE-METADATA", original)
        with Image.open(io.BytesIO(base64.b64decode(data["image"], validate=True))) as output:
            self.assertEqual(output.getpixel((0, 0)), (255, 0, 0))

    def test_invalid_payloads_never_reach_provider(self):
        for sample in (
            {"person": "{}"},
            {"person": encode(b"GIF89a")},
            {"person": encode(self.person[:-20])},
            {"person": encode(image_bytes("green", (4097, 2)))},
            {"drape": "unapproved"},
            {"extra": "unexpected"},
        ):
            with self.subTest(sample=list(sample)):
                status, _, data = self.post(**sample)
                self.assertIn(status, (400, 413))
                self.assertIsInstance(data["error"], str)
        self.assertEqual(self.provider.inputs, [])

    def test_missing_config_never_calls_provider(self):
        self.server.provider = load_provider({"MVP_PROVIDER": "vertex", "MVP_ENABLE_LIVE": "1"})
        with (patch("mvp.server.LocalHandler._read_generation_request") as read_upload,
              patch("mvp.providers.build_opener") as build_opener):
            _, _, settings = self.request("GET", "/api/status")
            self.assertFalse(settings["ready"])
            status, _, data = self.request("POST", "/api/generate")
            self.assertEqual(status, 503)
            self.assertEqual(data["error"], settings["message"])
            self.assertIn("not configured", data["error"])
            read_upload.assert_not_called()
            build_opener.assert_not_called()

    def test_live_dispatch_requires_matching_mode_and_boolean_consent(self):
        self.provider.mode = "vertex"
        for args, expected in (
            ({}, 409),
            ({"mode": "demo", "consent": True}, 409),
            ({"mode": "unknown", "consent": True}, 409),
            ({"mode": "vertex"}, 400),
            ({"mode": "vertex", "consent": False}, 400),
            ({"mode": "vertex", "consent": 1}, 400),
        ):
            with self.subTest(args=args):
                self.assertEqual(self.post(**args)[0], expected)
        self.assertEqual(self.provider.inputs, [])
        status, _, data = self.post(mode="vertex", consent=True)
        self.assertEqual(status, 200)
        self.assertFalse(data["demo"])
        self.assertEqual(len(self.provider.inputs), 1)

    def test_demo_rejects_explicitly_mismatched_provider(self):
        self.assertEqual(self.post(mode="vertex")[0], 409)
        self.assertEqual(self.provider.inputs, [])
        self.assertEqual(self.post(mode="demo")[0], 200)

    def test_invalid_live_image_is_rejected_without_echoing_bytes(self):
        self.provider.mode = "vertex"
        self.provider.output = b"fixture output is not a PNG"
        status, _, data = self.post(mode="vertex", consent=True)
        self.assertEqual(status, 502)
        self.assertNotIn("fixture output", data["error"])

    def test_vertex_full_http_flow_uses_mocked_transport_and_keeps_data_out_of_logs(self):
        config = {
            "MVP_PROVIDER": "vertex",
            "MVP_ENABLE_LIVE": "1",
            "GOOGLE_CLOUD_PROJECT": "test-proj",
            "GOOGLE_CLOUD_LOCATION": "us-central1",
            "GOOGLE_CLOUD_ACCESS_TOKEN": "fixture-token",
        }
        self.server.provider = load_provider(config)
        reply = {"predictions": [{
            "mimeType": "image/png", "bytesBase64Encoded": encode(image_bytes("red", marked=True)),
        }]}
        logs = io.StringIO()
        with (patch("mvp.providers.build_opener") as build_opener,
              redirect_stdout(logs), redirect_stderr(logs)):
            opener = build_opener.return_value
            opener.open.return_value = io.BytesIO(json.dumps(reply).encode("utf-8"))
            _, _, data = self.request("GET", "/api/status")
            self.assertTrue(data["ready"])
            self.assertEqual(data["mode"], "vertex")
            self.assertEqual(data["provider_name"], "Google Virtual Try-On")
            self.assertIn("no Nivi control", data["notice"])
            self.assertEqual(set(data), {"mode", "ready", "message", "provider_name", "notice"})
            self.assertNotIn("fixture-token", json.dumps(data))
            self.assertEqual(self.post(mode="vertex")[0], 400)
            opener.open.assert_not_called()

            status, headers, result = self.post(mode="vertex", consent=True)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertFalse(result["demo"])
            self.assertEqual(result["mime"], "image/png")
            preview = base64.b64decode(result["image"], validate=True)
            self.assertNotIn(b"FAKE-PRIVATE-METADATA", preview)
            with Image.open(io.BytesIO(preview)) as decoded:
                self.assertEqual(decoded.getpixel((0, 0)), (255, 0, 0))
            opener.open.assert_called_once()
            request = opener.open.call_args.args[0]
            self.assertEqual(request.get_method(), "POST")
            self.assertEqual(request.get_header("Authorization"), "Bearer fixture-token")
            self.assertNotIn(b"fixture-token", request.data)
        self.assertEqual(logs.getvalue(), "")

    def test_genlook_consent_gates_processing_and_keeps_credentials_and_result_url_server_side(self):
        self.server.provider = load_provider({
            "MVP_PROVIDER": "genlook", "MVP_ENABLE_LIVE": "1", "GENLOOK_API_KEY": "fixture-genlook-key",
        })
        image_id = "ephemeral/customer/ttl-7d/fixture.jpeg"
        generation_id = "fixture-genlook-id"
        result_url = "https://storage.googleapis.com/fixture/output.png?temporary=fixture"
        replies = [
            io.BytesIO(json.dumps(value).encode("utf-8")) for value in (
                {"imageId": image_id},
                {"generationId": generation_id, "status": "PENDING"},
                {"generationId": generation_id, "status": "COMPLETED", "resultImageUrl": result_url},
            )
        ]
        image_response = io.BytesIO(image_bytes("red", marked=True))
        image_response.headers = http.client.HTTPMessage()
        image_response.headers["Content-Type"] = "image/png"
        logs = io.StringIO()
        with (patch("mvp.providers.build_opener") as factory,
              redirect_stdout(logs), redirect_stderr(logs)):
            opener = factory.return_value
            opener.open.side_effect = [*replies, image_response]
            _, _, config = self.request("GET", "/api/status")
            self.assertEqual(config["mode"], "genlook")
            self.assertEqual(config["provider_name"], "Genlook")
            self.assertTrue(config["ready"])
            self.assertNotIn("fixture-genlook-key", json.dumps(config))
            self.assertEqual(self.post(mode="vertex", consent=True)[0], 409)
            self.assertEqual(self.post(mode="genlook")[0], 400)
            self.assertEqual(self.post(mode="genlook", consent=1)[0], 400)
            factory.assert_not_called()

            status, headers, result = self.post(mode="genlook", consent=True)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(set(result), {"demo", "mime", "image"})
            self.assertIs(result["demo"], False)
            self.assertEqual(result["mime"], "image/png")
            preview = base64.b64decode(result["image"], validate=True)
            self.assertNotIn(b"FAKE-PRIVATE-METADATA", preview)
            with Image.open(io.BytesIO(preview)) as decoded:
                self.assertEqual(decoded.getpixel((0, 0)), (255, 0, 0))
            requests = [call.args[0] for call in opener.open.call_args_list]
            self.assertEqual([req.get_method() for req in requests], ["POST", "POST", "GET", "GET"])
            self.assertEqual([req.get_header("X-api-key") for req in requests], ["fixture-genlook-key"] * 3 + [None])
            self.assertEqual(requests[-1].full_url, result_url)
        self.assertEqual(logs.getvalue(), "")

    def test_genlook_diagnostics_stay_server_side_and_browser_gets_a_safe_action(self):
        key = "fixture-genlook-secret"
        self.server.provider = load_provider({
            "MVP_PROVIDER": "genlook", "MVP_ENABLE_LIVE": "1", "GENLOOK_API_KEY": key,
        })
        private_value = "fixture-private-message"
        payload = json.dumps({"code": "INVALID_IMAGE", "message": private_value}).encode("utf-8")
        headers = http.client.HTTPMessage()
        headers["Content-Type"] = "application/json"
        headers["Content-Length"] = str(len(payload))
        headers["X-Private"] = key
        body = io.BytesIO(payload)
        error = HTTPError(
            "https://api.genlook.app/tryon/v1/images/upload", 400, private_value, headers, body,
        )
        with (patch("mvp.providers.build_opener") as factory,
              self.assertLogs("mvp.genlook", level="WARNING") as logs):
            opener = factory.return_value
            opener.open.side_effect = error
            status, result_headers, result = self.post(mode="genlook", consent=True)
        self.assertEqual(status, 502)
        self.assertEqual(result_headers["Cache-Control"], "no-store")
        self.assertEqual(set(result), {"error"})
        self.assertIn("customer photo", result["error"].lower())
        self.assertEqual(len(logs.output), 1)
        self.assertIn("customer_upload", logs.output[0])
        self.assertIn("400", logs.output[0])
        self.assertIn("INVALID_IMAGE", logs.output[0])
        for hidden in (private_value, key, "api.genlook.app", "INVALID_IMAGE"):
            self.assertNotIn(hidden, json.dumps(result))
        for hidden in (private_value, key, "api.genlook.app", "X-Private"):
            self.assertNotIn(hidden, logs.output[0])
        self.assertTrue(body.closed)
        opener.open.assert_called_once()

    def test_rejects_external_host_origin_and_bad_content_type(self):
        for header, value, expected in (
            ("Host", "example.org", 403),
            ("Origin", "https://example.org", 403),
            ("Content-Type", "text/plain", 415),
        ):
            with self.subTest(header=header):
                # These checks reject from headers. Avoid racing a second socket write against the 403/415 close.
                headers = {"Content-Type": "application/json", "Content-Length": "0",
                           "Origin": f"http://127.0.0.1:{self.port}"}
                headers[header] = value
                self.assertEqual(self.request("POST", "/api/generate", headers=headers)[0], expected)
        self.assertEqual(self.provider.inputs, [])

    def test_declared_size_and_duplicate_fields_rejected(self):
        big = {"Content-Type": "application/json", "Content-Length": "40000000"}
        self.assertEqual(self.request("POST", "/api/generate", b"", big)[0], 413)
        duplicate = b'{"person":"a","person":"b","saree":"c","drape":"nivi"}'
        status, _, _ = self.request("POST", "/api/generate", duplicate, {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertEqual(self.provider.inputs, [])

    def test_transparent_normalisation_uses_white_background(self):
        with Image.new("RGBA", (12, 12), (0, 0, 0, 0)) as im, io.BytesIO() as buffer:
            im.save(buffer, format="PNG")
            self.assertEqual(self.post(person=encode(buffer.getvalue()))[0], 200)
        with Image.open(io.BytesIO(self.provider.inputs[0][0])) as image:
            self.assertEqual(image.getpixel((0, 0)), (255, 255, 255))

    def test_failures_hide_internal_details_and_no_server_result_path(self):
        for provider_output in (RuntimeError("PRIVATE-TRACE-MARKER"), b"not an image"):
            with self.subTest(output=type(provider_output).__name__):
                self.provider.output = provider_output
                status, _, data = self.post()
                self.assertIn(status, (500, 502))
                self.assertNotIn("PRIVATE-TRACE-MARKER", data["error"])
        self.assertEqual(self.request("GET", "/api/output")[0], 404)

    def test_generated_output_has_no_author_metadata_and_temp_dir_stays_empty(self):
        self.provider.output = image_bytes("red", marked=True)
        old_dir = tempfile.tempdir
        with tempfile.TemporaryDirectory() as scratch:
            try:
                tempfile.tempdir = scratch
                status, _, data = self.post()
            finally:
                tempfile.tempdir = old_dir
            self.assertEqual(status, 200)
            self.assertEqual(list(Path(scratch).iterdir()), [])
        self.assertNotIn(b"FAKE-PRIVATE-METADATA", base64.b64decode(data["image"]))


class PngBoundaryTests(unittest.TestCase):
    def test_png_metadata_is_stripped_before_decoder(self):
        with Image.new("RGB", (24, 32), "green") as image, io.BytesIO() as buffer:
            exif = Image.Exif()
            exif[274] = 6
            image.save(buffer, format="PNG", exif=exif)
            raw = buffer.getvalue()
        self.assertIn(b"eXIf", raw)
        real_open = Image.open
        admitted = []

        def observe(stream, *args, **kwargs):
            admitted.append(stream.getvalue())
            return real_open(stream, *args, **kwargs)

        with patch("mvp.images.Image.open", side_effect=observe):
            output = normalize_upload(encode(raw), "person")
        self.assertEqual(len(admitted), 2)
        self.assertTrue(all(b"eXIf" not in content for content in admitted))
        with real_open(io.BytesIO(output)) as image:
            self.assertEqual(image.size, (24, 32))

    def test_png_animation_never_reaches_decoder(self):
        with (Image.new("RGB", (24, 32), "green") as first,
              Image.new("RGB", (24, 32), "blue") as second, io.BytesIO() as buffer):
            first.save(buffer, format="PNG", save_all=True, append_images=[second])
            raw = buffer.getvalue()
        self.assertIn(b"acTL", raw)
        with patch("mvp.images.Image.open") as decoder:
            with self.assertRaisesRegex(ImageError, "single frame"):
                normalize_upload(encode(raw), "person")
        decoder.assert_not_called()


if __name__ == "__main__":
    unittest.main()
