"""Fixed synthetic challenges and descriptive error counts for the optional evaluator."""

from collections import Counter
from dataclasses import dataclass
import json
import unittest

from PIL import Image

from mvp import fidelity
from tests.fidelity import fixtures as fabric


@dataclass(frozen=True)
class Challenge:
    name: str
    category: str
    region: str
    changed: bool
    reference: Image.Image
    generated: Image.Image
    registered: bool = True
    calibrated: bool = True


def matrix():
    def panel(name, category, region, changed, before, after, *, registered=True, calibrated=True):
        return Challenge(name, category, region, changed, fabric.canvas(**{region: before}),
                         fabric.canvas(**{region: after}), registered, calibrated)

    plain = fabric.plain()
    motif = fabric.patterned(fabric.SPARSE)
    pallu = fabric.pallu_design()
    shadow = fabric.bordered(16, tuple(channel // 2 for channel in fabric.BASE))
    tinted_shadow = fabric.bordered(16, (30, 44, 52))
    interior_stripe = fabric.plain()
    interior_stripe.paste(fabric.GOLD, (0, 16, fabric.SIDE, 29))
    small_band = fabric.bordered(4, (76, 101, 82))
    return (
        panel("plain edge", "border", "edge_a", False, plain, plain),
        panel("same lower edge", "border", "edge_b", False, fabric.bordered(16), fabric.bordered(16)),
        panel("neutral edge shadow", "border", "edge_a", False, plain, shadow),
        panel("tinted edge shadow", "border", "edge_a", False, plain, tinted_shadow),
        panel("unverified inset stripe", "border", "edge_a", False, plain, interior_stripe),
        panel("invented gold edge", "border", "edge_a", True, plain, fabric.bordered(16)),
        panel("missing lower edge", "border", "edge_b", True, fabric.bordered(16), plain),
        panel("widened edge", "border", "edge_a", True, fabric.bordered(10), fabric.bordered(24)),
        panel("faint narrow edge", "border", "edge_a", True, plain, small_band),
        panel("same motif layout", "motif", "body", False, motif, motif),
        panel("new repeated element", "motif", "body", True, motif,
              fabric.patterned((*fabric.SPARSE, (36, 36)))),
        panel("missing element", "motif", "body", True, motif, fabric.patterned(fabric.SPARSE[:1])),
        panel("same-palette motif relocation", "motif", "body", True, motif,
              motif.transpose(Image.Transpose.FLIP_LEFT_RIGHT)),
        panel("larger registered motifs", "motif", "body", True, motif,
              fabric.patterned(tuple((x - 3, y - 3) for x, y in fabric.SPARSE), size=18)),
        panel("matched texture", "texture", "body", False, fabric.textured(), fabric.textured()),
        panel("faint texture loss", "texture", "body", True, fabric.textured(), plain),
        panel("invented stitches", "texture", "body", True, plain, fabric.embroidered()),
        panel("identical palette", "colour", "body", False, plain, plain),
        panel("unverified colour cast", "colour", "body", False, plain, fabric.plain((100, 58, 83)),
              calibrated=False),
        panel("strong hue change", "colour", "body", True, plain, fabric.plain(fabric.BURGUNDY)),
        panel("invented contrast colour", "colour", "body", True, plain, fabric.contrast_panel()),
        panel("identical pallu", "pallu_pleat", "pallu", False, pallu, pallu),
        panel("same-palette pallu rearrangement", "pallu_pleat", "pallu", True, pallu,
              pallu.transpose(Image.Transpose.FLIP_LEFT_RIGHT)),
        panel("unregistered drape geometry", "pallu_pleat", "pallu", False, pallu,
              pallu.transpose(Image.Transpose.FLIP_LEFT_RIGHT), registered=False),
        panel("unregistered altered pallu", "pallu_pleat", "pallu", True, pallu, plain, registered=False),
    )


def evaluate_case(case, evaluator):
    pairs = [evaluator.RegionPair(
        region, evaluator.Crop(fabric.BOXES[region]), evaluator.Crop(fabric.BOXES[region]),
        registered=case.registered if region == case.region else True,
        colour_calibrated=case.calibrated if region == case.region else True,
    ) for region in fabric.REGIONS]
    return evaluator.evaluate(case.reference, case.generated, pairs)


def run_case(case, evaluator):
    report = evaluate_case(case, evaluator)
    return next(category.outcome for category in report.categories if category.name == case.category)


def summarize(evaluator=fidelity):
    counts = {}
    outcomes = {}
    for case in matrix():
        outcome = run_case(case, evaluator)
        label = {
            "reject": "TP" if case.changed else "FP",
            "pass": "FN" if case.changed else "TN",
            "warning": "abstain_changed" if case.changed else "abstain_control",
        }[outcome]
        counts.setdefault(case.category, Counter())[label] += 1
        outcomes[case.name] = outcome
    return counts, outcomes


def histogram_difference(case):
    box = fabric.BOXES[case.region]
    before = case.reference.crop(box).histogram()
    after = case.generated.crop(box).histogram()
    return sum(abs(a - b) for a, b in zip(before, after)) / (6 * fabric.SIDE ** 2)


def oracle_mask_iou(case):
    # Fabricated canvases have a known non-textile background. This is an oracle mask.
    before = [pixel != fabric.BACKGROUND for pixel in case.reference.getdata()]
    after = [pixel != fabric.BACKGROUND for pixel in case.generated.getdata()]
    return sum(a and b for a, b in zip(before, after)) / sum(a or b for a, b in zip(before, after))


class ChallengeMatrixTests(unittest.TestCase):
    def test_equal_palette_comparator_misses_reordered_artwork(self):
        cases = [case for case in matrix() if case.name.startswith("same-palette")]
        self.assertEqual(len(cases), 2)
        for case in cases:
            with self.subTest(case=case.name):
                self.assertEqual(histogram_difference(case), 0)
                self.assertEqual(oracle_mask_iou(case), 1)
                self.assertEqual(run_case(case, fidelity), "reject")

    def test_identical_pixels_cannot_establish_geometric_correspondence(self):
        cases = {case.name: case for case in matrix()}
        artwork = cases["same-palette pallu rearrangement"]
        drape = cases["unregistered drape geometry"]
        self.assertEqual(artwork.generated.tobytes(), drape.generated.tobytes())
        self.assertEqual(run_case(artwork, fidelity), "reject")
        self.assertEqual(run_case(drape, fidelity), "warning")

    def test_shadows_do_not_become_confirmed_borders(self):
        for case in matrix():
            if case.name.endswith("edge shadow"):
                with self.subTest(case=case.name):
                    self.assertEqual(run_case(case, fidelity), "warning")

    def test_a_deliberately_faint_change_is_counted_even_if_it_passes(self):
        faint = next(case for case in matrix() if case.name == "faint narrow edge")
        self.assertTrue(faint.changed)
        self.assertEqual(run_case(faint, fidelity), "warning")

    def test_small_edge_offset_is_not_a_different_border_design(self):
        reference = fabric.canvas(edge_a=fabric.bordered(18))
        band = fabric.plain()
        band.paste(fabric.GOLD, (0, 3, fabric.SIDE, 21))
        case = Challenge("offset", "border", "edge_a", False, reference, fabric.canvas(edge_a=band))
        report = evaluate_case(case, fidelity)
        self.assertIn("border_position_changed", {finding.code for finding in report.findings})
        self.assertNotIn("border_design_changed", {finding.code for finding in report.findings})
        self.assertEqual(run_case(case, fidelity), "warning")

    def test_paired_motif_growth_is_reported_as_a_size_warning(self):
        case = next(case for case in matrix() if case.name == "larger registered motifs")
        report = evaluate_case(case, fidelity)
        self.assertTrue(any(finding.code == "motif_resized" and finding.severity == "warning"
                            for finding in report.findings))
        self.assertEqual(next(item.outcome for item in report.categories if item.name == "motif"), "warning")

    def test_partial_pallu_and_aliased_pleat_abstain(self):
        image = fabric.canvas(pallu=fabric.pallu_design())
        pallu = fidelity.Crop(fabric.BOXES["pallu"])
        pleat = fidelity.Crop(fabric.BOXES["pleat"])
        partial = fidelity.RegionPair("pallu", pallu, pallu, True, True, visibility="partial")
        report = fidelity.evaluate(image, image, [partial])
        self.assertIn(("pallu", "region_visibility_uncertain"),
                      {(finding.region, finding.code) for finding in report.findings})

        left, top, right, bottom = pallu.box
        same_panel = fidelity.Crop((left + 4, top, right + 4, bottom))
        report = fidelity.evaluate(image, image, [fidelity.RegionPair("pallu", pallu, pallu, True, True),
                                                  fidelity.RegionPair("pleat", pleat, same_panel, True, True)])
        warnings = {(finding.region, finding.code) for finding in report.findings}
        self.assertIn(("pallu", "region_mapping_ambiguous"), warnings)
        self.assertIn(("pleat", "region_mapping_ambiguous"), warnings)


if __name__ == "__main__":
    totals, outcomes = summarize()
    print(json.dumps({"counts": totals, "outcomes": outcomes}, indent=2))
