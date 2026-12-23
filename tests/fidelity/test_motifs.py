"""Competing occupancy and spatial-component checks on fabricated colour patches."""

import unittest

from mvp.fidelity.motifs import compare_motif_sizes


_SIDE = 64
_BODY = (60, 90, 70)
_THREAD = (214, 169, 78)


def patch(*rectangles, body=_BODY, thread=_THREAD):
    pixels = [body] * (_SIDE * _SIDE)
    for center_x, center_y, width, height in rectangles:
        top = center_y - height // 2
        left = center_x - width // 2
        for row in range(top, top + height):
            start = row * _SIDE + left
            pixels[start:start + width] = [thread] * width
    return pixels


def compare(reference, generated):
    return compare_motif_sizes(reference, generated, side=_SIDE)


class MotifSizeTests(unittest.TestCase):
    def test_matched_components_detect_opposite_resizes_with_equal_global_occupancy(self):
        reference = patch((15, 17, 8, 8), (46, 44, 14, 14))
        generated = patch((15, 17, 14, 14), (46, 44, 8, 8))
        self.assertEqual(reference.count(_THREAD), generated.count(_THREAD))
        evidence = compare(reference, generated)
        self.assertEqual(evidence.matched_count, 2)
        self.assertEqual(evidence.resized_count, 2)
        self.assertEqual(evidence.reference_coverage, evidence.generated_coverage)
        self.assertAlmostEqual(evidence.max_area_ratio, 196 / 64)

    def test_one_resized_component_is_distinguished_from_its_unchanged_neighbor(self):
        reference = patch((15, 17, 8, 8), (46, 44, 8, 8))
        generated = patch((15, 17, 12, 12), (46, 44, 8, 8))
        evidence = compare(reference, generated)
        self.assertEqual(evidence.matched_count, 2)
        self.assertEqual(evidence.resized_count, 1)
        self.assertEqual(evidence.reference_coverage, 128 / 4096)
        self.assertEqual(evidence.generated_coverage, 208 / 4096)

    def test_dimmed_registered_patch_retains_motif_sizes(self):
        reference = patch((15, 17, 10, 10), (46, 44, 14, 14))
        generated = [tuple(round(channel * 0.70) for channel in pixel) for pixel in reference]
        evidence = compare(reference, generated)
        self.assertEqual(evidence.matched_count, 2)
        self.assertEqual(evidence.resized_count, 0)
        self.assertEqual(evidence.max_area_ratio, 1)

    def test_small_rounding_or_registration_shift_stays_below_resize_threshold(self):
        reference = patch((15, 17, 10, 10), (46, 44, 14, 14))
        generated = patch((16, 18, 11, 11), (46, 44, 14, 14))
        evidence = compare(reference, generated)
        self.assertEqual(evidence.matched_count, 2)
        self.assertEqual(evidence.resized_count, 0)
        self.assertAlmostEqual(evidence.max_area_ratio, 1.21)

    def test_relocation_addition_removal_and_stretching_all_abstain_on_size(self):
        reference = patch((15, 17, 10, 10), (46, 44, 14, 14))
        variants = {
            "relocated": patch((20, 17, 10, 10), (46, 44, 14, 14)),
            "added": patch((15, 17, 10, 10), (46, 44, 14, 14), (46, 16, 8, 8)),
            "removed": patch((46, 44, 14, 14)),
            "stretched": patch((15, 17, 16, 10), (46, 44, 14, 14)),
        }
        for case, generated in variants.items():
            with self.subTest(case=case):
                self.assertIsNone(compare(reference, generated))

    def test_dark_intrusion_and_crop_boundary_prevent_a_size_claim(self):
        reference = patch((15, 17, 10, 10), (46, 44, 14, 14))
        occluded = reference.copy()
        for y in range(12, 22):
            start = y * _SIDE + 10
            occluded[start:start + 3] = [(5, 7, 5)] * 3
        clipped = patch((5, 17, 10, 10), (46, 44, 14, 14))
        self.assertIsNone(compare(reference, occluded))
        self.assertIsNone(compare(clipped, clipped))

    def test_uniform_and_achromatic_fabric_do_not_supply_chromatic_instances(self):
        blank = patch()
        grayscale = patch((15, 17, 10, 10), (46, 44, 14, 14), body=(61, 61, 61), thread=(163, 163, 163))
        self.assertIsNone(compare(blank, blank))
        self.assertIsNone(compare(grayscale, grayscale))

    def test_invalid_tile_sizes_fail_before_comparison(self):
        with self.assertRaisesRegex(ValueError, "square RGB patches"):
            compare_motif_sizes(patch(), [], side=_SIDE)


if __name__ == "__main__":
    unittest.main()
