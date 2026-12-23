import unittest

from mvp.fidelity.annotation import IndependentReview, PanelObservation, reconcile_reviews


def panel(region, visibility="visible", **facts):
    return PanelObservation(region, visibility, tuple(facts.items()))


def indexed(*reviews):
    return {(item.region, item.field): item for item in reconcile_reviews(reviews)}


class AnnotationTests(unittest.TestCase):
    def test_agreed_independent_annotations_preserve_physical_edge_identity(self):
        reference = (
            panel("edge_a", border_presence="present", border_colour="gold", border_width=0.10),
            panel("edge_b", border_presence="absent"),
        )
        generated = (
            panel("edge_a", border_presence="present", border_colour="gold", border_width=0.21),
            panel("edge_b", border_presence="present"),
        )
        results = indexed(IndependentReview(1, reference, generated), IndependentReview(2, reference, generated))
        self.assertEqual(results["edge_a", "border_colour"].status, "match")
        self.assertEqual(results["edge_a", "border_width"].status, "change")
        self.assertEqual(results["edge_b", "border_presence"].status, "change")
        self.assertEqual(results["edge_b", "border_width"].reason, "not_applicable")

    def test_unrated_and_occluded_panels_do_not_establish_fidelity(self):
        reference = (panel("pallu", artwork="design-1"), panel("pleat", artwork="design-1"))
        generated = (panel("pallu", "occluded"), panel("pleat"))
        first = IndependentReview(1, reference, generated)
        second = IndependentReview(2, reference, generated)
        result = indexed(first, second)
        self.assertEqual(result["pallu", "artwork"].reason, "not_fully_visible")
        self.assertEqual(result["pleat", "artwork"].reason, "unrated")
        self.assertEqual(result["body", "motif_density"].reason, "missing_region")
        self.assertEqual(result["pallu", "artwork"].status, "abstain")

    def test_reviewers_must_agree_on_actual_observations(self):
        first = IndependentReview(1, (panel("pallu", artwork="design-1"),),
                                  (panel("pallu", artwork="design-2"),))
        second = IndependentReview(2, (panel("pallu", artwork="design-1"),),
                                   (panel("pallu", artwork="design-3"),))
        result = indexed(first, second)["pallu", "artwork"]
        self.assertEqual((result.status, result.reason), ("abstain", "reviewer_disagreement"))

    def test_border_texture_and_motif_details_remain_separately_annotatable(self):
        source = (panel("body", motif_placement=(0, 2), motif_density="sparse", texture="matte",
                        main_colour="green", contrast_colour="none"),)
        result = (panel("body", motif_placement=(0, 3), motif_density="sparse", texture="sheen",
                        main_colour="green", contrast_colour="gold"),)
        findings = indexed(IndependentReview(1, source, result), IndependentReview(2, source, result))
        self.assertEqual(findings["body", "main_colour"].status, "match")
        self.assertEqual(findings["body", "motif_density"].status, "match")
        for field in ("motif_placement", "contrast_colour", "texture"):
            self.assertEqual(findings["body", field].status, "change")

    def test_count_requires_distinct_reviewers(self):
        self.assertTrue(all(row.reason == "insufficient_reviewers" for row in reconcile_reviews(())))
        review = IndependentReview(1, (), ())
        with self.assertRaises(ValueError):
            reconcile_reviews((review, review))

    def test_incoherent_or_unbounded_record_is_rejected(self):
        cases = (
            panel("edge_a", border_presence="absent", border_width=0.2),
            panel("body", motif_placement=(4, 2)),
            panel("edge_a", border_presence="present", border_width=float("nan")),
            panel("pallu", artwork="private URL https://example.invalid/secret"),
            PanelObservation("body", "visible", (("main_colour", "green"), ("main_colour", "red"))),
        )
        for invalid in cases:
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    reconcile_reviews((IndependentReview(1, (invalid,), ()),))

    def test_relative_width_tolerance_and_disagreement_are_conservative(self):
        review = IndependentReview(1, (panel("edge_a", border_presence="present", border_width=0.20),),
                                   (panel("edge_a", border_presence="present", border_width=0.25),))
        agreeing = IndependentReview(2, (panel("edge_a", border_presence="present", border_width=0.22),),
                                     (panel("edge_a", border_presence="present", border_width=0.24),))
        self.assertEqual(indexed(review, agreeing)["edge_a", "border_width"].status, "match")
        disagreeing = IndependentReview(3, (panel("edge_a", border_presence="present", border_width=0.18),),
                                        (panel("edge_a", border_presence="present", border_width=0.25),))
        self.assertEqual(indexed(review, disagreeing)["edge_a", "border_width"].reason,
                         "reviewer_disagreement")


if __name__ == "__main__":
    unittest.main()
