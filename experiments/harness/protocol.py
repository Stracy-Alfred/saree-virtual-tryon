"""Frozen EXP-0.1 study data, separate from model-independent contracts."""

from dataclasses import dataclass

from .contracts import Case, ContractError


@dataclass(frozen=True)
class Job:
    job_id: str
    case_id: str
    candidate_id: str
    arm: str
    seed: int
    split: str
    material_condition: str = "correct"


@dataclass(frozen=True)
class Study:
    cases: tuple[Case, ...]
    jobs: tuple[Job, ...]
    worn_reference_cases: tuple[str, ...]
    smoke_job_ids: tuple[str, ...]


def build_study(include_ablations: bool = False) -> Study:
    if type(include_ablations) is not bool:
        raise ContractError("INVALID_ABLATION_FLAG")
    return _build_study(include_ablations, validate=True)


def _build_study(include_ablations: bool, *, validate: bool) -> Study:

    cases = []
    for person, garments, split in (
        ("P01", ("G01", "G02"), "calibration"),
        ("P02", ("G01", "G02"), "calibration"),
        ("P03", ("G03", "G04", "G05", "G06", "G07", "G08"), "holdout"),
        ("P04", ("G03", "G04", "G05", "G06", "G07", "G08"), "holdout"),
        ("P05", ("G03", "G04", "G05", "G06", "G07", "G08"), "holdout"),
        ("P06", ("G03", "G04", "G05", "G06", "G07", "G08"), "holdout"),
        ("P07", ("G03", "G04", "G05", "G06", "G07", "G08"), "holdout"),
        ("P08", ("G03", "G04", "G05", "G06", "G07", "G08"), "holdout"),
    ):
        cases.extend(Case(f"{person}-{garment}", person, garment, split,
                          "cotton" if garment in ("G01", "G03", "G04", "G05") else "silk")
                     for garment in garments)
    case_index = {case.case_id: case for case in cases}

    refs = ("P01-G01", "P01-G02", "P02-G01", "P02-G02",
            "P03-G03", "P03-G06", "P04-G04", "P04-G07",
            "P05-G05", "P05-G08", "P06-G03", "P06-G07",
            "P07-G04", "P07-G08", "P08-G05", "P08-G06")
    jobs = []
    smoke = []

    def add(candidate, case_id, arm, seed, condition="correct"):
        split = case_index[case_id].split
        job_id = f"{candidate}-{case_id}-{arm}-{seed}-{condition}"
        jobs.append(Job(job_id, case_id, candidate, arm, seed, split, condition))
        return job_id

    p1_smoke = (("P01-G01", 101), ("P02-G02", 101), ("P01-G02", 101),
                ("P02-G01", 101), ("P01-G01", 202), ("P02-G02", 202))
    for case_id, seed in p1_smoke:
        smoke.append(add("P1", case_id, "S1", seed))
    p1_cells = [(case.case_id, arm, seed) for case in cases if case.split == "calibration"
                for arm in ("S1",) for seed in (101, 202)]
    p1_done = {(case_id, "S1", seed) for case_id, seed in p1_smoke}
    for case_id, arm, seed in p1_cells:
        if (case_id, arm, seed) not in p1_done:
            add("P1", case_id, arm, seed)

    p2_smoke = (("P01-G01", "S1"), ("P01-G01", "G3"),
                ("P02-G02", "S1"), ("P02-G02", "G3"),
                ("P01-G02", "S1"), ("P02-G01", "S1"))
    for case_id, arm in p2_smoke:
        smoke.append(add("P2", case_id, arm, 101))
    p2_cal = [(case.case_id, arm, seed) for case in cases if case.split == "calibration"
              for seed in (101, 202) for arm in (("S1", "G3") if seed == 101 else ("G3", "S1"))]
    p2_done = {(case_id, arm, 101) for case_id, arm in p2_smoke}
    for case_id, arm, seed in p2_cal:
        if (case_id, arm, seed) not in p2_done:
            add("P2", case_id, arm, seed)

    if include_ablations:
        for case in cases:
            if case.split == "calibration":
                for condition in ("omitted", "wrong"):
                    for seed in (101, 202):
                        add("P2", case.case_id, "S1", seed, condition)

    for person in (f"P{i:02}" for i in range(3, 9)):
        for garment in (f"G{i:02}" for i in range(3, 9)):
            case_id = f"{person}-{garment}"
            if case_id not in case_index:
                continue
            for seed in (101, 202):
                # P1 has only S1. P2 reverses paired arm order by seed.
                add("P1", case_id, "S1", seed)
                for arm in (("S1", "G3") if seed == 101 else ("G3", "S1")):
                    add("P2", case_id, arm, seed)

    study = Study(tuple(cases), tuple(jobs), refs, tuple(smoke))
    if validate:
        validate_study(study)
    return study


def validate_study(study: Study) -> None:
    if type(study) is not Study or type(study.cases) is not tuple or type(study.jobs) is not tuple:
        raise ContractError("INVALID_STUDY")
    if (any(type(case) is not Case for case in study.cases)
            or any(type(job) is not Job for job in study.jobs)
            or type(study.worn_reference_cases) is not tuple
            or type(study.smoke_job_ids) is not tuple):
        raise ContractError("INVALID_STUDY_RECORD")
    if len(study.cases) != 40 or len({c.case_id for c in study.cases}) != 40:
        raise ContractError("INVALID_CASE_SET")
    cases = {c.case_id: c for c in study.cases}
    calibration_people = {"P01", "P02"}
    calibration_garments = {"G01", "G02"}
    for case in study.cases:
        expected_material = ("cotton" if case.garment_id in ("G01", "G03", "G04", "G05") else "silk")
        if (type(case) is not Case or case.case_id != f"{case.person_id}-{case.garment_id}"
                or case.material != expected_material):
            raise ContractError("INVALID_CASE")
        if case.split == "calibration":
            if case.person_id not in calibration_people or case.garment_id not in calibration_garments:
                raise ContractError("PARTITION_OVERLAP")
        elif case.split == "holdout":
            if case.person_id in calibration_people or case.garment_id in calibration_garments:
                raise ContractError("PARTITION_OVERLAP")
        else:
            raise ContractError("INVALID_SPLIT")
    expected_refs = ("P01-G01", "P01-G02", "P02-G01", "P02-G02",
                     "P03-G03", "P03-G06", "P04-G04", "P04-G07",
                     "P05-G05", "P05-G08", "P06-G03", "P06-G07",
                     "P07-G04", "P07-G08", "P08-G05", "P08-G06")
    if study.worn_reference_cases != expected_refs:
        raise ContractError("INVALID_REFERENCE_SET")
    if len(study.jobs) not in (240, 256) or len({j.job_id for j in study.jobs}) != len(study.jobs):
        raise ContractError("INVALID_JOB_SET")
    for job in study.jobs:
        if (type(job) is not Job or job.case_id not in cases or job.split != cases[job.case_id].split
                or type(job.seed) is not int or job.seed not in (101, 202)
                or job.candidate_id not in ("P1", "P2")
                or job.arm not in (("S1",) if job.candidate_id == "P1" else ("S1", "G3"))
                or job.material_condition not in ("correct", "omitted", "wrong")):
            raise ContractError("INVALID_JOB")
    canonical = _build_study(len(study.jobs) == 256, validate=False)
    if study.jobs != canonical.jobs or study.smoke_job_ids != canonical.smoke_job_ids:
        raise ContractError("JOB_ORDER_OR_CELL_MISMATCH")
    return None
