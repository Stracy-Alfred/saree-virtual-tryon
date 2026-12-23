"""Drive the real Tk controls with fabricated images and local files."""

from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from mvp.fidelity.reviews import read_review
from mvp.fidelity.workbench import Workbench
from tests.fidelity.test_workflow import demo_case


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Interactive Tk initialization unavailable: {exc}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        demo = demo_case(self.directory)
        self.reference, self.generated, self.geometry = (demo[name] for name in ("reference", "generated", "geometry"))

    def test_original_resolution_evaluation_and_stale_export_guard(self):
        view = Workbench(self.root)
        view.load(self.reference, self.generated, self.geometry)
        pane = view.panes["reference"]
        pane.draw(original=True)
        self.assertEqual((pane.photo.width(), pane.photo.height()), view.pair.reference.size)
        view.run_evaluation()
        self.assertIn("border_added", view.results.get("1.0", "end"))
        self.assertIn("REJECT", view.results.get("1.0", "end"))
        with patch.object(view, "_write") as write:
            view.export_report()
            write.assert_called_once()
        view.visibility.set("occluded")
        with patch.object(view, "_write") as write, patch("mvp.fidelity.workbench.messagebox.showinfo") as note:
            view.export_report()
            write.assert_not_called()
            note.assert_called_once()

    def test_blind_window_saves_reopens_and_revises_human_fields(self):
        path = self.directory / "blind.json"
        view = Workbench(self.root, reviewer=19, review_file=path)
        view.load(self.reference, self.generated, self.geometry)
        self.assertFalse(hasattr(view, "results"))
        self.assertIsNone(view.report)
        view.region.set("edge_a")
        view.select_region()
        for side, presence in (("reference", "absent"), ("generated", "present")):
            view.human_visibility[side].set("visible")
            view.fields[(side, "border_presence")].set(presence)
        view.confidence.set("medium")
        view.explanation.insert("1.0", "Fabricated control review")
        view._import_geometry(self.geometry)
        self.assertEqual(view.explanation.get("1.0", "end-1c"), "Fabricated control review")
        view.save_labels()
        view.explanation.delete("1.0", "end")
        view.reopen_labels()
        self.assertEqual(view.explanation.get("1.0", "end-1c"), "Fabricated control review")
        view.explanation.insert("end", " revised")
        view.save_labels()
        saved = read_review(path, view.pair.pair_id, 19)
        self.assertEqual(saved["revision"], 2)
        edge = next(region for region in saved["regions"] if region["region"] == "edge_a")
        self.assertEqual(edge["generated"]["facts"]["border_presence"], "present")
        self.assertEqual(edge["explanation"], "Fabricated control review revised")
        self.assertEqual(set(saved), {"version", "pair_id", "reviewer", "revision", "regions"})
