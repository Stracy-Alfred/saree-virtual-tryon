"""Check that fabric identity and assessability precede comparisons."""

from dataclasses import replace
import unittest

from mvp.fidelity import Crop, RegionPair
from mvp.fidelity.correspondence import assess_correspondence


def region(name, reference=(0, 0, 40, 40), generated=None, **kwargs):
    return RegionPair(
        name, Crop(reference), Crop(reference if generated is None else generated),
        registered=kwargs.pop("registered", True), **kwargs,
    )


def geometry(*pairs):
    result = {}
    for pair in pairs:
        dimensions = []
        for crop in (pair.reference, pair.generated):
            left, top, right, bottom = crop.box
            size = (right - left, bottom - top)
            dimensions.append(size[::-1] if crop.quarter_turns % 2 else size)
        result[pair.region] = tuple(dimensions)
    return result


def assess(*pairs):
    return assess_correspondence({pair.region: pair for pair in pairs}, geometry(*pairs))


class CorrespondenceTests(unittest.TestCase):
    def test_missing_physical_edges_cannot_be_treated_as_borderless(self):
        reasons = assess(region("body"))
        self.assertIsNone(reasons["body"])
        for missing in ("edge_a", "edge_b", "pallu", "pleat"):
            self.assertEqual(reasons[missing], "region_unavailable")

    def test_partial_occluded_and_unavailable_areas_cannot_establish_match(self):
        for state in ("partial", "occluded", "unavailable"):
            with self.subTest(state=state):
                self.assertEqual(assess(region("pallu", visibility=state))["pallu"],
                                 "region_visibility_uncertain")

    def test_unregistered_edge_abstains_and_cannot_invalidate_confirmed_edge(self):
        reasons = assess(region("edge_a"), region("edge_b", registered=False))
        self.assertIsNone(reasons["edge_a"])
        self.assertEqual(reasons["edge_b"], "region_unregistered")

    def test_physical_edges_may_touch_but_cannot_use_overlapping_pixels(self):
        edge_a = region("edge_a")
        adjacent = region("edge_b", (40, 0, 80, 40))
        self.assertIsNone(assess(edge_a, adjacent)["edge_a"])
        shared = replace(adjacent, generated=Crop((39, 0, 79, 40)))
        reasons = assess(edge_a, shared)
        self.assertEqual(reasons["edge_a"], "edge_mapping_ambiguous")
        self.assertEqual(reasons["edge_b"], "edge_mapping_ambiguous")

    def test_near_duplicate_pallu_and_pleat_do_not_count_as_two_observations(self):
        pallu = region("pallu")
        separated = region("pleat", (35, 0, 75, 40))
        self.assertIsNone(assess(pallu, separated)["pleat"])
        shared = replace(separated, generated=Crop((5, 0, 45, 40)))
        reasons = assess(pallu, shared)
        self.assertEqual(reasons["pallu"], "region_mapping_ambiguous")
        self.assertEqual(reasons["pleat"], "region_mapping_ambiguous")

    def test_exact_duplicate_body_and_pallu_cannot_certify_both_regions(self):
        reasons = assess(region("body"), region("pallu"))
        self.assertEqual(reasons["body"], "region_mapping_ambiguous")
        self.assertEqual(reasons["pallu"], "region_mapping_ambiguous")

    def test_geometry_uses_oriented_aspect_and_rejects_undersampled_crops(self):
        rotated = region("pallu", (0, 0, 60, 24), (0, 0, 24, 60))
        self.assertEqual(assess(rotated)["pallu"], "region_unregistered")
        oriented = replace(rotated, generated=Crop(rotated.generated.box, 1))
        self.assertIsNone(assess(oriented)["pallu"])
        small = region("pleat", (0, 0, 40, 23))
        self.assertEqual(assess(small)["pleat"], "region_unregistered")

    def test_alignment_can_erase_a_deliberately_moved_motif(self):
        reference = (0, 1, 1, 0, 0, 0, 0, 0)
        moved = (0, 0) + reference[:-2]
        self.assertGreater(sum(a != b for a, b in zip(reference, moved)), 0)
        self.assertEqual(sum(a != b for a, b in zip(reference, moved[2:] + (0, 0))), 0)

        confirmed = region("pallu")
        unconfirmed = replace(confirmed, registered=False)
        self.assertIsNone(assess(confirmed)["pallu"])
        self.assertEqual(assess(unconfirmed)["pallu"], "region_unregistered")

    def test_missing_dimensions_are_malformed_not_missing_evidence(self):
        with self.assertRaises(ValueError):
            assess_correspondence({"pallu": region("pallu")}, {})
