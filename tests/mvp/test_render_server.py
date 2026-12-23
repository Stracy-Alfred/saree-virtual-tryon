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

from mvp.server import LocalHandler, make_server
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


class RenderHttpTests(unittest.TestCase):
    def setUp(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.settings = render_env(PORT=str(port), GENLOOK_API_KEY="fixture-unused-external-key")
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
