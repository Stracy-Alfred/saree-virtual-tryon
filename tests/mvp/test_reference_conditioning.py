import http.client
import json
import threading
import unittest
from unittest.mock import patch

from mvp.genlook import GenlookAdapter
from mvp.providers import load_provider
from mvp.reference_conditioning import REFERENCE_DESCRIPTION, describe_reference_notes
from mvp.server import make_server
from tests.mvp.test_genlook import (
    API_BASE, GENERATION_ID, IMAGE_ID, RESULT_URL, TEST_KEY,
    fixture_image, multipart_fields, response, status,
)
from tests.mvp.test_server import encode, image_bytes


class ReferenceNotesTests(unittest.TestCase):
    def test_confirmed_regions_produce_only_confirmed_details(self):
        text = describe_reference_notes({
            "body_colour": "green", "pallu_colour": "magenta", "body_motif": "tree",
            "body_motif_colour": "gold", "edge_a_border": "absent",
        })
        self.assertIn("fabric body shows green", text)
        self.assertIn("gold tree", text)
        self.assertIn("pallu shows magenta", text)
        self.assertIn("long fabric edge on the left of the product photo", text)
        self.assertIn("No border on the fully visible reference edge A", text)
        self.assertNotIn("edge B", text)
        self.assertIsNone(describe_reference_notes({}))

    def test_unsupported_or_ungrounded_notes_are_rejected(self):
        for notes in ([], None, {"body_colour": "blue with instruction"}, {"extra_prompt": "x"},
                      {"edge_b_border": True}, {"body_motif_colour": "silver"},
                      {"body_motif": "none", "body_motif_colour": "silver"}):
            with self.subTest(notes=notes), self.assertRaises(ValueError):
                describe_reference_notes(notes)

    def test_no_notes_still_guides_the_actual_genlook_request(self):
        person = fixture_image("JPEG", "blue")
        saree = fixture_image("JPEG", "red")
        result = fixture_image("PNG", "green")
        with patch("mvp.providers.build_opener") as opener:
            transport = opener.return_value.open
            transport.side_effect = [response({"imageId": IMAGE_ID}), response({"generationId": GENERATION_ID}),
                                     status("COMPLETED", resultImageUrl=RESULT_URL), response(result, "image/png")]
            self.assertEqual(GenlookAdapter(TEST_KEY).generate(person, saree), (result, "image/png"))
        submitted = multipart_fields(transport.call_args_list[1].args[0])
        payload = json.loads(submitted["data"].get_payload(decode=True))
        self.assertEqual(payload["products"][0]["description"], REFERENCE_DESCRIPTION)
        self.assertIn("visible fabric", payload["products"][0]["description"])
        self.assertEqual(submitted["product"].get_payload(decode=True), saree)


class ReferenceNotesHTTPTests(unittest.TestCase):
    def setUp(self):
        provider = load_provider({"MVP_PROVIDER": "genlook", "MVP_ENABLE_LIVE": "1", "GENLOOK_API_KEY": TEST_KEY})
        self.server = make_server(port=0, provider=provider)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.thread.start()
        self.addCleanup(self.stop_server)
        opener = self.enterContext(patch("mvp.providers.build_opener"))
        self.transport = opener.return_value.open

    def stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=2)
        self.server.server_close()
        self.assertFalse(self.thread.is_alive())

    def send(self, method, path, **fields):
        body = None
        headers = {}
        if method == "POST":
            payload = {"person": encode(image_bytes("green")), "saree": encode(image_bytes("blue")),
                       "mode": self.server.provider.mode, "drape": "nivi", "consent": True}
            payload.update(fields)
            body = json.dumps(payload)
            headers = {"Content-Type": "application/json"}
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        try:
            connection.request(method, path, body=body, headers=headers)
            with connection.getresponse() as reply:
                return reply.status, json.loads(reply.read())
        finally:
            connection.close()

    def test_capability_and_http_submission_pass_confirmed_notes(self):
        mode, details = self.send("GET", "/api/status")
        self.assertEqual(mode, 200)
        self.assertIs(details["reference_notes"], True)
        self.assertNotIn(TEST_KEY, json.dumps(details))
        result = response(fixture_image("PNG", "gold"), "image/png")
        self.transport.side_effect = [response({"imageId": IMAGE_ID}), response({"generationId": GENERATION_ID}),
                                      status("COMPLETED", resultImageUrl=RESULT_URL), result]
        code, data = self.send("POST", "/api/generate",
                               reference_notes={"body_colour": "green", "edge_b_border": "absent"})
        self.assertEqual(code, 200)
        self.assertFalse(data["demo"])
        requests = [call.args[0] for call in self.transport.call_args_list]
        self.assertEqual([item.get_method() for item in requests], ["POST", "POST", "GET", "GET"])
        self.assertEqual(requests[1].full_url, API_BASE + "/try-on")
        fields = multipart_fields(requests[1])
        body = json.loads(fields["data"].get_payload(decode=True))
        self.assertEqual(set(body), {"products", "person"})
        product = body["products"][0]
        self.assertEqual(product["images"], [{"source": {"fileKey": "product"}}])
        self.assertIn("fabric body shows green", product["description"])
        self.assertIn("long fabric edge on the right of the product photo", product["description"])
        self.assertIn("No border on the fully visible reference edge B", product["description"])
        self.assertNotIn("edge A", product["description"])
        self.assertIsNone(requests[-1].get_header("X-api-key"))

    def test_bad_notes_and_absent_consent_do_not_dispatch(self):
        for payload in ({"reference_notes": {"body_colour": "untrusted notes"}},
                        {"reference_notes": {"body_motif_colour": "silver"}},
                        {"reference_notes": {"body_colour": "green"}, "consent": False}):
            with self.subTest(payload=payload):
                code, result = self.send("POST", "/api/generate", **payload)
                self.assertEqual(code, 400)
                self.assertNotIn("untrusted notes", result["error"])
        self.transport.assert_not_called()

    def test_demo_does_not_accept_note_payloads(self):
        self.server.provider = load_provider({})
        _, details = self.send("GET", "/api/status")
        self.assertNotIn("reference_notes", details)
        code, _ = self.send("POST", "/api/generate", reference_notes={"body_colour": "green"})
        self.assertEqual(code, 400)
        self.transport.assert_not_called()
