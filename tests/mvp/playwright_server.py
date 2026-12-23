"""Serve the real MVP with an offline Genlook transport for browser verification."""

import argparse
import json
from unittest.mock import patch

from mvp.providers import PROVIDER_DETAILS, ProviderError, load_provider
from mvp.server import make_server
from tests.mvp.test_genlook import (
    API_BASE, GENERATION_ID, IMAGE_ID, RESULT_URL, TEST_KEY,
    fixture_image, multipart_fields, response, status,
)


class OfflineGenlook:
    def __init__(self, *, require_reference_notes=False):
        self.generations = 0
        self.stage = "upload"
        self.require_reference_notes = require_reference_notes

    def open(self, request, timeout):
        method_and_url = request.get_method(), request.full_url
        key = request.get_header("X-api-key")
        if timeout <= 0:
            raise ProviderError("The browser-test transport deadline expired.")
        if self.stage == "upload" and method_and_url == ("POST", API_BASE + "/images/upload"):
            parts = multipart_fields(request)
            if (
                key == TEST_KEY
                and self._jpeg(parts, "file")
                and "crop" in parts
                and parts["crop"].get_payload(decode=True) == b"false"
            ):
                self.stage = "submit"
                return response({"imageId": IMAGE_ID})

        if self.stage == "submit" and method_and_url == ("POST", API_BASE + "/try-on"):
            parts = multipart_fields(request)
            if key == TEST_KEY and self._jpeg(parts, "product") and "data" in parts:
                payload = json.loads(parts["data"].get_payload(decode=True))
                person_ref = {"image": {"source": {"id": IMAGE_ID}}}
                product_sources = [{"source": {"fileKey": "product"}}]
                if payload["person"] == person_ref and payload["products"][0]["images"] == product_sources:
                    if self.require_reference_notes and self.generations == 0:
                        description = payload["products"][0]["description"]
                        if "maroon" not in description or "gold geometric" not in description:
                            raise ProviderError("The browser reference choices did not reach Genlook's product description.")
                    self.generations += 1
                    self.stage = "poll"
                    return status("PENDING")

        if self.stage == "poll" and method_and_url == ("GET", f"{API_BASE}/generations/{GENERATION_ID}"):
            if key == TEST_KEY:
                if self.generations % 2 == 0:
                    self.stage = "upload"
                    return status("FAILED")
                self.stage = "download"
                return status("COMPLETED", resultImageUrl=RESULT_URL)

        if self.stage == "download" and method_and_url == ("GET", RESULT_URL):
            if key is None and request.get_header("Authorization") is None:
                self.stage = "upload"
                return response(fixture_image("PNG", "green"), "image/png")

        raise ProviderError("An unexpected request was blocked by the offline test transport.")

    @staticmethod
    def _jpeg(parts, name):
        part = parts.get(name)
        return (
            part is not None
            and part.get_content_type() == "image/jpeg"
            and part.get_payload(decode=True).startswith(b"\xff\xd8\xff")
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--require-reference-notes", action="store_true")
    args = parser.parse_args()
    provider = load_provider({
        "MVP_PROVIDER": "genlook",
        "MVP_ENABLE_LIVE": "1",
        "GENLOOK_API_KEY": TEST_KEY,
    })
    transport = OfflineGenlook(require_reference_notes=args.require_reference_notes)
    mock_details = ("Genlook", "Offline browser test. Your uploads stay on this computer.")
    try:
        with patch("mvp.providers.build_opener", return_value=transport), patch.dict(
            PROVIDER_DETAILS, {"genlook": mock_details}
        ), make_server(args.port, provider=provider) as server:
            print(f"Offline Genlook browser test: http://127.0.0.1:{server.server_port}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
