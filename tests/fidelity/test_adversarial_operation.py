"""Adversarial checks for scope and decision confidence in the isolated evaluator."""

from collections import Counter
from dataclasses import replace
import json
import unittest

from PIL import Image

from mvp.fidelity import Crop, RegionPair, evaluate
from mvp import fidelity
from tests.fidelity import fixtures as fabric
from tests.fidelity.test_challenge_matrix import evaluate_case, matrix


def _pairs():
    return [RegionPair(region, Crop(fabric.BOXES[region]), Crop(fabric.BOXES[region]),
                       registered=True, colour_calibrated=True) for region in fabric.REGIONS]


def _category(report, name):
    return next(item for item in report.categories if item.name == name)


def assessment_counts():
    """Report category decisions without grouping warnings and abstentions."""
    counts = {}
    for case in matrix():
        assessment = _category(evaluate_case(case, fidelity), case.category).assessment
        if assessment in ("pass", "reject"):
            label = ("TP" if case.changed else "FP") if assessment == "reject" else ("FN" if case.changed else "TN")
        else:
            label = f"{assessment}_{'changed' if case.changed else 'control'}"
        counts.setdefault(case.category, Counter())[label] += 1
    return counts


class AdversarialOperationTests(unittest.TestCase):
    def test_one_edge_copied_to_the_other_does_not_preserve_asymmetric_design(self):
        gold = fabric.bordered(18, fabric.GOLD)
        burgundy = fabric.bordered(18, fabric.BURGUNDY)
        source = fabric.canvas(edge_a=gold, edge_b=burgundy)
        result = fabric.canvas(edge_a=gold, edge_b=gold)

        report = evaluate(source, result, _pairs())

        border = _category(report, "border")
        self.assertEqual((border.assessment, border.confidence), ("reject", "supported"))
        self.assertIn(("edge_b", "border_design_changed"),
                      {(finding.region, finding.code) for finding in report.findings})
        self.assertFalse(any(finding.region == "edge_a" and finding.category == "border" for finding in report.findings))
        self.assertFalse(any(finding.code == "border_width_changed" for finding in report.findings))

    def test_wrong_edge_placement_is_reviewed_even_when_pixels_have_the_same_palette(self):
        attached = fabric.bordered(12)
        detached = fabric.plain()
        detached.paste(fabric.GOLD, (0, 18, fabric.SIDE, 30))
        self.assertEqual(attached.histogram(), detached.histogram())

        report = evaluate(fabric.canvas(edge_a=attached), fabric.canvas(edge_a=detached), _pairs())

        border = _category(report, "border")
        self.assertEqual((border.assessment, border.confidence), ("abstain", "limited"))
        self.assertIn("edge_a", border.unassessed_regions)
        self.assertTrue(any(finding.region == "edge_a" and finding.code == "border_uncertain" and finding.abstained
                            for finding in report.findings))

    def test_visible_pallu_edit_is_still_reported_when_pleat_is_occluded(self):
        pallu = fabric.pallu_design()
        altered = pallu.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.assertEqual(pallu.histogram(), altered.histogram())
        pairs = [replace(pair, visibility="occluded") if pair.region == "pleat" else pair for pair in _pairs()]

        report = evaluate(fabric.canvas(pallu=pallu), fabric.canvas(pallu=altered), pairs)

        artwork = _category(report, "pallu_pleat")
        self.assertEqual((artwork.assessment, artwork.confidence), ("reject", "limited"))
        self.assertEqual(artwork.assessed_regions, ("pallu",))
        self.assertEqual(artwork.unassessed_regions, ("pleat",))
        self.assertTrue(any(finding.region == "pleat" and finding.abstained for finding in report.findings))
        self.assertTrue(any(finding.code == "pallu_design_changed" and finding.severity == "reject"
                            for finding in report.findings))

    def test_similar_edge_shapes_under_unverified_light_cannot_confirm_an_invented_border(self):
        source = fabric.canvas()
        result = fabric.canvas(edge_b=fabric.bordered(18, fabric.BURGUNDY))
        pairs = [replace(pair, colour_calibrated=False) if pair.region == "edge_b" else pair for pair in _pairs()]

        report = evaluate(source, result, pairs)

        self.assertEqual(report.assessment, "abstain")
        self.assertTrue(report.review_required)
        self.assertEqual(_category(report, "border").unassessed_regions, ("edge_b",))
        self.assertFalse(any(finding.code == "border_added" for finding in report.findings))


if __name__ == "__main__":
    print(json.dumps({"assessments": assessment_counts()}, indent=2))
