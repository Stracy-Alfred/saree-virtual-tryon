import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mvp.fidelity.annotation import reconcile_reviews
from mvp.fidelity.reviews import as_independent_review, read_review, save_review, validate_regions


PAIR_ID = "a" * 64


def sample_regions():
    return [
        {
            "region": "body",
            "reference": {"visibility": "visible", "facts": {"main_colour": "green", "motif_placement": [2, 4]}},
            "generated": {"visibility": "visible", "facts": {"main_colour": "green", "motif_placement": [3, 4]}},
            "confidence": "high",
            "explanation": "The second grid cell moved. Pleat coverage is limited.",
        },
        {
            "region": "pleat",
            "reference": {"visibility": "partial", "facts": {}},
            "generated": {"visibility": "occluded", "facts": {}},
            "confidence": "low",
            "explanation": "The pleat is behind the visible edge.",
        },
    ]


class ReviewPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.directory / "review.json"

    def test_round_trip_reopens_review_and_revises_it(self):
        self.assertIsNone(read_review(self.path, PAIR_ID, 7))
        draft = sample_regions()
        first = save_review(self.path, PAIR_ID, 7, draft, expected_revision=0)
        self.assertEqual(set(first), {"version", "pair_id", "reviewer", "revision", "regions"})
        self.assertEqual(first["revision"], 1)
        self.assertEqual(read_review(self.path, PAIR_ID, 7), first)
        self.assertEqual(json.loads(self.path.read_bytes()), first)
        draft[0]["explanation"] = "Reopened at original resolution. The edge is outside this region."
        draft[0]["confidence"] = "medium"
        revision = save_review(self.path, PAIR_ID, 7, draft, expected_revision=first["revision"])
        self.assertEqual(revision["revision"], 2)
        self.assertEqual(revision["regions"][0]["confidence"], "medium")
        self.assertEqual(read_review(self.path, PAIR_ID, 7)["regions"], draft)

    def test_reconciliation_uses_human_facts_and_visibility(self):
        document = save_review(self.path, PAIR_ID, 7, sample_regions())
        exported = read_review(self.path, PAIR_ID, 7)
        self.assertEqual(exported, document)
        other = save_review(self.directory / "other.json", PAIR_ID, 8, sample_regions())
        findings = {(row.region, row.field): row for row in reconcile_reviews((
            as_independent_review(exported), as_independent_review(other),
        ))}
        self.assertEqual(findings["body", "main_colour"].status, "match")
        self.assertEqual(findings["body", "motif_placement"].status, "change")
        self.assertEqual(findings["pleat", "artwork"].reason, "not_fully_visible")

    def test_invalid_visibility_facts_and_unknown_fields_fail_before_writing(self):
        malformed = (
            ("confidence", "uncertain"), ("explanation", "A" * 801), ("explanation", "word\x00word"),
            ("generated", {"visibility": "occluded", "facts": {"main_colour": "green"}}),
            ("reference", {"visibility": "visible", "facts": {"motif_placement": [4, 3]}}),
            ("reference", {"visibility": "visible", "facts": {"motif_span": float("nan")}}),
            ("prediction", {"score": 1}), ("image_path", "reference.png"),
        )
        for key, value in malformed:
            with self.subTest(key=key):
                regions = sample_regions()
                regions[0][key] = value
                with self.assertRaises(ValueError):
                    save_review(self.path, PAIR_ID, 7, regions)
                self.assertFalse(self.path.exists())
        regions = sample_regions()
        with self.assertRaises(ValueError):
            validate_regions([regions[0], copy.deepcopy(regions[0])])

    def test_validated_regions_are_independent_of_mutable_input(self):
        regions = sample_regions()
        clean = validate_regions(regions)
        self.assertEqual(clean, regions)
        regions[0]["reference"]["facts"]["motif_placement"].append(7)
        self.assertEqual(clean[0]["reference"]["facts"]["motif_placement"], [2, 4])

    def test_binding_and_revision_prevent_overwriting_unrelated_or_newer_reviews(self):
        original = save_review(self.path, PAIR_ID, 7, sample_regions())
        for pair, reviewer in (("b" * 64, 7), (PAIR_ID, 8)):
            with self.subTest(reviewer=reviewer):
                with self.assertRaisesRegex(ValueError, "different pair or reviewer"):
                    read_review(self.path, pair, reviewer)
                with self.assertRaisesRegex(ValueError, "different pair or reviewer"):
                    save_review(self.path, pair, reviewer, [])
        with self.assertRaisesRegex(ValueError, "changed since opening"):
            save_review(self.path, PAIR_ID, 7, [], expected_revision=0)
        self.assertEqual(read_review(self.path, PAIR_ID, 7), original)

    def test_failed_replace_preserves_previous_version_and_cleans_temporary_files(self):
        previous = save_review(self.path, PAIR_ID, 7, sample_regions())
        with patch("mvp.fidelity.reviews.os.replace", side_effect=PermissionError("simulated failure")):
            with self.assertRaises(PermissionError):
                save_review(self.path, PAIR_ID, 7, [], expected_revision=1)
        self.assertEqual(list(self.directory.iterdir()), [self.path])
        self.assertEqual(read_review(self.path, PAIR_ID, 7), previous)

    def test_writer_lock_prevents_replacing_an_active_review(self):
        lock = self.directory / "review.json.lock"
        lock.touch()
        with self.assertRaisesRegex(ValueError, "review lock"):
            save_review(self.path, PAIR_ID, 7, sample_regions())
        self.assertTrue(lock.exists())
        self.assertFalse(self.path.exists())

    def test_untrusted_json_duplicate_fields_large_file_and_schema_errors_are_rejected(self):
        samples = (
            b'{"regions":[],"regions":[]}', b'\xff', b'{"regions":[NaN]}', b"[" * 3000,
            b" " * 32_769, b'{"prediction":0,"regions":[]}',
        )
        for raw in samples:
            with self.subTest(size=len(raw)):
                self.path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    read_review(self.path, PAIR_ID, 7)
                with self.assertRaises(ValueError):
                    save_review(self.path, PAIR_ID, 7, sample_regions())
                self.assertEqual(self.path.read_bytes(), raw)

    def test_noncanonical_pair_identifier_and_reviewer_are_rejected(self):
        for pair, reviewer in (("../pair", 1), ("A" * 64, 1), (PAIR_ID, True), (PAIR_ID, 1000)):
            with self.subTest(pair=pair, reviewer=reviewer):
                with self.assertRaises(ValueError):
                    save_review(self.path, pair, reviewer, [])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
