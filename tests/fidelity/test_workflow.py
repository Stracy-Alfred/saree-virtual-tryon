"""Exercise real files, the CLI, and isolation from reviewer labels."""

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from mvp.fidelity.__main__ import main
from mvp.fidelity.reviews import read_review, save_review
from mvp.fidelity.workflow import evaluate_pair, load_geometry, load_pair, read_json, write_json


def run(*args):
    output, error = StringIO(), StringIO()
    with redirect_stdout(output), redirect_stderr(error):
        code = main([str(arg) for arg in args])
    return code, output.getvalue(), error.getvalue()


def demo_case(directory):
    code, output, error = run("demo", "--directory", directory)
    if code != 0:
        raise AssertionError(error)
    return json.loads(output)


def fabricated_labels(explanation="Synthetic reviewer operation check"):
    return [{"region": "edge_a", "reference": {"visibility": "visible", "facts": {"border_presence": "absent"}},
             "generated": {"visibility": "visible", "facts": {"border_presence": "present", "border_colour": "gold"}},
             "confidence": "medium", "explanation": explanation}]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_demo_writes_real_images_geometry_and_actual_finding(self):
        demo = demo_case(self.directory)
        self.assertEqual(demo["dataset"], "synthetic")
        self.assertIn("border_added", demo["findings"])
        pair = load_pair(demo["reference"], demo["generated"])
        geometry = load_geometry(demo["geometry"], pair.pair_id)
        stored = read_json(demo["report"])
        self.assertEqual(stored, json.loads(json.dumps(evaluate_pair(pair, geometry))))
        self.assertEqual(stored["assessment"], "reject")
        self.assertTrue(stored["review_required"])
        self.assertTrue(any(f["code"] == "border_added" and f["generated_box"] for f in stored["findings"]))

    def test_review_revision_export_and_prediction_independence(self):
        demo = demo_case(self.directory)
        positions = (demo["reference"], demo["generated"])
        review_file = self.directory / "review.json"
        options = ("--reviewer", 23, "--review-file", review_file)
        labels = self.directory / "labels.json"
        write_json(labels, fabricated_labels())
        code, output, error = run("save-review", *positions, *options, "--labels", labels, "--expected-revision", 0)
        self.assertEqual(code, 0, error)
        self.assertEqual(json.loads(output)["revision"], 1)
        pair = load_pair(*positions)
        revised = fabricated_labels("Synthetic revision retained")
        save_review(review_file, pair.pair_id, 23, revised, expected_revision=1)
        exported = self.directory / "export.json"
        code, output, error = run("export-review", *positions, *options, "--output", exported)
        self.assertEqual(code, 0, error)
        self.assertEqual(read_json(exported), read_review(review_file, pair.pair_id, 23))
        self.assertEqual(json.loads(output)["revision"], 2)
        code, output, error = run("evaluate", *positions, *options, "--geometry", demo["geometry"])
        self.assertEqual(code, 0, error)
        result = json.loads(output)
        self.assertEqual(result.pop("review_status"), "submitted")
        unreviewed = read_json(demo["report"])
        self.assertEqual(unreviewed.pop("review_status"), "pending")
        self.assertEqual(result, unreviewed)
        self.assertNotIn(revised[0]["explanation"], output)

    def test_absent_geometry_abstains_and_swapped_pair_cannot_read_geometry(self):
        demo = demo_case(self.directory)
        code, output, error = run("evaluate", demo["reference"], demo["generated"])
        self.assertEqual(code, 0, error)
        report = json.loads(output)
        self.assertEqual(report["assessment"], "abstain")
        self.assertTrue(all(item["score"] is None for item in report["categories"]))
        code, _output, error = run("evaluate", demo["generated"], demo["reference"], "--geometry", demo["geometry"])
        self.assertEqual(code, 2)
        self.assertIn("exact image pair", error)

    def test_malformed_pair_and_export_collision_are_errors(self):
        demo = demo_case(self.directory)
        bad = self.directory / "bad.png"
        bad.write_bytes(b"not an image")
        code, output, error = run("evaluate", bad, demo["generated"])
        self.assertEqual((code, output), (2, ""))
        self.assertIn("does not decode", error)
        self.assertNotIn(str(bad), error)
        stored = Path(demo["report"])
        before = stored.read_bytes()
        code, _output, _error = run("evaluate", demo["reference"], demo["generated"], "--output", stored)
        self.assertEqual(code, 2)
        self.assertEqual(stored.read_bytes(), before)

    def test_loader_uses_displayed_orientation_and_rejects_excessive_size(self):
        source, generated = self.directory / "rotated.jpg", self.directory / "too-wide.png"
        image = Image.new("RGB", (32, 48), "red")
        exif = image.getexif()
        exif[274] = 6
        image.save(source, exif=exif)
        self.assertEqual(load_pair(source, source).reference.size, (48, 32))
        self.assertFalse(load_pair(source, source).reference.info)
        Image.new("RGB", (4097, 1)).save(generated)
        with self.assertRaisesRegex(ValueError, "4096"):
            load_pair(source, generated)

    def test_duplicate_geometry_fields_and_adjacent_pairing_are_guarded(self):
        demo = demo_case(self.directory)
        pair = load_pair(demo["reference"], demo["generated"])
        regions = load_geometry(demo["geometry"], pair.pair_id)
        issue = replace(regions[0], visibility="partial")
        report = evaluate_pair(pair, [issue, *regions[1:]])
        self.assertEqual(report["assessment"], "abstain")
        malformed = self.directory / "duplicate.json"
        malformed.write_text('{"version": 1, "version": 1}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicated"):
            load_geometry(malformed, pair.pair_id)

    def test_transparency_cannot_supply_hidden_colour_evidence(self):
        for mode, pixel, options in (("RGBA", (255, 10, 10, 0), {}), ("RGB", (255, 10, 10),
                                                                        {"transparency": (255, 10, 10)})):
            with self.subTest(mode=mode):
                path = self.directory / f"hidden-{mode}.png"
                Image.new(mode, (32, 32), pixel).save(path, **options)
                with self.assertRaisesRegex(ValueError, "opaque images"):
                    load_pair(path, path)

    def test_empty_review_is_a_draft(self):
        demo = demo_case(self.directory)
        positions = (demo["reference"], demo["generated"])
        pair = load_pair(*positions)
        review_file = self.directory / "empty.json"
        save_review(review_file, pair.pair_id, 25, [], expected_revision=0)
        code, output, error = run("evaluate", *positions, "--reviewer", 25, "--review-file", review_file)
        self.assertEqual(code, 0, error)
        self.assertEqual(json.loads(output)["review_status"], "draft")
