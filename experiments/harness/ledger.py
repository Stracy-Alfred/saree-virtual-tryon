"""Deterministic, model-free attempt accounting and simulated resource gates."""

from dataclasses import dataclass
import re


class LedgerError(ValueError):
    """Safe reason code without arbitrary record content."""


@dataclass(frozen=True)
class Limits:
    seconds: int
    cost_cents: int
    bytes: int
    jobs: int


@dataclass(frozen=True)
class Usage:
    seconds: int | None
    cost_cents: int | None
    bytes: int | None
    jobs: int | None


class Ledger:
    TERMINAL = frozenset({"complete", "failed", "blocked", "timeout", "cancelled", "not_run"})
    def __init__(self, planned_job_ids, *, job_subjects=None):
        if type(planned_job_ids) is not tuple or not planned_job_ids:
            raise LedgerError("INVALID_PLAN")
        if any(not _job_id(value) for value in planned_job_ids) or len(set(planned_job_ids)) != len(planned_job_ids):
            raise LedgerError("INVALID_JOB_IDS")
        self._planned = planned_job_ids
        self._statuses = {}
        self._open_failure = None
        self._reserved = Usage(0, 0, 0, 0)
        self._job_subjects = job_subjects or {}
        if (not isinstance(self._job_subjects, dict)
                or any(key not in planned_job_ids or type(value) is not tuple
                       or any(not _opaque(subject) for subject in value)
                       for key, value in self._job_subjects.items())):
            raise LedgerError("INVALID_JOB_SUBJECTS")
        self._revoked_subjects = set()
        self._states = {job_id: "planned" for job_id in planned_job_ids}

    @property
    def reserved(self):
        return self._reserved

    def status(self, job_id):
        if job_id not in self._states:
            raise LedgerError("UNKNOWN_JOB")
        return self._states[job_id]

    def start(self, job_id):
        if job_id not in self._states or self._states[job_id] != "planned":
            raise LedgerError("JOB_NOT_STARTABLE")
        if (self._open_failure is not None
                or set(self._job_subjects.get(job_id, ())) & self._revoked_subjects):
            raise LedgerError("DEPENDENT_STEP_BLOCKED")
        self._states[job_id] = "running"

    def revoke_subject(self, subject_id):
        if not _opaque(subject_id):
            raise LedgerError("INVALID_SUBJECT")
        self._revoked_subjects.add(subject_id)
        cancelled = []
        for job_id, subjects in self._job_subjects.items():
            if subject_id in subjects and self._states[job_id] == "running":
                self._states[job_id] = "cancelled"
                self._statuses[job_id] = "cancelled"
                cancelled.append(job_id)
        return tuple(cancelled)

    def finish(self, job_id, status):
        if job_id not in self._planned:
            raise LedgerError("UNKNOWN_JOB")
        if status not in self.TERMINAL:
            raise LedgerError("INVALID_TERMINAL_STATUS")
        if job_id in self._statuses:
            raise LedgerError("JOB_ALREADY_TERMINAL")
        self._statuses[job_id] = status
        self._states[job_id] = status

    def reserve(self, usage: Usage, limits: Limits):
        if self._open_failure is not None:
            raise LedgerError("DEPENDENT_STEP_BLOCKED")
        if type(usage) is not Usage or type(limits) is not Limits:
            raise LedgerError("INVALID_BUDGET_RECORD")
        values = (usage.seconds, usage.cost_cents, usage.bytes, usage.jobs)
        caps = (limits.seconds, limits.cost_cents, limits.bytes, limits.jobs)
        if any(type(value) is not int or value < 0 for value in values + caps):
            raise LedgerError("UNKNOWN_OR_INVALID_USAGE")
        total = tuple(a + b for a, b in zip((self._reserved.seconds, self._reserved.cost_cents,
                                             self._reserved.bytes, self._reserved.jobs), values))
        if any(value > cap for value, cap in zip(total, caps)):
            raise LedgerError("RESOURCE_CAP")
        if total[3] > len(self._planned):
            raise LedgerError("JOB_CAP")
        self._reserved = Usage(*total)
        return True

    def fail_step(self, opaque_id, reason_code):
        if not _opaque(opaque_id) or not _opaque(reason_code):
            raise LedgerError("INVALID_FAILURE_RECORD")
        if self._open_failure is not None:
            raise LedgerError("FAILURE_ALREADY_OPEN")
        self._open_failure = (opaque_id, reason_code)

    def resolve_failure(self, opaque_id, evidence_code):
        if self._open_failure is None or self._open_failure[0] != opaque_id or not _opaque(evidence_code):
            raise LedgerError("FAILURE_RESOLUTION_MISMATCH")
        self._open_failure = None

    def report(self):
        counts = {status: 0 for status in sorted(self.TERMINAL)}
        for status in self._statuses.values():
            counts[status] += 1
        counts["pending"] = len(self._planned) - len(self._statuses)
        return {
            "simulated": True,
            "planned": len(self._planned),
            "attempted": len(self._statuses),
            "statuses": counts,
            "incomplete": bool(counts["pending"] or counts["blocked"] or self._open_failure),
            "decision": "NOT_ASSESSED",
            "ai_result": "NOT_MEASURED",
        }


def safe_log_record(job_id, status):
    """Return only an opaque job ID and enumerated status; no payload fields."""
    if not _job_id(job_id) or status not in Ledger.TERMINAL | {"planned", "running"}:
        raise LedgerError("INVALID_SAFE_LOG_RECORD")
    return {"job_id": job_id, "status": status, "simulated": True}


def _opaque(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Z][A-Z0-9_-]{0,31}", value) is not None


def _job_id(value):
    return (isinstance(value, str)
            and re.fullmatch(r"P[12]-P\d{2}-G\d{2}-(?:S1|G3)-(?:101|202)-(?:correct|omitted|wrong)", value) is not None)
