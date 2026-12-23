from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from mvp.fidelity.comparison import build_window, main, prepare_comparison
from mvp.fidelity.workflow import decode_image


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        owned = self.enterContext(tempfile.TemporaryDirectory())
        self.directory = Path(owned)
        self.reference = self._image("reference", "green")
        self.baseline = self._image("baseline", "red")
        self.candidate = self._image("candidate", "blue")

    def _image(self, name, color):
        path = self.directory / f"{name}.png"
        Image.new("RGB", (64, 48), color).save(path)
        return path

    def test_pending_candidate_loads_no_placeholder(self):
        with patch("mvp.fidelity.comparison.decode_image", wraps=decode_image) as decode:
            comparison = prepare_comparison(self.reference, baseline=self.baseline)
        self.assertIsNone(comparison.candidate)
        self.assertIsNotNone(comparison.baseline)
        self.assertEqual(decode.call_count, 2)
        self.assertIn("Both genuine outputs", comparison.evidence_note)

    def test_originals_intact_and_timing_scope_preserved(self):
        before = {path.name: path.read_bytes() for path in self.directory.iterdir()}
        comparison = prepare_comparison(self.reference, baseline=self.baseline, candidate=self.candidate,
                                        baseline_origin="genlook", baseline_seconds=25.3, baseline_timing="provider",
                                        candidate_seconds=31.125, candidate_timing="browser", same_inputs=True)
        after = {path.name: path.read_bytes() for path in self.directory.iterdir()}
        self.assertEqual(before, after)
        self.assertIn("Provider-reported generation: 25.3 s", comparison.baseline.caption)
        self.assertIn("Browser end-to-end: 31.125 s", comparison.candidate.caption)
        self.assertIn("operator confirmed", comparison.evidence_note)

    def test_equal_outputs_do_not_support_change(self):
        comparison = prepare_comparison(self.reference, baseline=self.baseline, candidate=self.baseline,
                                        same_inputs=True)
        self.assertEqual(comparison.evidence_note, "Both output files match byte-for-byte.")

    def test_timing_metadata_requires_genuine_file_and_scope(self):
        with self.assertRaisesRegex(ValueError, "result image"):
            prepare_comparison(self.reference, candidate_origin="genlook")
        with self.assertRaisesRegex(ValueError, "measurement scope"):
            prepare_comparison(self.reference, candidate=self.candidate, candidate_seconds=12.0)
        with self.assertRaisesRegex(ValueError, "elapsed time"):
            prepare_comparison(self.reference, candidate=self.candidate, candidate_seconds=float("nan"),
                               candidate_timing="browser")

    def test_missing_actual_file_is_error_without_disclosing_location(self):
        missing = self.directory / "private-candidate.png"
        captured = StringIO()
        with redirect_stderr(captured):
            self.assertEqual(main(["--reference", str(self.reference), "--candidate", str(missing)]), 2)
        self.assertIn("Select an existing local file", captured.getvalue())
        self.assertNotIn(str(missing), captured.getvalue())

    def test_tk_view_shows_reference_baseline_and_pending_text(self):
        import tkinter as tk

        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk unavailable: {exc}")
        root.withdraw()
        self.addCleanup(root.destroy)
        comparison = prepare_comparison(self.reference, baseline=self.baseline)
        reference, baseline, candidate = build_window(root, comparison)
        self.assertEqual(reference.image.size, (64, 48))
        self.assertEqual(baseline.image.getpixel((0, 0)), (255, 0, 0))
        self.assertIsNone(candidate)
        view = root.winfo_children()[0]
        pending = next(child for child in view.winfo_children()
                       if child.winfo_class() == "TLabelframe" and child.cget("text") == "Candidate output")
        self.assertEqual(pending.winfo_children()[0].cget("text"), "Candidate result pending. No image supplied.")
