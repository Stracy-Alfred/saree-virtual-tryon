"""Synthetic metadata contracts; no image decoding, filesystem access or AI."""

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import re


class ContractError(ValueError):
    """A fixed, payload-free reason code."""


@dataclass(frozen=True)
class Source:
    source_id: str
    role: str
    owner_id: str
    split: str
    sha256: str
    synthetic: bool = True


@dataclass(frozen=True)
class Case:
    case_id: str
    person_id: str
    garment_id: str
    split: str
    material: str = "unspecified"


@dataclass(frozen=True)
class Consent:
    subject_id: str
    purpose: str
    valid_from: int
    expires_at: int
    revoked: bool = False


@dataclass(frozen=True)
class InputPolicy:
    arm: str
    ordered_roles: tuple[str, ...]
    person_roles: tuple[str, ...] = ("person",)


@dataclass(frozen=True)
class Capability:
    candidate_id: str
    supported_arms: tuple[str, ...]


@dataclass(frozen=True)
class Request:
    case_id: str
    candidate_id: str
    arm: str
    source_ids: tuple[str, ...]


def validate_request(request: Request, case: Case, sources: tuple[Source, ...],
                     consents: tuple[Consent, ...], policy: InputPolicy,
                     capability: Capability, payloads: Mapping[str, bytes], now: int,
                     purpose: str = "synthetic_contract") -> tuple[str, ...]:
    """Admit synthetic byte handles using explicit policy, never caller roles.

    This checks fabricated records; a flag or hash does not certify consent,
    privacy, image validity or real-world ownership. No bytes leave this call.
    """
    if (type(request) is not Request
            or not all(_token(v) for v in (request.case_id, request.candidate_id, request.arm))
            or not _tokens(request.source_ids)):
        raise ContractError("INVALID_REQUEST")
    if (type(case) is not Case
            or not all(_token(v) for v in (case.case_id, case.person_id, case.garment_id, case.split))
            or case.person_id == case.garment_id):
        raise ContractError("INVALID_CASE")
    if (type(policy) is not InputPolicy or not _token(policy.arm)
            or not _tokens(policy.ordered_roles)
            or not _tokens(policy.person_roles, allow_empty=True)
            or not set(policy.person_roles) <= set(policy.ordered_roles)):
        raise ContractError("INVALID_POLICY")
    if (type(capability) is not Capability or not _token(capability.candidate_id)
            or not _tokens(capability.supported_arms)):
        raise ContractError("INVALID_CAPABILITY")
    if type(now) is not int or now < 0:
        raise ContractError("INVALID_TIME")
    if not _token(purpose):
        raise ContractError("INVALID_PURPOSE")
    if request.case_id != case.case_id:
        raise ContractError("CASE_MISMATCH")
    if request.candidate_id != capability.candidate_id:
        raise ContractError("CANDIDATE_MISMATCH")
    if request.arm != policy.arm or request.arm not in capability.supported_arms:
        raise ContractError("UNSUPPORTED_ARM")
    if len(request.source_ids) != len(policy.ordered_roles):
        raise ContractError("VIEW_COUNT")
    if type(sources) is not tuple or not isinstance(payloads, Mapping):
        raise ContractError("INVALID_MANIFEST")
    source_index = {}
    for source in sources:
        if (type(source) is not Source
                or not all(_token(v) for v in (source.source_id, source.role, source.owner_id, source.split))):
            raise ContractError("INVALID_SOURCE")
        if source.synthetic is not True:
            raise ContractError("NON_SYNTHETIC_SOURCE")
        if not isinstance(source.sha256, str) or re.fullmatch(r"[0-9a-f]{64}", source.sha256) is None:
            raise ContractError("INVALID_DIGEST")
        if source.source_id in source_index:
            raise ContractError("DUPLICATE_SOURCE")
        source_index[source.source_id] = source

    if type(consents) is not tuple:
        raise ContractError("INVALID_CONSENT")
    consent_index = {}
    for consent in consents:
        if (type(consent) is not Consent or not _token(consent.subject_id)
                or not _token(consent.purpose) or type(consent.valid_from) is not int
                or type(consent.expires_at) is not int or consent.valid_from < 0
                or consent.expires_at <= consent.valid_from or type(consent.revoked) is not bool):
            raise ContractError("INVALID_CONSENT")
        key = (consent.subject_id, consent.purpose)
        if key in consent_index:
            raise ContractError("DUPLICATE_CONSENT")
        consent_index[key] = consent
    for subject in (case.person_id, case.garment_id):
        consent = consent_index.get((subject, purpose))
        if consent is None:
            raise ContractError("CONSENT_MISSING")
        if consent.revoked or not consent.valid_from <= now < consent.expires_at:
            raise ContractError("CONSENT_INVALID")

    forbidden = {"worn_reference", "evaluator_annotation", "colour_check"}
    for source_id, expected_role in zip(request.source_ids, policy.ordered_roles):
        source = source_index.get(source_id)
        if source is None:
            raise ContractError("UNKNOWN_SOURCE")
        role = source.role.lower()
        if (role in forbidden or role.startswith(("worn_", "reference_", "evaluator_", "evaluation_"))
                or role in {"holdout_reference", "participant_review", "region_annotation"}):
            raise ContractError("EVALUATION_SOURCE")
        if source.role != expected_role:
            raise ContractError("ROLE_ORDER")
        owner = case.person_id if source.role in policy.person_roles else case.garment_id
        if source.owner_id != owner:
            raise ContractError("OWNER_MISMATCH")
        if source.split != case.split:
            raise ContractError("SPLIT_MISMATCH")
        if source_id not in payloads:
            raise ContractError("MISSING_PAYLOAD")
        content = payloads[source_id]
        if type(content) is not bytes or not content:
            raise ContractError("INVALID_PAYLOAD")
        if hashlib.sha256(content).hexdigest() != source.sha256:
            raise ContractError("HASH_MISMATCH")
    return request.source_ids


def _token(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", value) is not None


def _tokens(value: object, *, allow_empty: bool = False) -> bool:
    return (type(value) is tuple and (bool(value) or allow_empty)
            and all(_token(item) for item in value) and len(set(value)) == len(value))
