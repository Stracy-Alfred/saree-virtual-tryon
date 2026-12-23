"""Adversarial evidence checks that keep fabric identity and uncertainty explicit."""

import unittest

from mvp import fidelity
from mvp.fidelity.borders import measure_border
from mvp.fidelity.motifs import compare_motif_sizes
from tests.fidelity import fixtures as fabric
from tests.fidelity.test_borders import BODY, GOLD, SIDE, strip
from tests.fidelity.test_challenge_matrix import Challenge, evaluate_case
from tests.fidelity.test_motifs import patch


class PhysicalEvidenceTests(unittest.TestCase):
    def test_deeper_cross_strip_contrast_does_not_establish_border_absence(self):
        for offset in (16, 26, 40):
            with self.subTest(offset=offset):
                pixels = strip((0, offset, SIDE, offset + 6, GOLD))
                evidence = measure_border(pixels, BODY)
                self.assertEqual(evidence.start, offset)
                self.assertEqual(evidence.width, 6)
                self.assertEqual(evidence.continuity, 1)
                self.assertEqual(evidence.uncertainty, "interrupted_or_detached_band")

    def test_isolated_body_motif_does_not_become_a_detached_border(self):
        evidence = measure_border(strip((20, 22, 40, 31, GOLD)), BODY)
        self.assertEqual(evidence.width, 0)
        self.assertIsNone(evidence.uncertainty)

    def test_deeply_shifted_border_requires_review_in_combined_evaluator(self):
        source = fabric.canvas(edge_a=fabric.bordered(16))
        shifted = fabric.plain()
        shifted.paste(fabric.GOLD, (0, 32, fabric.SIDE, 48))
        result = fabric.canvas(edge_a=shifted)
        report = evaluate_case(Challenge("deep inset edge", "border", "edge_a", True, source, result), fidelity)
        self.assertIn(("edge_a", "border_uncertain"), {(item.region, item.code) for item in report.findings})
        self.assertNotIn("border_removed", {item.code for item in report.findings})

    def test_chroma_uses_blue_evidence_when_red_and_green_both_shift_modestly(self):
        body, thread = (60, 90, 70), (72, 102, 48)
        reference = patch((15, 17, 8, 8), (46, 44, 14, 14), body=body, thread=thread)
        generated = patch((15, 17, 14, 14), (46, 44, 8, 8), body=body, thread=thread)
        self.assertEqual(reference.count(thread), generated.count(thread))
        matched = compare_motif_sizes(reference, generated, side=SIDE)
        self.assertIsNotNone(matched)
        self.assertEqual((matched.matched_count, matched.resized_count), (2, 2))
        self.assertAlmostEqual(matched.max_area_ratio, 196 / 64)

    def test_dimmed_blue_motifs_keep_the_same_measured_areas(self):
        reference = patch((15, 17, 8, 8), (46, 44, 14, 14), thread=(72, 102, 48))
        dimmed = [tuple(round(channel * 0.86) for channel in pixel) for pixel in reference]
        matched = compare_motif_sizes(reference, dimmed, side=SIDE)
        self.assertIsNotNone(matched)
        self.assertEqual((matched.matched_count, matched.resized_count), (2, 0))
        self.assertEqual(matched.reference_coverage, matched.generated_coverage)


if __name__ == "__main__":
    unittest.main()
