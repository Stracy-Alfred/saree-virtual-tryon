"""H01-H04: reject observable contract violations before simulated work."""

import hashlib
import unittest
from dataclasses import replace

from experiments.harness.contracts import (
    Capability, Case, Consent, ContractError, InputPolicy, Request, Source,
    validate_request,
)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.case = Case("C01", "P01", "G01", "calibration")
        self.payloads = {"I01": b"fabricated person", "I02": b"fabricated textile",
                         "I03": b"fabricated border", "I04": b"fabricated pallu"}
        self.sources = tuple(
            Source(key, role, owner, "calibration", hashlib.sha256(self.payloads[key]).hexdigest())
            for key, role, owner in (("I01", "person", "P01"), ("I02", "overview", "G01"),
                                     ("I03", "border", "G01"), ("I04", "pallu", "G01"))
        )
        self.consents = (Consent("P01", "synthetic_contract", 10, 20),
                         Consent("G01", "synthetic_contract", 10, 20))
        self.policy = InputPolicy("S1", ("person", "overview"))
        self.capability = Capability("BASELINE", ("S1", "G3"))
        self.request = Request("C01", "BASELINE", "S1", ("I01", "I02"))

    def admit(self, **changes):
        values = dict(request=self.request, case=self.case, sources=self.sources,
                      consents=self.consents, policy=self.policy, capability=self.capability,
                      payloads=self.payloads, now=10)
        values.update(changes)
        return validate_request(**values)

    def rejected(self, code, **changes):
        with self.assertRaises(ContractError) as error:
            self.admit(**changes)
        self.assertEqual(str(error.exception), code)

    def test_valid_single_view_returns_only_allowed_handles(self):
        self.assertEqual(self.admit(), ("I01", "I02"))

    def test_valid_guided_input_preserves_order(self):
        self.assertEqual(self.admit(
            request=replace(self.request, arm="G3", source_ids=("I01", "I02", "I03", "I04")),
            policy=InputPolicy("G3", ("person", "overview", "border", "pallu"))),
            ("I01", "I02", "I03", "I04"))

    def test_future_candidate_and_arm_use_policy_not_model_names(self):
        self.assertEqual(self.admit(
            request=replace(self.request, candidate_id="FUTURE", arm="CUSTOM"),
            policy=InputPolicy("CUSTOM", ("person", "overview")),
            capability=Capability("FUTURE", ("CUSTOM",))), ("I01", "I02"))

    def test_wrong_count_order_and_duplicate_handles_rejected(self):
        for ids in (("I01",), ("I02", "I01"), ("I01", "I02", "I03"), ("I01", "I01")):
            with self.subTest(ids=ids):
                with self.assertRaises(ContractError):
                    self.admit(request=replace(self.request, source_ids=ids))

    def test_unsupported_arm_and_wrong_candidate_rejected(self):
        self.rejected("UNSUPPORTED_ARM", capability=Capability("BASELINE", ("OTHER",)))
        self.rejected("CANDIDATE_MISMATCH", capability=Capability("OTHER", ("S1",)))

    def test_case_mismatch_rejected(self):
        self.rejected("CASE_MISMATCH", request=replace(self.request, case_id="C02"))

    def test_unknown_source_and_duplicate_manifest_ids_rejected(self):
        self.rejected("UNKNOWN_SOURCE", request=replace(self.request, source_ids=("I01", "UNKNOWN")))
        self.rejected("DUPLICATE_SOURCE", sources=self.sources + (self.sources[0],))

    def test_wrong_person_or_garment_owner_rejected(self):
        for index in (0, 1):
            with self.subTest(index=index):
                items = list(self.sources)
                items[index] = replace(items[index], owner_id="OTHER")
                self.rejected("OWNER_MISMATCH", sources=tuple(items))

    def test_cross_partition_source_rejected(self):
        self.rejected("SPLIT_MISMATCH", sources=(replace(self.sources[0], split="holdout"),) + self.sources[1:])

    def test_evaluation_roles_never_enter_conditioning_even_if_policy_changed(self):
        for role in ("worn_reference", "evaluator_annotation", "colour_check",
                     "holdout_reference", "region_annotation", "evaluation_mask"):
            with self.subTest(role=role):
                self.rejected("EVALUATION_SOURCE", sources=(self.sources[0], replace(self.sources[1], role=role)) + self.sources[2:],
                              policy=InputPolicy("S1", ("person", role)))

    def test_materialized_non_synthetic_record_rejected(self):
        self.rejected("NON_SYNTHETIC_SOURCE", sources=(replace(self.sources[0], synthetic=False),) + self.sources[1:])

    def test_mutated_bytes_are_rejected_without_changing_original_hash(self):
        original = self.sources[1].sha256
        mutated = dict(self.payloads, I02=b"tampered synthetic bytes")
        self.rejected("HASH_MISMATCH", payloads=mutated)
        self.assertEqual(self.sources[1].sha256, original)
        self.assertEqual(self.admit(), ("I01", "I02"))

    def test_missing_payload_and_non_bytes_rejected(self):
        self.rejected("MISSING_PAYLOAD", payloads={"I01": b"fabricated person"})
        self.rejected("INVALID_PAYLOAD", payloads=dict(self.payloads, I02="not bytes"))

    def test_malformed_digest_rejected(self):
        self.rejected("INVALID_DIGEST", sources=(replace(self.sources[0], sha256="bad"),) + self.sources[1:])

    def test_consent_is_half_open_and_checks_person_and_garment(self):
        self.assertEqual(self.admit(now=19), ("I01", "I02"))
        for moment in (9, 20):
            with self.subTest(moment=moment):
                self.rejected("CONSENT_INVALID", now=moment)
        for missing_index in (0, 1):
            with self.subTest(missing_index=missing_index):
                self.rejected("CONSENT_MISSING", consents=(self.consents[1 - missing_index],))

    def test_revocation_wrong_purpose_and_duplicate_consent_rejected(self):
        self.rejected("CONSENT_INVALID", consents=(replace(self.consents[0], revoked=True), self.consents[1]))
        self.rejected("CONSENT_MISSING", consents=(replace(self.consents[0], purpose="training"), self.consents[1]))
        self.rejected("DUPLICATE_CONSENT", consents=self.consents + (self.consents[0],))

    def test_boolean_invalid_interval_and_bad_policy_types_rejected(self):
        self.rejected("INVALID_TIME", now=True)
        self.rejected("INVALID_CONSENT", consents=(replace(self.consents[0], expires_at=10), self.consents[1]))
        self.rejected("INVALID_CONSENT", consents=(replace(self.consents[0], revoked="false"), self.consents[1]))
        self.rejected("INVALID_POLICY", policy=InputPolicy("S1", ("person", "person")))
        self.rejected("INVALID_REQUEST", request=replace(self.request, source_ids=["I01", "I02"]))

    def test_error_does_not_echo_arbitrary_user_payload(self):
        marker = "SYNTHETIC_PRIVATE_MARKER/path/credential"
        with self.assertRaises(ContractError) as error:
            self.admit(request=replace(self.request, case_id=marker))
        self.assertEqual(str(error.exception), "INVALID_REQUEST")
        self.assertNotIn(marker, str(error.exception))


if __name__ == "__main__":
    unittest.main()
