"""H05: independent literal expectations for the frozen EXP-0.1 matrix."""

import unittest
from collections import Counter
from dataclasses import replace

from experiments.harness.contracts import ContractError
from experiments.harness.protocol import Job, Study, build_study, validate_study


class ProtocolTests(unittest.TestCase):
    def test_core_and_optional_counts_and_independent_partitions(self):
        study = build_study()
        self.assertEqual(len(study.cases), 40)
        materials = {case.garment_id: case.material for case in study.cases}
        self.assertEqual(materials, {"G01": "cotton", "G02": "silk", "G03": "cotton",
                                     "G04": "cotton", "G05": "cotton", "G06": "silk",
                                     "G07": "silk", "G08": "silk"})
        self.assertEqual(Counter(c.split for c in study.cases), {"calibration": 4, "holdout": 36})
        self.assertEqual(len(study.jobs), 240)
        self.assertEqual(Counter(j.split for j in study.jobs), {"calibration": 24, "holdout": 216})
        self.assertEqual(Counter(j.candidate_id for j in study.jobs), {"P1": 80, "P2": 160})
        self.assertEqual(Counter(j.arm for j in study.jobs), {"S1": 160, "G3": 80})
        self.assertEqual(len({j.job_id for j in study.jobs}), 240)
        cal_people = {c.person_id for c in study.cases if c.split == "calibration"}
        hold_people = {c.person_id for c in study.cases if c.split == "holdout"}
        cal_garments = {c.garment_id for c in study.cases if c.split == "calibration"}
        hold_garments = {c.garment_id for c in study.cases if c.split == "holdout"}
        self.assertFalse(cal_people & hold_people)
        self.assertFalse(cal_garments & hold_garments)
        self.assertEqual(len(build_study(include_ablations=True).jobs), 256)
        self.assertIsNone(validate_study(study))

    def test_exact_smoke_slots_are_subsets_not_additional_jobs(self):
        study = build_study()
        by_id = {job.job_id: job for job in study.jobs}
        observed = [(by_id[key].candidate_id, by_id[key].case_id, by_id[key].arm, by_id[key].seed)
                    for key in study.smoke_job_ids]
        self.assertEqual(observed, [
            ("P1", "P01-G01", "S1", 101), ("P1", "P02-G02", "S1", 101),
            ("P1", "P01-G02", "S1", 101), ("P1", "P02-G01", "S1", 101),
            ("P1", "P01-G01", "S1", 202), ("P1", "P02-G02", "S1", 202),
            ("P2", "P01-G01", "S1", 101), ("P2", "P01-G01", "G3", 101),
            ("P2", "P02-G02", "S1", 101), ("P2", "P02-G02", "G3", 101),
            ("P2", "P01-G02", "S1", 101), ("P2", "P02-G01", "S1", 101),
        ])
        self.assertEqual(len(set(study.smoke_job_ids)), 12)
        self.assertTrue(all(by_id[key].split == "calibration" for key in study.smoke_job_ids))

    def test_all_calibration_precedes_holdout_and_holdout_arm_order_reverses(self):
        study = build_study(include_ablations=True)
        last_cal = max(i for i, job in enumerate(study.jobs) if job.split == "calibration")
        first_hold = min(i for i, job in enumerate(study.jobs) if job.split == "holdout")
        self.assertLess(last_cal, first_hold)
        jobs = [job for job in study.jobs if job.case_id == "P03-G03" and job.candidate_id == "P2"]
        self.assertEqual([(job.seed, job.arm) for job in jobs],
                         [(101, "S1"), (101, "G3"), (202, "G3"), (202, "S1")])

    def test_material_ablation_only_changes_the_declared_factor(self):
        study = build_study(include_ablations=True)
        extra = [job for job in study.jobs if job.material_condition != "correct"]
        self.assertEqual(len(extra), 16)
        self.assertEqual(Counter(job.material_condition for job in extra), {"omitted": 8, "wrong": 8})
        self.assertEqual({job.candidate_id for job in extra}, {"P2"})
        self.assertEqual({job.arm for job in extra}, {"S1"})
        self.assertEqual({job.split for job in extra}, {"calibration"})
        self.assertEqual({job.case_id for job in extra}, {"P01-G01", "P01-G02", "P02-G01", "P02-G02"})
        self.assertIsNone(validate_study(study))

    def test_worn_references_exact_and_balanced(self):
        study = build_study()
        self.assertEqual(study.worn_reference_cases, (
            "P01-G01", "P01-G02", "P02-G01", "P02-G02",
            "P03-G03", "P03-G06", "P04-G04", "P04-G07", "P05-G05", "P05-G08",
            "P06-G03", "P06-G07", "P07-G04", "P07-G08", "P08-G05", "P08-G06"))
        held = study.worn_reference_cases[4:]
        self.assertEqual(Counter(key[:3] for key in held),
                         {"P03": 2, "P04": 2, "P05": 2, "P06": 2, "P07": 2, "P08": 2})
        self.assertEqual(Counter(key[4:] for key in held),
                         {"G03": 2, "G04": 2, "G05": 2, "G06": 2, "G07": 2, "G08": 2})

    def test_duplicate_case_and_job_ids_rejected_before_indexing(self):
        study = build_study()
        for malformed in (replace(study, cases=study.cases + (study.cases[0],)),
                          replace(study, jobs=study.jobs + (study.jobs[0],))):
            with self.subTest(malformed=type(malformed).__name__):
                with self.assertRaises(ContractError):
                    validate_study(malformed)

    def test_malformed_record_types_fail_with_safe_contract_error(self):
        study = build_study()
        for malformed in (replace(study, jobs=(None,) + study.jobs[1:]),
                          replace(study, cases=(None,) + study.cases[1:]),
                          replace(study, smoke_job_ids=[])):
            with self.subTest(malformed=type(malformed).__name__), self.assertRaises(ContractError):
                validate_study(malformed)

    def test_partition_overlap_and_case_job_split_mismatch_rejected(self):
        study = build_study()
        cases = list(study.cases)
        cases[4] = replace(cases[4], person_id="P01")
        with self.assertRaises(ContractError):
            validate_study(replace(study, cases=tuple(cases)))
        with self.assertRaises(ContractError):
            validate_study(replace(study, jobs=(replace(study.jobs[0], split="holdout"),) + study.jobs[1:]))

    def test_missing_cell_new_seed_forbidden_arm_and_reordered_jobs_rejected(self):
        study = build_study()
        variants = (
            replace(study, jobs=study.jobs[:-1]),
            replace(study, jobs=(replace(study.jobs[0], seed=999),) + study.jobs[1:]),
            replace(study, jobs=(replace(study.jobs[0], arm="G3"),) + study.jobs[1:]),
            replace(study, jobs=tuple(reversed(study.jobs))),
            replace(study, smoke_job_ids=study.smoke_job_ids[:-1]),
            replace(study, worn_reference_cases=study.worn_reference_cases[:-1]),
        )
        for malformed in variants:
            with self.subTest(first_job=malformed.jobs[0].job_id):
                with self.assertRaises(ContractError):
                    validate_study(malformed)

    def test_strict_types_no_boolean_seed_or_non_boolean_ablation_flag(self):
        study = build_study()
        with self.assertRaises(ContractError):
            build_study(include_ablations=1)
        with self.assertRaises(ContractError):
            validate_study(replace(study, jobs=(replace(study.jobs[0], seed=True),) + study.jobs[1:]))
        with self.assertRaises(ContractError):
            validate_study(replace(study, cases=(replace(study.cases[0], material="silk"),)
                                   + study.cases[1:]))
        with self.assertRaises(ContractError):
            validate_study(replace(study, cases=list(study.cases)))


if __name__ == "__main__":
    unittest.main()
