"""Controls and corruptions for the experimental textile fidelity evaluator."""

import unittest
from unittest.mock import patch

from PIL import Image

from mvp.fidelity import Crop, RegionPair, evaluate
from tests.fidelity import fixtures as fabric


def pair(region, *, generated=None, registered=True, colour_calibrated=True):
    reference = Crop(fabric.BOXES[region])
    return RegionPair(
        region,
        reference,
        reference if generated is None else generated,
        registered=registered,
        colour_calibrated=colour_calibrated,
    )


def compare(reference, generated, **overrides):
    pairs = {region: pair(region) for region in fabric.REGIONS}
    pairs.update(overrides)
    return evaluate(reference, generated, [candidate for candidate in pairs.values() if candidate is not None])


class TextileFidelityTests(unittest.TestCase):
    def assert_finding(self, report, code, region, outcome="reject"):
        observed = {(finding.code, finding.region) for finding in report.findings}
        self.assertIn((code, region), observed)
        self.assertEqual(report.outcome, outcome)
        self.assertTrue(all(finding.reason.strip() for finding in report.findings))

    def test_all_ten_reference_types_pass_when_each_visible_panel_matches(self):
        cases = fabric.reference_cases()
        self.assertEqual(len(cases), 10)
        for label, reference in cases.items():
            with self.subTest(label=label):
                report = compare(reference, reference.copy())
                self.assertEqual(report.outcome, "pass", report.findings)
                self.assertTrue(report.categories)
                for category in report.categories:
                    self.assertEqual(category.outcome, "pass")
                    self.assertGreaterEqual(category.score, 0)
                    self.assertLessEqual(category.score, 100)
                self.assertTrue(report.comparisons)
                for metric in report.comparisons:
                    self.assertEqual(metric.reference, metric.generated)

    def test_borderless_reference_does_not_allow_a_contrast_border(self):
        report = compare(fabric.canvas(), fabric.canvas(edge_a=fabric.bordered(16)))
        self.assert_finding(report, "border_added", "edge_a")
        self.assertNotIn(("border_added", "edge_b"), {(f.code, f.region) for f in report.findings})
        width = next(metric for metric in report.comparisons
                     if metric.region == "edge_a" and metric.measure == "edge_band_width_fraction")
        self.assertEqual(width.reference, 0)
        self.assertAlmostEqual(width.generated, 16 / fabric.SIDE, delta=0.04)

    def test_single_edge_reference_does_not_allow_copying_the_border_to_the_other_edge(self):
        lower_edge = fabric.bordered(16)
        report = compare(fabric.canvas(edge_b=lower_edge), fabric.canvas(edge_a=lower_edge, edge_b=lower_edge))
        self.assert_finding(report, "border_added", "edge_a")
        self.assertNotIn(("border_added", "edge_b"), {(f.code, f.region) for f in report.findings})

    def test_uniform_edge_crop_without_visible_interior_warns_on_border(self):
        report = compare(fabric.canvas(), fabric.canvas(edge_a=fabric.plain(fabric.GOLD)))
        border = next(f for f in report.findings if f.code == "border_uncertain" and f.region == "edge_a")
        self.assertEqual(border.severity, "warning")
        self.assertNotIn("border_added", {finding.code for finding in report.findings})
        self.assertEqual(next(item.outcome for item in report.categories if item.name == "border"), "warning")

    def test_visible_reference_border_removal_is_detected(self):
        report = compare(fabric.canvas(edge_b=fabric.bordered(16)), fabric.canvas())
        self.assert_finding(report, "border_removed", "edge_b")

    def test_asymmetry_is_owned_by_the_physical_edge(self):
        first = fabric.bordered(10)
        second = fabric.bordered(23, fabric.BURGUNDY)
        report = compare(fabric.canvas(edge_a=first, edge_b=second), fabric.canvas(edge_a=second, edge_b=first))
        for region in ("edge_a", "edge_b"):
            self.assert_finding(report, "border_width_changed", region)
            self.assert_finding(report, "border_design_changed", region)

    def test_single_width_change_does_not_require_a_design_or_palette_change(self):
        reference = fabric.canvas(edge_a=fabric.bordered(10), edge_b=fabric.bordered(23, fabric.BURGUNDY))
        generated = fabric.canvas(edge_a=fabric.bordered(27), edge_b=fabric.bordered(23, fabric.BURGUNDY))
        report = compare(reference, generated)
        self.assert_finding(report, "border_width_changed", "edge_a")
        self.assertNotIn(("border_width_changed", "edge_b"), {(f.code, f.region) for f in report.findings})

    def test_localized_new_and_missing_motifs_are_different_findings(self):
        reference = fabric.canvas(body=fabric.patterned(fabric.SPARSE))
        added = fabric.canvas(body=fabric.patterned((*fabric.SPARSE, (37, 36))))
        removed = fabric.canvas(body=fabric.patterned(fabric.SPARSE[:1]))
        self.assert_finding(compare(reference, added), "motif_added", "body")
        self.assert_finding(compare(reference, removed), "motif_removed", "body")

    def test_motif_redistribution_can_preserve_the_overall_histogram(self):
        reference_panel = fabric.patterned(fabric.SPARSE)
        changed_panel = reference_panel.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.assertEqual(reference_panel.histogram(), changed_panel.histogram())
        report = compare(fabric.canvas(body=reference_panel), fabric.canvas(body=changed_panel))
        self.assert_finding(report, "motif_distribution_changed", "body")

    def test_motif_positions_are_distinguished_with_a_single_chromaticity(self):
        reference_panel = fabric.patterned(fabric.SPARSE, background=(72, 72, 72), color=(188, 188, 188))
        same = fabric.canvas(body=reference_panel)
        moved = fabric.canvas(body=reference_panel.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        self.assertEqual(compare(same, same.copy()).outcome, "pass")
        report = compare(same, moved)
        self.assert_finding(report, "motif_distribution_changed", "body")
        self.assertNotIn("contrast_colour_added", {finding.code for finding in report.findings})

    def test_plain_to_dense_pattern_and_dense_pattern_to_plain(self):
        plain = fabric.canvas()
        dense = fabric.canvas(body=fabric.patterned(fabric.DENSE))
        self.assert_finding(compare(plain, dense), "pattern_added", "body")
        self.assert_finding(compare(dense, plain), "pattern_lost", "body")

    def test_invented_embroidery_like_stitches_change_visible_texture(self):
        report = compare(fabric.canvas(), fabric.canvas(body=fabric.embroidered()))
        self.assert_finding(report, "texture_changed", "body")

    def test_loss_of_faint_weave_changes_visible_texture(self):
        report = compare(fabric.canvas(body=fabric.textured()), fabric.canvas())
        self.assert_finding(report, "texture_changed", "body", outcome="warning")
        texture = next(category for category in report.categories if category.name == "texture")
        self.assertEqual((texture.outcome, texture.score), ("warning", 50.0))

    def test_pallu_rearrangement_is_detected_despite_the_same_palette_and_histogram(self):
        reference_panel = fabric.pallu_design()
        changed_panel = reference_panel.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.assertEqual(reference_panel.histogram(), changed_panel.histogram())
        report = compare(fabric.canvas(pallu=reference_panel), fabric.canvas(pallu=changed_panel))
        self.assert_finding(report, "pallu_design_changed", "pallu")

    def test_replaced_artwork_on_registered_pleat_is_a_localized_finding(self):
        report = compare(
            fabric.canvas(pleat=fabric.patterned(fabric.SPARSE)),
            fabric.canvas(pleat=fabric.patterned(fabric.DENSE)),
        )
        self.assert_finding(report, "pleat_artwork_changed", "pleat")
        finding = next(f for f in report.findings if f.code == "pleat_artwork_changed")
        for box in (finding.reference_box, finding.generated_box):
            outer = fabric.BOXES["pleat"]
            self.assertTrue(outer[0] <= box[0] < box[2] <= outer[2])
            self.assertTrue(outer[1] <= box[1] < box[3] <= outer[3])

    def test_calibrated_major_body_colour_shift(self):
        report = compare(fabric.canvas(), fabric.canvas(body=fabric.plain(fabric.BURGUNDY)))
        self.assert_finding(report, "colour_shift", "body")

    def test_large_neutral_lightness_change_is_visible_under_calibrated_conditions(self):
        reference = fabric.canvas(body=fabric.plain((55, 55, 55)))
        generated = fabric.canvas(body=fabric.plain((165, 165, 165)))
        self.assert_finding(compare(reference, generated), "colour_shift", "body")

    def test_invented_contrast_panel_is_detected(self):
        report = compare(fabric.canvas(), fabric.canvas(body=fabric.contrast_panel()))
        self.assert_finding(report, "contrast_colour_added", "body")

    def test_neutral_exposure_and_unassessed_background_do_not_change_the_fabric(self):
        reference = fabric.canvas(body=fabric.patterned(fabric.SPARSE))
        body = fabric.patterned(
            fabric.SPARSE,
            background=tuple(channel + 12 for channel in fabric.BASE),
            color=tuple(channel + 12 for channel in fabric.GOLD),
        )
        generated = fabric.canvas(body=body, background=(226, 170, 118))
        report = compare(reference, generated)
        self.assertEqual(report.outcome, "pass", report.findings)

    def test_unavailable_and_unregistered_pallu_require_warning(self):
        reference = fabric.canvas(pallu=fabric.pallu_design())
        hidden = compare(reference, fabric.canvas(), pallu=None)
        self.assert_finding(hidden, "region_unavailable", "pallu", outcome="warning")
        unregistered = compare(reference, fabric.canvas(), pallu=pair("pallu", registered=False))
        self.assert_finding(unregistered, "region_unregistered", "pallu", outcome="warning")
        self.assertNotIn("pallu_design_changed", {finding.code for finding in unregistered.findings})

    def test_dark_pallu_does_not_support_a_reliable_colour_or_artwork_verdict(self):
        reference = fabric.canvas(pallu=fabric.plain((17, 17, 17)))
        generated = fabric.canvas(pallu=fabric.plain((7, 7, 32)))
        report = compare(reference, generated)
        self.assert_finding(report, "colour_signal_unreliable", "pallu", outcome="warning")
        self.assertNotIn("pallu_design_changed", {finding.code for finding in report.findings})

    def test_duplicate_generated_edge_does_not_prove_both_physical_edges(self):
        sample = fabric.bordered(16)
        image = fabric.canvas(edge_a=sample, edge_b=sample)
        report = compare(image, image.copy(), edge_b=pair("edge_b", generated=Crop(fabric.BOXES["edge_a"])))
        self.assert_finding(report, "edge_mapping_ambiguous", "edge_b", outcome="warning")

    def test_uniform_edges_without_a_readable_body_anchor_are_uncertain(self):
        image = fabric.canvas()
        report = compare(image, image.copy(), body=None)
        self.assert_finding(report, "border_uncertain", "edge_a", outcome="warning")
        self.assert_finding(report, "border_uncertain", "edge_b", outcome="warning")
        border = next(category for category in report.categories if category.name == "border")
        self.assertIsNone(border.score)

    def test_one_generated_crop_cannot_establish_both_pallu_and_body_fidelity(self):
        reference = fabric.canvas(pallu=fabric.pallu_design())
        report = compare(reference, reference.copy(), pallu=pair("pallu", generated=Crop(fabric.BOXES["body"])))
        self.assert_finding(report, "region_mapping_ambiguous", "pallu", outcome="warning")
        self.assertNotIn("pallu_design_changed", {finding.code for finding in report.findings})
        category = next(item for item in report.categories if item.name == "pallu_pleat")
        self.assertEqual((category.outcome, category.score), ("warning", None))

    def test_confirmed_invented_border_rejects_even_if_pallu_is_unavailable(self):
        report = compare(fabric.canvas(), fabric.canvas(edge_a=fabric.bordered(16)), pallu=None)
        self.assert_finding(report, "border_added", "edge_a")
        self.assertIn(("region_unavailable", "pallu", "warning"), {
            (finding.code, finding.region, finding.severity) for finding in report.findings
        })

    def test_out_of_bounds_box_is_rejected_before_touching_image_pixels(self):
        image = fabric.canvas()
        bad_pleat = pair("pleat", generated=Crop((0, 0, image.width + 1, image.height)))
        with patch.object(Image.Image, "resize", side_effect=AssertionError("Pixel work began before validation")):
            with self.assertRaisesRegex(ValueError, "inside the image"):
                compare(image, image, pleat=bad_pleat)

    def test_unverified_illumination_prevents_a_colour_verdict(self):
        report = compare(
            fabric.canvas(), fabric.canvas(body=fabric.plain(fabric.BURGUNDY)),
            body=pair("body", colour_calibrated=False),
        )
        self.assert_finding(report, "colour_unverified", "body", outcome="warning")
        self.assertNotIn("colour_shift", {finding.code for finding in report.findings})

    def test_lower_motif_contrast_in_unverified_light_cannot_reject_the_textile(self):
        reference = fabric.canvas(body=fabric.patterned(fabric.SPARSE))
        generated = fabric.canvas(body=fabric.patterned(fabric.SPARSE, color=(73, 101, 83)))
        report = compare(reference, generated, body=pair("body", colour_calibrated=False))
        self.assert_finding(report, "colour_unverified", "body", outcome="warning")
        self.assertFalse(any(finding.severity == "reject" for finding in report.findings))

    def test_declared_quarter_turn_preserves_same_visible_artwork(self):
        panel = fabric.pallu_design()
        reference = fabric.canvas(pallu=panel)
        generated = fabric.canvas(pallu=panel.transpose(Image.Transpose.ROTATE_270))
        report = compare(reference, generated, pallu=pair("pallu", generated=Crop(fabric.BOXES["pallu"], 1)))
        self.assertEqual(report.outcome, "pass", report.findings)


if __name__ == "__main__":
    unittest.main()
