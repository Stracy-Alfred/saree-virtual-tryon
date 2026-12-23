"""End-to-end exercise of the real multi-pair Tk workflow using fabricated evidence."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import tkinter as tk
import unittest
from unittest.mock import patch

from mvp.fidelity.__main__ import _dataset_demo
from mvp.fidelity.dataset import create_dataset, read_dataset
from mvp.fidelity.dataset_run import open_dataset_report, review_directory
from mvp.fidelity.dataset_reviews import load_reviews
from mvp.fidelity.dataset_workbench import DatasetWorkbench, PairDialog


class DatasetWorkbenchTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk unavailable: {exc}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.directory = Path(self.enterContext(TemporaryDirectory()))

    def test_multiple_pairs_blind_revisions_metrics_gallery_and_report_reopen(self):
        demo = _dataset_demo(self.directory / "fixtures")
        inputs = read_dataset(demo["manifest"])["entries"][:3]
        manifest_path = self.directory / "gui-dataset.json"
        create_dataset(manifest_path, "Synthetic GUI integration check", "synthetic")
        app = DatasetWorkbench(self.root)
        app.load(manifest_path)

        for entry in inputs:
            dialog = PairDialog(app, None)
            for key, value in dialog.fields.items():
                value.set(entry.get(key) or entry["tags"].get(key) or value.get())
            dialog.save()
        entries = read_dataset(manifest_path)["entries"]
        self.assertEqual(len(app.pairs.get_children()), 3)
        self.assertEqual([row["pair_id"] for row in entries], [row["pair_id"] for row in inputs])

        for entry, expected in zip(entries, ("same", "changed", "unassessable")):
            for reviewer in (11, 12):
                view = app._open_pair(entry, reviewer=reviewer)
                self.assertFalse(hasattr(view, "results"))
                # These labels are fabricated solely for verifying the software workflow.
                view.edit_opinions()
                dialog = next(child for child in view.root.winfo_children()
                              if isinstance(child, tk.Toplevel) and child.title() == "Blind category labels")
                form = dialog.winfo_children()[0]
                form.grid_slaves(row=1, column=1)[0].set(expected)
                form.grid_slaves(row=1, column=2)[0].set("high")
                form.grid_slaves(row=1, column=3)[0].insert(0, "Fabricated integration test assessment.")
                form.grid_slaves(row=6, column=3)[0].invoke()
                view.save_labels()
                self.assertEqual(view.saved_review["revision"], 1)
                view.reopen_labels()
                self.assertEqual(view.opinions["border"]["label"], expected)
                view.root.tk.call(view.root.protocol("WM_DELETE_WINDOW"))
            self.assertEqual(len(load_reviews(review_directory(manifest_path), entry["pair_id"])), 2)

        app.start_evaluation()
        until = monotonic() + 15
        while app.running and monotonic() < until:
            self.root.update()
            sleep(0.015)
        self.assertFalse(app.running, "Dataset evaluation timed out")
        self.assertIsNotNone(app.report, app.status.get())
        self.assertEqual(app.report["categories"]["border"]["confusion"],
                         {"tp": 1, "tn": 1, "fp": 0, "fn": 0, "total": 2})
        self.assertEqual(app.report["categories"]["border"]["metrics"]["abstention_rate"]["numerator"], 1)
        self.assertTrue(any(row["decision"] == "abstain" for row in app.gallery_rows.values()))

        export = self.directory / "export.json"
        with patch("mvp.fidelity.dataset_workbench.filedialog.asksaveasfilename", return_value=str(export)):
            app.export_report()
        restored = open_dataset_report(export)
        self.assertEqual(restored["pair_count"], 3)
        self.assertNotIn("Fabricated integration test assessment", export.read_text("utf-8"))
        with patch("mvp.fidelity.dataset_workbench.filedialog.askopenfilename", return_value=str(export)):
            app.open_report()
        self.assertTrue(app.archive_view)
        self.assertIn("firm comparisons", app.metrics.get("1.0", "end"))
