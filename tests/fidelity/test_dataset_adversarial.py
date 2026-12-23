"""Cross-module checks on fabricated images and simulated blinded opinions."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mvp.fidelity.dataset import add_entry, create_dataset, edit_entry, read_dataset
from mvp.fidelity.dataset_reviews import (
    export_review, import_review, load_reviews, review_history, save_dataset_review,
)
from mvp.fidelity.dataset_run import evaluate_dataset, open_dataset_report, review_directory
from mvp.fidelity.evaluator import Crop, RegionPair
from mvp.fidelity.workflow import geometry_document, load_pair, write_json
from tests.fidelity import fixtures


class DatasetAdversarialTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.manifest_path = self.directory / "study.json"
        create_dataset(self.manifest_path, "Fabricated integration controls", "synthetic")
        self.archive = review_directory(self.manifest_path)

    def register(self, number=1, *, changed=False, split="holdout", geometry=True):
        reference = self.directory / f"source-{number}.png"
        generated = self.directory / f"output-{number}.png"
        fixtures.canvas(background=(number * 7, 17, 31)).save(reference)
        bands = {"edge_a": fixtures.bordered(16)} if changed else {}
        fixtures.canvas(background=(number * 7, 16, 31), **bands).save(generated)
        positions = None
        if geometry:
            pair = load_pair(reference, generated)
            positions = self.directory / f"geometry-{number}.json"
            regions = [RegionPair(name, Crop(box), Crop(box), registered=True, colour_calibrated=True)
                       for name, box in fixtures.BOXES.items()]
            write_json(positions, geometry_document(pair.pair_id, regions))
        manifest = add_entry(self.manifest_path, reference, generated, geometry=positions, split=split,
                             consent="approved", provenance="verified")
        return manifest["entries"][-1], reference, generated, positions

    def opinion(self, entry, reviewer, label, *, revision=0):
        return save_dataset_review(self.archive, entry["pair_id"], reviewer, [], expected_revision=revision,
                                   opinions={"border": {"label": label, "confidence": "high",
                                                        "explanation": "Simulated blind note sentinel"}})

    def test_reference_output_role_swap_cannot_inherit_old_reviews(self):
        entry, reference, generated, _ = self.register(changed=True)
        self.opinion(entry, 711, "changed")
        self.opinion(entry, 732, "changed")
        self.assertEqual(evaluate_dataset(self.manifest_path, "holdout")["categories"]["border"]["confusion"]["tp"], 1)

        source_bytes, output_bytes = reference.read_bytes(), generated.read_bytes()
        reference.write_bytes(output_bytes)
        generated.write_bytes(source_bytes)
        report = evaluate_dataset(self.manifest_path, "holdout")
        case = report["cases"][0]
        self.assertEqual(case["input_status"], "changed")
        self.assertEqual(case["review_status"], "unavailable")
        self.assertEqual(case["categories"]["border"]["assessment"], "unavailable")
        self.assertEqual(report["categories"]["border"]["confusion"]["total"], 0)
        self.assertEqual(len(load_reviews(self.archive, entry["pair_id"])), 2)

    def test_byte_duplicate_across_splits_is_rejected_without_losing_manifest(self):
        _entry, reference, _generated, _ = self.register(split="calibration")
        copied = self.directory / "different-name.png"
        copied.write_bytes(reference.read_bytes())
        candidate = self.directory / "new-output.png"
        fixtures.canvas(background=(72, 41, 36)).save(candidate)
        before = self.manifest_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "repeated"):
            add_entry(self.manifest_path, copied, candidate, split="holdout", consent="approved", provenance="verified")
        self.assertEqual(self.manifest_path.read_bytes(), before)

    def test_geometry_and_review_exports_cannot_be_reused_for_different_image_bytes(self):
        first, _, _, positions = self.register(geometry=True)
        other, _, _, _ = self.register(2, changed=True, geometry=False)
        edited = edit_entry(self.manifest_path, other["id"], geometry=positions)
        self.assertEqual(edited["entries"][-1]["pair_id"], other["pair_id"])
        exported = self.directory / "review-export.json"
        export_review(exported, self.opinion(first, 711, "same"))
        with self.assertRaisesRegex(ValueError, "different image pair"):
            import_review(self.archive, exported, pair_id=other["pair_id"])
        case = evaluate_dataset(self.manifest_path, "holdout")["cases"][1]
        self.assertEqual(case["evaluation_status"], "geometry_invalid")
        self.assertEqual(case["categories"]["border"]["assessment"], "unavailable")
        self.assertEqual(case["categories"]["border"]["comparison"], "not_compared")

    def test_disagreement_and_unlabelled_passes_are_excluded_from_imbalanced_metrics(self):
        consensus, *_ = self.register(1)
        disputed, *_ = self.register(2, changed=True)
        self.register(3)  # A machine pass without reviewers is never a true negative.
        self.opinion(consensus, 711, "same")
        self.opinion(consensus, 732, "same")
        self.opinion(disputed, 711, "changed")
        self.opinion(disputed, 732, "same")
        border = evaluate_dataset(self.manifest_path, "holdout")["categories"]["border"]
        self.assertEqual(border["confusion"], {"tp": 0, "fp": 0, "fn": 0, "tn": 1, "total": 1})
        self.assertEqual(border["metrics"]["comparison_coverage"]["denominator"], 3)
        self.assertEqual(border["metrics"]["reviewer_disagreement"]["numerator"], 1)
        self.assertEqual(border["metrics"]["reviewer_disagreement"]["denominator"], 2)
        for metric in ("precision", "recall", "f1"):
            self.assertIsNone(border["metrics"][metric]["value"])
            self.assertTrue(border["metrics"][metric]["reason"])

    def test_machine_evidence_does_not_change_after_revisions_and_export_omits_private_fields(self):
        entry, reference, generated, _ = self.register(changed=True)
        previous = evaluate_dataset(self.manifest_path, "holdout")["cases"][0]
        self.opinion(entry, 711, "same")
        self.opinion(entry, 732, "same")
        self.opinion(entry, 711, "changed", revision=1)
        report = evaluate_dataset(self.manifest_path, "holdout")
        current = report["cases"][0]
        self.assertEqual(current["findings"], previous["findings"])
        for category, row in current["categories"].items():
            self.assertEqual(row["assessment"], previous["categories"][category]["assessment"])
        self.assertEqual(current["categories"]["border"]["human_status"], "disagreement")
        self.assertEqual([item["review"]["revision"] for item in review_history(self.archive, entry["pair_id"], 711)], [1, 2])
        output = self.directory / "metrics-export.json"
        write_json(output, report)
        self.assertEqual(open_dataset_report(output), json.loads(json.dumps(report)))
        exported = output.read_text(encoding="utf-8")
        for forbidden in ("Simulated blind note sentinel", '"reviewer":', str(reference), str(generated),
                          reference.name, generated.name):
            self.assertNotIn(forbidden, exported)

    def test_pending_and_withdrawn_consent_block_pixel_decoding_and_comparison(self):
        _entry, reference, generated, positions = self.register(changed=True)
        real_gate = self.directory / "consent-gate.json"
        create_dataset(real_gate, "Fabricated test of real consent gate", "real")
        with patch("mvp.fidelity.dataset.decode_image", side_effect=AssertionError("Pixel decode before consent")):
            draft = add_entry(real_gate, reference, generated, geometry=positions, provenance="verified")
            self.assertIsNone(draft["entries"][0]["pair_id"])
            pending = evaluate_dataset(real_gate, "holdout")["cases"][0]
        self.assertEqual(pending["input_status"], "consent_pending")

        identifier = draft["entries"][0]["id"]
        registered = edit_entry(real_gate, identifier, consent="approved")["entries"][0]
        self.assertIsNotNone(registered["pair_id"])
        with patch("mvp.fidelity.dataset.decode_image", side_effect=AssertionError("Pixel decode after withdrawal")):
            edit_entry(real_gate, identifier, consent="withdrawn")
            report = evaluate_dataset(real_gate, "holdout")
        self.assertEqual(report["cases"][0]["input_status"], "consent_pending")
        self.assertEqual(report["categories"]["border"]["confusion"]["total"], 0)
        self.assertEqual(read_dataset(real_gate)["entries"][0]["consent"], "withdrawn")

    def test_reopen_rejects_partial_metrics_export(self):
        self.register()
        intact = evaluate_dataset(self.manifest_path, "holdout")
        corrupted = self.directory / "truncated-shape.json"
        write_json(corrupted, intact | {"categories": {}})
        with self.assertRaises(ValueError):
            open_dataset_report(corrupted)
        inconsistent = self.directory / "forged-denominator.json"
        intact["categories"]["border"]["metrics"]["recall"] = {
            "numerator": 1, "denominator": 1, "value": 1.0, "reason": None,
        }
        write_json(inconsistent, intact)
        with self.assertRaisesRegex(ValueError, "metrics do not match"):
            open_dataset_report(inconsistent)

    def test_review_export_rejects_any_git_checkout(self):
        entry, *_ = self.register()
        saved = self.opinion(entry, 711, "same")
        checkout = self.directory / "unrelated-checkout"
        (checkout / ".git").mkdir(parents=True)  # Directory marker only. No Git command or repository mutation.
        destination = checkout / "private-labels.json"
        with self.assertRaises(ValueError):
            export_review(destination, saved)
        self.assertFalse(destination.exists())

    def test_blind_review_hides_nested_assessment_window_until_close(self):
        import tkinter as tk

        from mvp.fidelity.dataset_workbench import DatasetWorkbench

        entry, *_ = self.register(changed=True)
        try:
            primary = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Interactive Tk initialization unavailable: {exc}")
        self.addCleanup(primary.destroy)
        primary.withdraw()
        dataset = DatasetWorkbench(tk.Toplevel(primary))
        dataset.load(self.manifest_path)
        dataset.show_report(evaluate_dataset(self.manifest_path, "holdout"))
        self.assertIsNotNone(dataset.report)
        scored = dataset._open_pair(entry)
        scored.run_evaluation()
        primary.update()
        self.assertEqual(scored.report["assessment"], "reject")
        self.assertEqual(scored.root.state(), "normal")

        blind = dataset._open_pair(entry, reviewer=711)
        primary.update()
        self.assertEqual(scored.root.state(), "withdrawn")
        self.assertIsNone(blind.report)
        self.assertFalse(hasattr(blind, "results"))
        blind.opinions = {"border": {"label": "changed", "confidence": "high", "explanation": "Synthetic control"}}
        blind.save_labels()
        self.assertEqual(blind.saved_review["revision"], 1)
        blind.root.tk.call(blind.root.protocol("WM_DELETE_WINDOW"))
        primary.update()
        self.assertEqual(scored.root.state(), "normal")
        self.assertIsNone(dataset.report)  # Saved opinions invalidate the prior metrics snapshot.
