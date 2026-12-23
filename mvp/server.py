"""Single request loopback demo server. Image data stays in request memory."""

import argparse
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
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
_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self' blob: data:; connect-src 'self'; "
    "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'none'"
)


class RequestError(ValueError):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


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

    def __init__(self, port, provider):
        self.provider = provider
        super().__init__((_HOST, port), LocalHandler)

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
        authority = f"{_HOST}:{self.server.server_port}"
        origins = self.headers.get_all("Origin", [])
        sites = self.headers.get_all("Sec-Fetch-Site", [])
        if (self.headers.get_all("Host") != [authority]
                or origins not in ([], [f"http://{authority}"])
                or sites not in ([], ["same-origin"], ["none"])):
            self._json(403, {"error": "Open the app using its local 127.0.0.1 address."})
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
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, value):
        self._send(status, "application/json; charset=utf-8", json.dumps(value).encode("utf-8"))

    def do_GET(self):
        provider = self.server.provider
        if self.path == "/api/status":
            name, notice = PROVIDER_DETAILS.get(provider.mode, ("Unavailable", "Provider unavailable."))
            status = {
                "mode": provider.mode,
                "ready": provider.ready,
                "message": provider.message,
                "provider_name": name,
                "notice": notice,
            }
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
        if (provider_mode != "demo" or "consent" in payload) and payload.get("consent") is not True:
            raise RequestError("Confirm permission to send both photos to the selected provider.", 400)
        return payload


def make_server(port=8000, provider=None):
    return LocalServer(port, load_provider() if provider is None else provider)


def main():
    parser = argparse.ArgumentParser(description="Run the Saree MVP on 127.0.0.1 only.")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        with make_server(args.port) as server:
            print(f"Saree MVP: http://{_HOST}:{server.server_port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, OverflowError):
        parser.exit(1, f"Could not start on 127.0.0.1:{args.port}. "
                       "Stop the old MVP server if it is still running, or choose a free port.\n")


if __name__ == "__main__":
    main()
