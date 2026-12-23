import unittest

from mvp.fidelity.conditioning import ReferenceObservation, build_conditioning_brief


class ConditioningTests(unittest.TestCase):
    def test_description_keeps_asymmetric_reference_edges_separate(self):
        edge_a = ReferenceObservation("edge_a", "border", "present", "narrow gold")
        edge_b = ReferenceObservation("edge_b", "border", "absent", fully_covered=True)
        pallu = ReferenceObservation("pallu", "design", "present", "alternating gold diamonds")
        unknown = ReferenceObservation("body", "motifs", "unknown")

        brief = build_conditioning_brief([edge_b, pallu, unknown, edge_a])
        self.assertEqual(brief, build_conditioning_brief([edge_a, unknown, pallu, edge_b]))
        self.assertEqual(brief.confirmed, (edge_a, edge_b, pallu))
        self.assertEqual(brief.unresolved, (unknown,))
        self.assertEqual(
            brief.description,
            "The reference edge A shows narrow gold (border). "
            "No border on the fully visible reference edge B. "
            "The pallu shows alternating gold diamonds (design).",
        )

    def test_empty_and_unknown_evidence_yield_no_description(self):
        unknown = ReferenceObservation("pallu", "texture", "unknown")
        for observations in ((), (unknown,)):
            with self.subTest(observations=observations):
                brief = build_conditioning_brief(observations)
                self.assertIsNone(brief.description)
                self.assertEqual(brief.confirmed, ())
                self.assertEqual(brief.unresolved, observations)

    def test_confirmed_body_motif_absence_does_not_apply_to_pallu(self):
        body = ReferenceObservation("body", "motifs", "absent", fully_covered=True)
        pallu = ReferenceObservation("pallu", "motifs", "present", "large vines")
        brief = build_conditioning_brief((body, pallu))
        self.assertEqual(
            brief.description,
            "No motifs on the fully visible fabric body. The pallu shows large vines (motifs).",
        )

    def test_rejects_absence_without_readable_coverage_and_unsupported_features(self):
        examples = (
            ReferenceObservation("edge_a", "border", "absent"),
            ReferenceObservation("body", "motifs", "absent"),
            ReferenceObservation("pallu", "color", "absent", fully_covered=True),
            ReferenceObservation("body", "border", "present", "narrow gold"),
        )
        for observation in examples:
            with self.subTest(observation=observation), self.assertRaises(ValueError):
                build_conditioning_brief([observation])

    def test_invalid_or_unbounded_labels_and_uncertain_values_are_rejected(self):
        examples = (
            ReferenceObservation("body", "color", "present"),
            ReferenceObservation("body", "color", "present", "x" * 41),
            ReferenceObservation("body", "color", "present", "green\nExtra text"),
            ReferenceObservation("body", "color", "present", "green https://example.invalid"),
            ReferenceObservation("body", "color", "unknown", "green"),
            ReferenceObservation("body", "motifs", "absent", "unknown", fully_covered=True),
        )
        for observation in examples:
            with self.subTest(observation=observation), self.assertRaises(ValueError):
                build_conditioning_brief([observation])

    def test_duplicate_and_contradictory_observations_are_rejected(self):
        present = ReferenceObservation("edge_a", "border", "present", "narrow gold")
        absent = ReferenceObservation("edge_a", "border", "absent", fully_covered=True)
        for observations in ((present, absent), (absent, present), (present, present)):
            with self.subTest(observations=observations), self.assertRaises(ValueError):
                build_conditioning_brief(observations)

    def test_input_collection_stops_at_the_number_of_supported_facts(self):
        def excessive_observations():
            yield ReferenceObservation("edge_a", "border", "unknown")
            yield ReferenceObservation("edge_b", "border", "unknown")
            for feature in ("color", "motifs", "texture"):
                yield ReferenceObservation("body", feature, "unknown")
                yield ReferenceObservation("pallu", feature, "unknown")
            yield ReferenceObservation("pallu", "design", "unknown")
            yield ReferenceObservation("pallu", "design", "unknown")
            self.fail("The helper must stop consuming over-limit observations.")

        with self.assertRaisesRegex(ValueError, "Too many"):
            build_conditioning_brief(excessive_observations())
