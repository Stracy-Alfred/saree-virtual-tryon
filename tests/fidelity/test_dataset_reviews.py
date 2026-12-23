"""Synthetic review archives, with no person or garment images."""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mvp.fidelity.dataset_reviews import (
    archive_review, export_review, import_review, load_reviews, review_history, save_dataset_review,
)


PAIR = "a" * 64
OTHER_PAIR = "f" * 64


def synthetic_review(reviewer=1, revision=1):
    return {"version": 1, "pair_id": PAIR, "reviewer": reviewer, "revision": revision, "regions": []}


def observations(label):
    return {"motif": {"label": label, "confidence": "medium", "explanation": "Synthetic QA fixture."}}


class DatasetReviewTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.archive = self.base / "reviews"

    def test_multiple_reviewers_and_missing_opinions_stay_explicit(self):
        first = archive_review(self.archive, synthetic_review(), opinions=observations("changed"))
        second = archive_review(self.archive, synthetic_review(reviewer=2), opinions=observations("same"))
        third = archive_review(self.archive, synthetic_review(reviewer=3), opinions=observations("unassessable"))
        loaded = load_reviews(self.archive, PAIR)
        self.assertEqual(loaded, [first, second, third])
        self.assertEqual([row["opinions"]["motif"]["label"] for row in loaded],
                         ["changed", "same", "unassessable"])
        self.assertTrue(all("texture" not in row["opinions"] for row in loaded))
        self.assertEqual(load_reviews(self.archive, OTHER_PAIR), [])

    def test_revise_and_reopen_without_overwriting_history(self):
        first = save_dataset_review(self.archive, PAIR, 1, [], opinions=observations("changed"), expected_revision=0)
        original = next((self.archive / PAIR).glob("*.json"))
        before = original.read_bytes()
        second = save_dataset_review(self.archive, PAIR, 1, [], opinions=observations("same"), expected_revision=1)
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(review_history(self.archive, PAIR, 1), [first, second])
        self.assertEqual(load_reviews(self.archive, PAIR), [second])
        with self.assertRaisesRegex(ValueError, "changed after opening"):
            save_dataset_review(self.archive, PAIR, 1, [], opinions=observations("changed"), expected_revision=1)
        self.assertEqual(len(review_history(self.archive, PAIR, 1)), 2)

    def test_archive_import_can_fill_old_history_with_no_stale_promotion(self):
        latest = archive_review(self.archive, synthetic_review(revision=8), opinions=observations("changed"))
        earlier = archive_review(self.archive, synthetic_review(revision=2))
        self.assertEqual(review_history(self.archive, PAIR, 1), [earlier, latest])
        self.assertEqual(load_reviews(self.archive, PAIR), [latest])
        self.assertEqual(earlier["opinions"], {})

    def test_duplicate_import_is_idempotent_and_conflict_cannot_overwrite(self):
        original = archive_review(self.archive, synthetic_review(), opinions=observations("changed"))
        destination = self.base / "export.json"
        export_review(destination, original)
        self.assertEqual(import_review(self.archive, destination, pair_id=PAIR), original)
        conflicting = copy.deepcopy(original)
        conflicting["opinions"] = observations("same")
        other = self.base / "other.json"
        export_review(other, conflicting)
        with self.assertRaisesRegex(ValueError, "already exists with different content"):
            import_review(self.archive, other, pair_id=PAIR)
        self.assertEqual(load_reviews(self.archive, PAIR), [original])

    def test_export_roundtrip_and_pair_binding(self):
        entry = archive_review(self.archive, synthetic_review(), opinions=observations("changed"))
        output = self.base / "export.json"
        export_review(output, entry)
        self.assertEqual(json.loads(output.read_bytes()), entry)
        target = self.base / "imported"
        self.assertEqual(import_review(target, output, pair_id=PAIR), entry)
        with self.assertRaisesRegex(ValueError, "different image pair"):
            import_review(target, output, pair_id=OTHER_PAIR)
        with self.assertRaises(FileExistsError):
            export_review(output, entry)
        self.assertEqual(json.loads(output.read_bytes()), entry)

    def test_import_existing_blind_review_does_not_guess_category_verdicts(self):
        previous = self.base / "legacy.json"
        previous.write_text(json.dumps(synthetic_review(revision=3)), encoding="utf-8")
        imported = import_review(self.archive, previous, pair_id=PAIR)
        self.assertEqual(imported["review"]["revision"], 3)
        self.assertEqual(imported["opinions"], {})

    def test_invalid_notes_predictions_and_category_guesses_are_refused(self):
        for records in (
            {"border": "same"}, {"prediction": {"label": "same"}},
            {"border": {"label": "same", "confidence": "high", "explanation": "secret\x00note"}},
            {"border": {"label": "unchanged", "confidence": "high", "explanation": ""}},
            {"border": {"label": "same", "confidence": "high", "explanation": "", "score": 0.99}},
        ):
            with self.subTest(records=records), self.assertRaises(ValueError):
                archive_review(self.archive, synthetic_review(), opinions=records)
        self.assertFalse(self.archive.exists())

    def test_detect_corrupted_identity_and_duplicate_json_properties(self):
        row = archive_review(self.archive, synthetic_review(), opinions=observations("same"))
        file = next((self.archive / PAIR).glob("*.json"))
        wrong_identity = copy.deepcopy(row)
        wrong_identity["review"]["pair_id"] = OTHER_PAIR
        file.write_text(json.dumps(wrong_identity), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not match"):
            load_reviews(self.archive, PAIR)
        file.write_text('{"version":1,"version":1}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicated field"):
            load_reviews(self.archive, PAIR)

    def test_failed_write_preserves_prior_revision_and_clears_our_lock(self):
        old = archive_review(self.archive, synthetic_review(), opinions=observations("same"))
        with patch("mvp.fidelity.dataset_reviews._install_new", side_effect=PermissionError("test")):
            with self.assertRaises(PermissionError):
                save_dataset_review(self.archive, PAIR, 1, [], opinions=observations("changed"), expected_revision=1)
        self.assertEqual(load_reviews(self.archive, PAIR), [old])
        self.assertEqual([entry.suffix for entry in (self.archive / PAIR).iterdir()], [".json"])

    def test_checkout_cannot_receive_private_review_archive_or_exports(self):
        entry = archive_review(self.archive, synthetic_review(), opinions=observations("same"))
        with patch("mvp.fidelity.dataset_reviews._REPOSITORY", self.base):
            with self.assertRaisesRegex(ValueError, "outside the project checkout"):
                archive_review(self.archive, synthetic_review(revision=2))
            with self.assertRaisesRegex(ValueError, "outside the project checkout"):
                export_review(self.base / "blocked.json", entry)
        self.assertEqual(load_reviews(self.archive, PAIR), [entry])
