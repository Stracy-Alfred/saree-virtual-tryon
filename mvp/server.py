"""Single-request MVP server. Image data stays in request memory."""

import argparse
import base64
from collections import OrderedDict
from dataclasses import dataclass, field
from hashlib import sha256
from hmac import digest
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
from secrets import compare_digest, token_bytes
import socket
import time

from .images import ImageError, MAX_UPLOAD_ENCODED, normalize_result, normalize_upload
from .providers import PROVIDER_DETAILS, ProviderError, load_provider
from .reference_conditioning import describe_reference_notes

_HOST = "127.0.0.1"
_STATIC = Path(__file__).with_name("static")
_ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/demo-person.png": ("demo-person.png", "image/png"),
    "/demo-saree.png": ("demo-saree.png", "image/png"),
}
_MAX_BODY = 2 * MAX_UPLOAD_ENCODED + 1024
_SOCKET_TIMEOUT = 5
_BODY_DEADLINE = 10
_MAX_REQUEST_HEADERS = 16_384
_GENLOOK_DUPLICATE_SECONDS = 300
_MAX_RECENT_GENLOOK_REQUESTS = 256
_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self' blob: data:; connect-src 'self'; "
    "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'none'"
)


class RequestError(ValueError):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class RenderSettings:
    port: int
    hostname: str
    credential_digest: bytes = field(repr=False)

    @classmethod
    def from_env(cls, settings):
        selection = (settings.get("MVP_PROVIDER"), settings.get("MVP_ENABLE_LIVE"))
        if selection not in (("demo", "0"), ("genlook", "1")):
            raise ValueError("Render requires MVP_PROVIDER=demo with MVP_ENABLE_LIVE=0, "
                             "or MVP_PROVIDER=genlook with MVP_ENABLE_LIVE=1.")
        port = settings.get("PORT", "")
        if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
            raise ValueError("Render requires a valid PORT.")
        hostname = settings.get("RENDER_EXTERNAL_HOSTNAME", "")
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com", hostname):
            raise ValueError("Render requires its default onrender.com hostname.")
        password = settings.get("MVP_RENDER_PASSWORD", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", password):
            raise ValueError("Render requires a 32–128 character URL-safe MVP_RENDER_PASSWORD.")
        token = base64.b64encode(f"demo:{password}".encode("ascii"))
        return cls(int(port), hostname, sha256(token).digest())

    def authorizes(self, values):
        if len(values) != 1:
            return False
        scheme, _, token = values[0].partition(" ")
        return (scheme.lower() == "basic" and token.isascii()
                and compare_digest(sha256(token.encode("ascii")).digest(), self.credential_digest))


def _unique_object(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError("duplicate key")
        values[key] = value
    return values


class LocalServer(HTTPServer):
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")
    allow_reuse_port = False

    def __init__(self, port, provider, *, render=None):
        self.provider = provider
        self.render = render
        self._request_key = token_bytes(32)
        self._recent_genlook_requests = OrderedDict()
        super().__init__((_HOST if render is None else "0.0.0.0", port), LocalHandler)

    def reserve_genlook_request(self, person, saree, reference_description):
        if self.render is None or self.provider.mode != "genlook":
            return
        inputs = sha256(person).digest() + sha256(saree).digest() + (reference_description or "").encode("utf-8")
        fingerprint = digest(self._request_key, inputs, "sha256")
        now = time.monotonic()
        recent = self._recent_genlook_requests
        # This HTTPServer processes requests serially. Keep only bounded, expiring fingerprints.
        while recent and next(iter(recent.values())) <= now:
            recent.popitem(last=False)
        if fingerprint in recent:
            raise RequestError("A matching Genlook request was started recently. "
                               "Check the Genlook dashboard before submitting again.", 409)
        if len(recent) >= _MAX_RECENT_GENLOOK_REQUESTS:
            raise RequestError("Hosted Genlook is temporarily at its request limit. Try again in a few minutes.", 429)
        recent[fingerprint] = now + _GENLOOK_DUPLICATE_SECONDS

    def server_bind(self):
        # On Windows SO_REUSEADDR can let a second listener share an active port.
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        # No exception, path, credentials or metadata logging. Connection is closed by the server.
        return


class LocalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "SareeLocalMVP"
    sys_version = ""

    def setup(self):
        self.request.settimeout(_SOCKET_TIMEOUT)
        super().setup()

    def log_message(self, *args):
        return

    def send_error(self, code, message=None, explain=None):
        self._json(code, {"error": "The request could not be accepted."})

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.request_version not in ("HTTP/1.0", "HTTP/1.1"):
            self._json(400, {"error": "Use HTTP/1.0 or HTTP/1.1."})
            return False
        if sum(len(key) + len(value) + 4 for key, value in self.headers.items()) > _MAX_REQUEST_HEADERS:
            self._json(431, {"error": "Request headers are too large."})
            return False
        render = self.server.render
        if render is None:
            authority = f"{_HOST}:{self.server.server_port}"
            allowed_origins = ([], [f"http://{authority}"])
        else:
            authority = render.hostname
            https_origin = [f"https://{authority}"]
            allowed_origins = (https_origin,) if self.command == "POST" else ([], https_origin)
        origins = self.headers.get_all("Origin", [])
        sites = self.headers.get_all("Sec-Fetch-Site", [])
        if (self.headers.get_all("Host") != [authority]
                or origins not in allowed_origins
                or sites not in ([], ["same-origin"], ["none"])):
            message = ("Open the app using its local 127.0.0.1 address." if render is None else
                       "Open the app at its configured Render HTTPS address.")
            self._json(403, {"error": message})
            return False
        if render is not None and self.headers.get_all("X-Forwarded-Proto") != ["https"]:
            self._json(403, {"error": "Use the Render HTTPS address."})
            return False
        if render is not None and not render.authorizes(self.headers.get_all("Authorization", [])):
            self._json(401, {"error": "Sign in to the hosted app."})
            return False
        return True

    def _send(self, status, content_type, data):
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        # The hosted browser POST must retain its same-origin Origin header.
        self.send_header("Referrer-Policy", "no-referrer" if self.server.render is None else "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if self.server.render is not None:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
            if status == 401:
                self.send_header("WWW-Authenticate", 'Basic realm="Saree Demo"')
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, value):
        self._send(status, "application/json; charset=utf-8", json.dumps(value).encode("utf-8"))

    def do_GET(self):
        provider = self.server.provider
        if self.path == "/api/status":
            name, notice = PROVIDER_DETAILS.get(provider.mode, ("Unavailable", "Provider unavailable."))
            if self.server.render is not None:
                if provider.mode == "genlook":
                    notice = ("Render sends both uploads to Genlook for AI processing. "
                              "Use approved test images. Nivi draping from one undraped saree photo is unverified.")
                else:
                    notice = "Use demo images or approved test fixtures. Inputs are processed on Render for a sample illustration."
            status = {
                "mode": provider.mode,
                "ready": provider.ready,
                "message": provider.message,
                "provider_name": name,
                "notice": notice,
            }
            if self.server.render is not None:
                status["upload_consent"] = True
            if getattr(provider, "supports_reference_notes", False):
                status["reference_notes"] = True
            self._json(200, status)
        elif self.path in _ROUTES:
            name, mime = _ROUTES[self.path]
            try:
                data = (_STATIC / name).read_bytes()
            except FileNotFoundError:
                self._json(404, {"error": "This local app file is unavailable."})
                return
            self._send(200, mime, data)
        else:
            self._json(404, {"error": "That page does not exist."})

    def do_POST(self):
        if self.path != "/api/generate":
            self._json(404, {"error": "That page does not exist."})
            return
        provider = self.server.provider
        if not provider.ready:
            self._json(503, {"error": provider.message})
            return
        try:
            body = self._read_generation_request()
            reference_description = None
            if "reference_notes" in body:
                if not getattr(provider, "supports_reference_notes", False):
                    raise RequestError("Saree reference details are only supported in Genlook mode.", 400)
                try:
                    reference_description = describe_reference_notes(body["reference_notes"])
                except ValueError as err:
                    raise RequestError(str(err), 400) from None
            person = normalize_upload(body.pop("person"), "person")
            saree = normalize_upload(body.pop("saree"), "saree")
            self.server.reserve_genlook_request(person, saree, reference_description)
            if reference_description is None:
                output, mime = provider.generate(person, saree)
            else:
                output, mime = provider.generate(person, saree, reference_description=reference_description)
            try:
                output, mime = normalize_result(output, mime)
            except ImageError:
                raise RequestError("The provider did not return a valid JPG or PNG result.", 502) from None
            answer = {
                "image": base64.b64encode(output).decode("ascii"),
                "mime": mime,
                "demo": provider.mode == "demo",
            }
        except (ImageError, RequestError, ProviderError) as err:
            self._json(err.status, {"error": str(err)})
        except TimeoutError:
            self._json(408, {"error": "The upload timed out. Try again."})
        except Exception:
            self._json(500, {"error": "The image could not be processed. Try again."})
        else:
            self._json(200, answer)

    def _read_generation_request(self):
        if (self.headers.get_all("Transfer-Encoding")
                or self.headers.get_all("Expect")
                or self.headers.get_all("Content-Encoding")):
            raise RequestError("Compressed, chunked or continued uploads are unsupported.", 400)
        if (len(self.headers.get_all("Content-Type", [])) != 1
                or self.headers.get_content_type() != "application/json"):
            raise RequestError("Send the two photos as a JSON request from the app.", 415)
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or re.fullmatch(r"[0-9]{1,9}", lengths[0]) is None:
            raise RequestError("The upload requires one valid content length.", 400)
        length = int(lengths[0])
        if length > _MAX_BODY:
            raise RequestError("The upload exceeds the request size limit.", 413)
        deadline = time.monotonic() + _BODY_DEADLINE
        raw = bytearray()
        while len(raw) < length:
            remaining_time = deadline - time.monotonic()
            if remaining_time <= 0:
                raise TimeoutError
            self.request.settimeout(min(_SOCKET_TIMEOUT, remaining_time))
            chunk = self.rfile.read1(min(64 * 1024, length - len(raw)))
            if not chunk:
                raise RequestError("The upload ended before both photos arrived.", 400)
            raw.extend(chunk)
        self.request.settimeout(_SOCKET_TIMEOUT)
        try:
            payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        except (ValueError, RecursionError):
            raise RequestError("The upload request is invalid.", 400) from None
        required = {"person", "saree", "drape"}
        allowed = required | {"mode", "consent", "reference_notes"}
        if type(payload) is not dict or not required <= payload.keys() <= allowed:
            raise RequestError("Provide one full-body photo and one saree photo.", 400)
        if payload["drape"] != "nivi":
            raise RequestError("Select Nivi draping.", 400)
        provider_mode = self.server.provider.mode
        expected_mode = payload.get("mode", "demo")
        if provider_mode not in PROVIDER_DETAILS or expected_mode != provider_mode:
            raise RequestError("The processing mode changed. Refresh the page and try again.", 409)
        if payload.get("consent") is not True:
            if self.server.render is not None:
                message = ("Confirm permission to send both images through Render to Genlook." if provider_mode == "genlook"
                           else "Confirm permission to send both images to the hosted Demo.")
                raise RequestError(message, 400)
            if provider_mode != "demo" or "consent" in payload:
                raise RequestError("Confirm permission to send both photos to the selected provider.", 400)
        return payload


def make_server(port=None, provider=None, *, env=None):
    settings = os.environ if env is None else env
    mode = settings.get("MVP_DEPLOYMENT_MODE", "local")
    if mode == "local":
        local_provider = load_provider(settings) if provider is None else provider
        return LocalServer(8000 if port is None else port, local_provider)
    if mode != "render":
        raise ValueError("MVP_DEPLOYMENT_MODE must be local or render.")
    if port is not None or provider is not None:
        raise ValueError("Render takes its port from PORT and its provider from the environment.")
    render = RenderSettings.from_env(settings)
    hosted_provider = load_provider(settings)
    if not hosted_provider.ready:
        raise ValueError("Render Genlook requires a valid server-side GENLOOK_API_KEY.")
    return LocalServer(render.port, hosted_provider, render=render)


def main():
    parser = argparse.ArgumentParser(description="Run the Saree MVP locally or in authenticated Render mode.")
    parser.add_argument("--port", type=int, help="Local port. Defaults to 8000.")
    args = parser.parse_args()
    try:
        server = make_server(args.port)
    except ValueError as error:
        parser.error(str(error))
    except (OSError, OverflowError):
        if os.environ.get("MVP_DEPLOYMENT_MODE") == "render":
            parser.exit(1, "Could not start the Render listener. Check PORT.\n")
        port = 8000 if args.port is None else args.port
        parser.exit(1, f"Could not start on 127.0.0.1:{port}. "
                    "Stop the old MVP server if it is still running, or choose a free port.\n")
    try:
        with server:
            url = (f"http://{_HOST}:{server.server_port}" if server.render is None else
                   f"https://{server.render.hostname}")
            print(f"Saree MVP: {url}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
