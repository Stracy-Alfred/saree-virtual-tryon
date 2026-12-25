import base64
from contextlib import redirect_stderr, redirect_stdout
import http.client
import io
import json
from secrets import token_urlsafe
import socket
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image

from mvp.server import LocalHandler, make_server
from mvp.images import normalize_upload
from tests.mvp.test_genlook import API_BASE, GENERATION_ID, IMAGE_ID, RESULT_URL, TEST_KEY, multipart_fields, response, status
from tests.mvp.test_server import encode, image_bytes


_HOSTNAME = "mvp-fixture.onrender.com"
_ORIGIN = f"https://{_HOSTNAME}"


def render_env(**changes):
    return {
        "MVP_DEPLOYMENT_MODE": "render",
        "MVP_PROVIDER": "demo",
        "MVP_ENABLE_LIVE": "0",
        "PORT": "10000",
        "RENDER_EXTERNAL_HOSTNAME": _HOSTNAME,
        "MVP_RENDER_PASSWORD": token_urlsafe(32),
    } | changes


def basic(user, password):
    return "Basic " + base64.b64encode(f"{user}:{password}".encode("ascii")).decode("ascii")


class RenderConfigurationTests(unittest.TestCase):
    def test_render_configuration_fails_before_binding_or_loading_provider(self):
        cases = (
            ("MVP_DEPLOYMENT_MODE", "remote", "local or render"),
            ("MVP_PROVIDER", None, "requires MVP_PROVIDER=demo"),
            ("MVP_PROVIDER", "genlook", "requires MVP_PROVIDER=demo"),
            ("MVP_PROVIDER", "vertex", "requires MVP_PROVIDER=demo"),
            ("MVP_ENABLE_LIVE", None, "requires MVP_PROVIDER=demo"),
            ("MVP_ENABLE_LIVE", "1", "requires MVP_PROVIDER=demo"),
            ("PORT", None, "valid PORT"),
            ("PORT", "0", "valid PORT"),
            ("PORT", "65536", "valid PORT"),
            ("PORT", "+8000", "valid PORT"),
            ("RENDER_EXTERNAL_HOSTNAME", None, "requires its default"),
            ("RENDER_EXTERNAL_HOSTNAME", "https://mvp.onrender.com", "requires its default"),
            ("RENDER_EXTERNAL_HOSTNAME", "mvp.onrender.com.attacker.test", "requires its default"),
            ("MVP_RENDER_PASSWORD", None, "MVP_RENDER_PASSWORD"),
            ("MVP_RENDER_PASSWORD", "private-invalid password", "MVP_RENDER_PASSWORD"),
        )
        with patch("mvp.server.LocalServer") as bind, patch("mvp.server.load_provider") as provider:
            for key, value, message in cases:
                with self.subTest(variable=key):
                    settings = render_env()
                    if value is None:
                        settings.pop(key)
                    else:
                        settings[key] = value
                    with self.assertRaisesRegex(ValueError, message) as failure:
                        make_server(env=settings)
                    self.assertNotIn("private-invalid", str(failure.exception))
            for overrides in ({"port": 8000}, {"provider": object()}):
                with self.assertRaisesRegex(ValueError, "takes its port from PORT"):
                    make_server(env=render_env(), **overrides)
            bind.assert_not_called()
            provider.assert_not_called()

    def test_local_profile_ignores_render_settings_and_uses_local_provider_configuration(self):
        settings = render_env(MVP_PROVIDER="genlook", MVP_ENABLE_LIVE="0", PORT="not-a-port")
        settings.pop("MVP_DEPLOYMENT_MODE")
        with make_server(port=0, env=settings) as server:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            self.assertIsNone(server.render)
            self.assertEqual(server.provider.mode, "genlook")
            self.assertFalse(server.provider.ready)

    def test_live_startup_requires_key_and_rejects_vertex_before_binding(self):
        with patch("mvp.server.LocalServer") as bind, patch("mvp.providers.build_opener") as outbound:
            for key in ("", "fixture invalid key"):
                with self.subTest(missing=not key):
                    settings = render_env(MVP_PROVIDER="genlook", MVP_ENABLE_LIVE="1", GENLOOK_API_KEY=key)
                    with self.assertRaisesRegex(ValueError, "server-side GENLOOK_API_KEY") as failure:
                        make_server(env=settings)
                    self.assertNotIn("fixture invalid key", str(failure.exception))
            with self.assertRaisesRegex(ValueError, "requires MVP_PROVIDER=demo"):
                make_server(env=render_env(MVP_PROVIDER="vertex", MVP_ENABLE_LIVE="1"))
            bind.assert_not_called()
            outbound.assert_not_called()


class RenderHttpTestCase(unittest.TestCase):
    mode = "demo"

    def setUp(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        live = self.mode == "genlook"
        self.settings = render_env(PORT=str(port), MVP_PROVIDER=self.mode, MVP_ENABLE_LIVE="1" if live else "0",
                                   GENLOOK_API_KEY=TEST_KEY if live else "fixture-unused-external-key")
        self.server = make_server(env=self.settings)
        self.addCleanup(self.server.server_close)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.authorization = basic("demo", self.settings["MVP_RENDER_PASSWORD"])

    def stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def request(self, method, path, *, body=None, auth=True, changes=None, extra=()):
        headers = {"Host": _HOSTNAME, "X-Forwarded-Proto": "https"}
        if auth:
            headers["Authorization"] = self.authorization
        if method == "POST":
            headers.update({"Origin": _ORIGIN, "Content-Type": "application/json",
                            "Content-Length": str(len(body or b""))})
        for key, value in (changes or {}).items():
            if value is None:
                headers.pop(key, None)
            else:
                headers[key] = value
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        try:
            connection.putrequest(method, path, skip_host=True)
            for key, value in (*headers.items(), *extra):
                connection.putheader(key, value)
            connection.endheaders(body)
            with connection.getresponse() as response:
                return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()


class RenderHttpTests(RenderHttpTestCase):
    def test_hosted_demo_serves_only_after_authentication(self):
        self.assertEqual(self.server.server_address, ("0.0.0.0", int(self.settings["PORT"])))
        for path in ("/", "/app.js", "/style.css", "/demo-person.png", "/demo-saree.png", "/api/status", "/healthz"):
            with self.subTest(path=path):
                status, headers, _ = self.request("GET", path, auth=False)
                self.assertEqual(status, 401)
                self.assertEqual(headers["WWW-Authenticate"], 'Basic realm="Saree Demo"')
                self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(self.request("GET", "/")[0], 200)
        status, headers, body = self.request("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["mode"], "demo")
        self.assertIs(json.loads(body)["upload_consent"], True)
        self.assertIn("processed on Render", json.loads(body)["notice"])
        self.assertEqual(headers["Referrer-Policy"], "same-origin")
        self.assertIn("Strict-Transport-Security", headers)
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_rejected_authentication_never_enters_upload_handling(self):
        for change, extra in (
            ({"Authorization": None}, ()),
            ({"Authorization": basic("operator", self.settings["MVP_RENDER_PASSWORD"])}, ()),
            ({"Authorization": basic("demo", "incorrect")}, ()),
            ({"Authorization": "Basic \xff"}, ()),
            ({"Authorization": "Bearer fixture"}, ()),
            ({}, (("Authorization", self.authorization),)),
        ):
            with self.subTest(case=tuple(change), duplicate=bool(extra)):
                with patch.object(LocalHandler, "_read_generation_request") as read_request:
                    status, headers, _ = self.request("POST", "/api/generate",
                                                      changes={"Content-Length": "1"} | change, extra=extra)
                    self.assertEqual(status, 401)
                    self.assertEqual(headers["Connection"], "close")
                    read_request.assert_not_called()

    def test_rejects_wrong_missing_and_duplicate_host_origin_and_proxy_headers(self):
        cases = (
            ({"Host": "other.onrender.com", "X-Forwarded-Host": _HOSTNAME}, ()),
            ({"Host": None}, ()),
            ({}, (("Host", _HOSTNAME),)),
            ({"Origin": None}, ()),
            ({"Origin": "null"}, ()),
            ({"Origin": "http://" + _HOSTNAME}, ()),
            ({"Origin": "https://other.onrender.com"}, ()),
            ({}, (("Origin", _ORIGIN),)),
            ({"Sec-Fetch-Site": "cross-site"}, ()),
            ({"Sec-Fetch-Site": "same-site"}, ()),
            ({"X-Forwarded-Proto": None}, ()),
            ({"X-Forwarded-Proto": "http"}, ()),
            ({}, (("X-Forwarded-Proto", "https"),)),
        )
        with patch.object(LocalHandler, "_read_generation_request") as read_request:
            for index, (change, extra) in enumerate(cases):
                with self.subTest(case=index):
                    status, headers, _ = self.request("POST", "/api/generate", changes=change, extra=extra)
                    self.assertEqual(status, 403)
                    self.assertNotIn("WWW-Authenticate", headers)
            read_request.assert_not_called()

    def test_authenticated_requests_keep_validation_and_use_offline_demo_without_logging(self):
        photos = {"person": encode(image_bytes("green", marked=True)),
                  "saree": encode(image_bytes("blue", png=False)), "drape": "nivi"}
        logs = io.StringIO()
        with (redirect_stdout(logs), redirect_stderr(logs),
              patch("mvp.providers.build_opener") as outbound):
            status, _, _ = self.request("POST", "/api/generate", changes={"Content-Type": "text/plain"})
            self.assertEqual(status, 415)
            status, _, _ = self.request("POST", "/api/generate", changes={"Content-Length": "40000000"})
            self.assertEqual(status, 413)
            for changes, expected in (({"mode": "genlook", "consent": True}, 409),
                                      ({}, 400), ({"consent": 1}, 400),
                                      ({"consent": True, "person": "not-an-image"}, 400),
                                      ({"consent": True}, 200)):
                with self.subTest(expected=expected):
                    payload = json.dumps(photos | changes).encode()
                    status, headers, body = self.request("POST", "/api/generate", body=payload)
                    self.assertEqual(status, expected)
                    self.assertEqual(headers["Cache-Control"], "no-store")
            outbound.assert_not_called()
        self.assertEqual(logs.getvalue(), "")
        result = json.loads(body)
        self.assertIs(result["demo"], True)
        self.assertTrue(base64.b64decode(result["image"], validate=True))
        for private in (self.authorization, self.settings["MVP_RENDER_PASSWORD"],
                        self.settings["GENLOOK_API_KEY"], photos["person"], photos["saree"]):
            self.assertNotIn(private.encode(), body)


class RenderGenlookHttpTests(RenderHttpTestCase):
    mode = "genlook"

    def setUp(self):
        # Mock the transport even when a test expects rejection before dispatch.
        factory = self.enterContext(patch("mvp.providers.build_opener"))
        self.open = factory.return_value.open
        self.open.side_effect = AssertionError("Unexpected outbound request")
        super().setUp()
        self.person = encode(image_bytes("green", marked=True))
        self.saree = encode(image_bytes("blue", png=False))

    def generate(self, **changes):
        payload = {"person": self.person, "saree": self.saree, "drape": "nivi", "mode": self.mode, "consent": True}
        http_status, headers, body = self.request("POST", "/api/generate", body=json.dumps(payload | changes).encode())
        self.assertEqual(headers["Cache-Control"], "no-store")
        return http_status, json.loads(body)

    def set_replies(self, *replies):
        self.open.side_effect = [response({"imageId": IMAGE_ID}),
                                 response({"generationId": GENERATION_ID, "status": "PENDING"}), *replies]

    def test_hosted_genlook_status_and_security_gates(self):
        self.assertEqual(self.request("GET", "/api/status", auth=False)[0], 401)
        self.assertEqual(self.request("POST", "/api/generate", auth=False)[0], 401)
        with patch("mvp.server.normalize_upload") as decode:
            self.assertEqual(self.request("POST", "/api/generate", changes={"Origin": "null"})[0], 403)
            self.assertEqual(self.request("POST", "/api/generate", changes={"Host": "wrong.onrender.com"})[0], 403)
            self.assertEqual(self.generate(consent=1)[0], 400)
            self.assertEqual(self.generate(mode="demo")[0], 409)
            decode.assert_not_called()
        http_status, _, raw = self.request("GET", "/api/status")
        self.assertEqual(http_status, 200)
        settings = json.loads(raw)
        self.assertEqual(settings["mode"], "genlook")
        self.assertIs(settings["ready"], True)
        self.assertIs(settings["upload_consent"], True)
        self.assertIs(settings["reference_notes"], True)
        self.assertIn("Render sends both uploads to Genlook", settings["notice"])
        self.assertNotIn(TEST_KEY.encode(), raw)
        self.open.assert_not_called()

    def test_full_workflow_returns_validated_provider_image_and_blocks_duplicate(self):
        self.set_replies(status("PROCESSING"), status("COMPLETED", resultImageUrl=RESULT_URL),
                         response(image_bytes("red", marked=True), "image/png"))
        logs = io.StringIO()
        with (patch("mvp.genlook.sleep"), redirect_stdout(logs), redirect_stderr(logs)):
            http_status, result = self.generate(reference_notes={"body_colour": "green"})
            self.assertEqual(self.generate(reference_notes={"body_colour": "green"})[0], 409)
        self.assertEqual(http_status, 200)
        self.assertEqual(set(result), {"image", "mime", "demo"})
        self.assertIs(result["demo"], False)
        self.assertEqual(result["mime"], "image/png")
        preview = base64.b64decode(result["image"], validate=True)
        self.assertNotIn(b"FAKE-PRIVATE-METADATA", preview)
        with Image.open(io.BytesIO(preview)) as image:
            self.assertEqual(image.getpixel((0, 0)), (255, 0, 0))
        upload, submit, poll, poll_again, download = [c.args[0] for c in self.open.call_args_list]
        poll_url = f"{API_BASE}/generations/{GENERATION_ID}"
        self.assertEqual([(r.get_method(), r.full_url) for r in (upload, submit, poll, poll_again, download)],
                         [("POST", API_BASE + "/images/upload"), ("POST", API_BASE + "/try-on"),
                          ("GET", poll_url), ("GET", poll_url), ("GET", RESULT_URL)])
        self.assertEqual(multipart_fields(upload)["file"].get_payload(decode=True),
                         normalize_upload(self.person, "person"))
        parts = multipart_fields(submit)
        self.assertEqual(parts["product"].get_payload(decode=True), normalize_upload(self.saree, "saree"))
        data = json.loads(parts["data"].get_payload(decode=True))
        self.assertNotIn("mock", data)
        self.assertIn("green", data["products"][0]["description"])
        self.assertEqual([r.get_header("X-api-key") for r in (upload, submit, poll, poll_again, download)],
                         [TEST_KEY, TEST_KEY, TEST_KEY, TEST_KEY, None])
        self.assertIsNone(download.get_header("Authorization"))
        self.assertEqual(logs.getvalue(), "")

    def test_insufficient_credits_are_actionable_and_do_not_repeat_submission(self):
        error = HTTPError(API_BASE + "/try-on", 402, "private fixture message", {}, io.BytesIO(b"private data"))
        self.open.side_effect = [response({"imageId": IMAGE_ID}), error]
        with self.assertLogs("mvp.genlook", level="WARNING") as logs:
            http_status, result = self.generate()
        self.assertEqual(http_status, 402)
        self.assertEqual(set(result), {"error"})
        self.assertIn("insufficient credits", result["error"])
        self.assertEqual(self.generate()[0], 409)
        self.assertEqual(self.open.call_count, 2)
        for value in (TEST_KEY, self.person, "private fixture message", "private data"):
            self.assertNotIn(value, " ".join(logs.output) + json.dumps(result))

    def test_submission_timeout_keeps_duplicate_guard(self):
        self.open.side_effect = [response({"imageId": IMAGE_ID}), TimeoutError()]
        self.assertEqual(self.generate()[0], 504)
        self.assertEqual(self.generate()[0], 409)
        self.assertEqual(self.open.call_count, 2)

    def test_invalid_provider_image_returns_error_without_demo_fallback(self):
        self.set_replies(status("COMPLETED", resultImageUrl=RESULT_URL), response(b"private-invalid-image", "image/png"))
        http_status, result = self.generate()
        self.assertEqual(http_status, 502)
        self.assertEqual(set(result), {"error"})
        self.assertNotIn("private-invalid-image", result["error"])
        self.assertEqual(self.open.call_count, 4)

    def test_duplicate_guard_expires_and_accepts_a_different_pair(self):
        failure = status("FAILED", errorCode="GENERATION_FAILED")
        with patch("mvp.server.time") as clock:
            clock.monotonic.return_value = 100.0
            self.set_replies(failure)
            with self.assertLogs("mvp.genlook", level="WARNING"):
                self.assertEqual(self.generate()[0], 502)
            self.assertEqual(self.generate()[0], 409)
            self.set_replies(status("FAILED", errorCode="GENERATION_FAILED"))
            with self.assertLogs("mvp.genlook", level="WARNING"):
                self.assertEqual(self.generate(saree=encode(image_bytes("yellow")))[0], 502)
            clock.monotonic.return_value = 400.0
            self.set_replies(status("FAILED", errorCode="GENERATION_FAILED"))
            with self.assertLogs("mvp.genlook", level="WARNING"):
                self.assertEqual(self.generate()[0], 502)
