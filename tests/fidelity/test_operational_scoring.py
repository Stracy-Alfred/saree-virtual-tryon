"""Coverage, abstention and input validation for the evaluator's operational report."""

from dataclasses import asdict
import json
import unittest

from mvp.fidelity import Crop, RegionPair, evaluate
from tests.fidelity import fixtures as fabric


def paired(region, **flags):
    crop = Crop(fabric.BOXES[region])
    return RegionPair(region, crop, crop, **{"registered": True, "colour_calibrated": True, **flags})


def category(report, name):
    return next(item for item in report.categories if item.name == name)


class OperationalScoringTests(unittest.TestCase):
    def test_missing_regions_explicitly_abstain_without_numeric_confidence(self):
        image = fabric.canvas()
        report = evaluate(image, image, ())
        self.assertEqual((report.outcome, report.assessment, report.review_required), ("warning", "abstain", True))
        self.assertEqual(len(report.categories), 5)
        for item in report.categories:
            self.assertEqual((item.assessment, item.confidence, item.score), ("abstain", "none", None))
            self.assertFalse(item.assessed_regions)
            self.assertTrue(item.unassessed_regions)
        self.assertTrue(all(item.abstained and item.reason for item in report.findings))

    def test_complete_evidence_is_deterministic_and_serializable(self):
        image = fabric.canvas(edge_a=fabric.bordered(16))
        pairs = [paired(region) for region in fabric.REGIONS]
        report = evaluate(image, image, pairs)
        self.assertEqual(report, evaluate(image, image, pairs[::-1]))
        self.assertEqual((report.assessment, report.review_required), ("pass", False))
        self.assertTrue(all(item.confidence == "supported" for item in report.categories))
        self.assertFalse(any(item.unassessed_regions for item in report.categories))
        self.assertEqual(json.loads(json.dumps(asdict(report)))["assessment"], "pass")

    def test_confirmed_defect_retains_reject_despite_missing_edge(self):
        reference = fabric.canvas()
        result = fabric.canvas(edge_a=fabric.bordered(16))
        report = evaluate(reference, result, [paired("edge_a"), paired("body")])
        border = category(report, "border")
        self.assertEqual((report.assessment, report.review_required), ("reject", True))
        self.assertEqual((border.assessment, border.confidence, border.score), ("reject", "limited", 0))
        self.assertEqual(border.assessed_regions, ("edge_a",))
        self.assertEqual(border.unassessed_regions, ("edge_b",))
        findings = {item.code: item for item in report.findings if item.category == "border"}
        self.assertFalse(findings["border_added"].abstained)
        self.assertTrue(findings["region_unavailable"].abstained)

    def test_measured_texture_warning_stays_separate_from_abstention(self):
        reference = fabric.canvas(body=fabric.textured())
        report = evaluate(reference, fabric.canvas(), [paired(region) for region in fabric.REGIONS])
        texture = category(report, "texture")
        self.assertEqual((texture.assessment, texture.confidence, texture.score), ("warning", "limited", 50))
        self.assertEqual(texture.unassessed_regions, ())
        finding = next(item for item in report.findings if item.code == "texture_changed")
        self.assertFalse(finding.abstained)

    def test_clipped_and_dark_pixel_mixture_cannot_support_colour_rejection(self):
        unreliable = fabric.plain((0, 0, 0))
        unreliable.paste((255, 255, 255), (fabric.SIDE // 2, 0, fabric.SIDE, fabric.SIDE))
        report = evaluate(fabric.canvas(body=unreliable, edge_a=fabric.bordered(16)),
                          fabric.canvas(body=fabric.plain(fabric.BURGUNDY), edge_a=fabric.bordered(16)),
                          [paired("body"), paired("edge_a")])
        self.assertEqual(category(report, "colour").assessment, "abstain")
        self.assertEqual(category(report, "border").assessment, "abstain")
        body_colour = [item for item in report.findings if item.category == "colour" and item.region == "body"]
        self.assertEqual([(item.code, item.severity, item.abstained) for item in body_colour],
                         [("colour_signal_unreliable", "warning", True)])

    def test_malformed_flags_and_empty_text_cannot_pass_as_absent_regions(self):
        image = fabric.canvas()
        crop = Crop(fabric.BOXES["body"])
        cases = ("", b"", [paired("body", registered=1)], [paired("body", colour_calibrated=1)],
                 [paired("body", visibility="invisible")], [paired("body", visibility=["visible"])],
                 [paired("body"), paired("body")], [RegionPair(["body"], crop, crop)])
        for pairs in cases:
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                evaluate(image, image, pairs)

    def test_invalid_crop_tuple_flags_and_bounds_raise(self):
        image = fabric.canvas()
        valid = Crop(fabric.BOXES["body"])
        for crop in (Crop((False, 0, 32, 32)), Crop((0, 0, 32, 32), True),
                     Crop((-1, 0, 32, 32)), Crop((0, 0, 32, 0)), Crop((0, 0, 9000, 32))):
            with self.subTest(crop=crop), self.assertRaises(ValueError):
                evaluate(image, image, [RegionPair("body", crop, valid, True, True)])


if __name__ == "__main__":
    unittest.main()
