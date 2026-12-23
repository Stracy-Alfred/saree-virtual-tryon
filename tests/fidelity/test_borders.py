"""Boundary evidence checks using labelled, fabricated textile strips."""

import unittest

from mvp.fidelity.borders import measure_border


SIDE = 64
BODY = (61, 89, 71)
GOLD = (220, 175, 84)
BURGUNDY = (142, 35, 82)
SHADOW = (37, 54, 43)


def strip(*bands):
    return [next((colour for left, top, right, bottom, colour in bands
                  if left <= x < right and top <= y < bottom), BODY)
            for y in range(SIDE) for x in range(SIDE)]


class BorderEvidenceTests(unittest.TestCase):
    def test_body_without_border_has_zero_width(self):
        evidence = measure_border(strip(), BODY)
        self.assertEqual((evidence.width, evidence.start, evidence.continuity), (0, 0, 0))
        self.assertIsNone(evidence.uncertainty)

    def test_independent_physical_edges_retain_asymmetric_widths(self):
        first = measure_border(strip((0, 0, SIDE, 9, GOLD)), BODY)
        second = measure_border(strip((0, 0, SIDE, 19, BURGUNDY)), BODY)
        self.assertEqual((first.width, second.width), (9, 19))
        self.assertEqual((first.continuity, second.continuity), (1, 1))
        self.assertIsNone(first.uncertainty)
        self.assertIsNone(second.uncertainty)

    def test_detached_stripe_has_offset_and_warns(self):
        evidence = measure_border(strip((0, 6, SIDE, 18, GOLD)), BODY)
        self.assertEqual((evidence.start, evidence.width), (6, 12))
        self.assertEqual(evidence.uncertainty, "interrupted_or_detached_band")

    def test_interruption_or_occlusion_has_incomplete_coverage(self):
        evidence = measure_border(strip((0, 0, 16, 12, GOLD), (32, 0, SIDE, 12, GOLD)), BODY)
        self.assertEqual(evidence.continuity, 0.75)
        self.assertEqual(evidence.uncertainty, "interrupted_or_detached_band")

    def test_luminance_only_edge_shadow_cannot_confirm_a_border(self):
        evidence = measure_border(strip((0, 0, SIDE, 12, SHADOW)), BODY)
        self.assertEqual(evidence.width, 12)
        self.assertEqual(evidence.uncertainty, "lighting_like_band")

    def test_narrow_highlight_cannot_validate_the_full_width_of_a_shadow(self):
        evidence = measure_border(strip((0, 0, SIDE, 4, GOLD), (0, 4, SIDE, 16, SHADOW)), BODY)
        self.assertEqual(evidence.width, 16)
        self.assertEqual(evidence.uncertainty, "lighting_like_band")

    def test_fold_with_substantially_different_local_widths_warns(self):
        evidence = measure_border(strip((0, 0, 32, 8, GOLD), (32, 0, SIDE, 17, GOLD)), BODY)
        self.assertEqual(evidence.continuity, 1)
        self.assertEqual(evidence.uncertainty, "uncertain_band_width")

    def test_thin_and_tone_on_tone_border_candidates_are_not_absence(self):
        cases = ((2, GOLD, "uncertain_band_width"), (12, (71, 100, 83), "weak_edge_contrast"))
        for width, colour, reason in cases:
            with self.subTest(reason=reason):
                evidence = measure_border(strip((0, 0, SIDE, width, colour)), BODY)
                self.assertGreater(evidence.width, 0)
                self.assertEqual(evidence.uncertainty, reason)

    def test_small_isolated_speck_does_not_become_a_band(self):
        evidence = measure_border(strip((10, 1, 11, 3, GOLD)), BODY)
        self.assertEqual(evidence.width, 0)
        self.assertIsNone(evidence.uncertainty)

    def test_incorrect_dimensions_fail(self):
        with self.assertRaises(ValueError):
            measure_border(strip()[:-1], BODY)


if __name__ == "__main__":
    unittest.main()
