"""Research programmes, evidence, ontologies, decisions, transfer and replication.

All state is kept in immutable records through :class:`il_conduttore.core.Store`.
The module is library-first: source acquisition adapters validate local descriptors
without network access, and every workflow is deterministic and reviewable.
"""

from __future__ import annotations

import math
import re
from typing import Any, ClassVar

from .core import (
    PURPOSES,
    Conflict,
    NotFound,
    Store,
    ValidationError,
    check_id,
    sha256_hex,
)

METHODS = frozenset(
    {
        "literature_review",
        "observation",
        "corpus_analysis",
        "comparison",
        "controlled_computation",
    }
)
SOURCE_TYPES = frozenset({"document", "image", "publication", "website", "structured_data"})
LOCATOR_TYPES = frozenset({"page", "region", "passage", "figure", "record"})
FINDING_OUTCOMES = frozenset({"positive", "negative", "inconclusive"})
FINDING_LINK_CATEGORIES = ("extraction", "dataset", "model", "training", "evaluation")
DISCOVERY_CLASSES = frozenset(
    {"engineering", "methodological", "algorithmic", "operational", "domain"}
)
DECISION_TYPES = frozenset(
    {"model", "dataset", "method", "extraction", "training", "evaluation", "publication", "other"}
)
REPLICATION_OUTCOMES = frozenset({"positive", "negative", "inconclusive", "invalid", "superseded"})
MATURITY_LEVELS = {
    "E0": "Falsifiable hypothesis",
    "E1": "Attributable observation",
    "E2": "Repeated under original conditions",
    "E3": "Independently reproduced within original scope",
    "E4": "Supported by independent, materially different target evidence",
    "E5": "Reviewed, qualified recommendation with explicit applicability and approval",
}
E_LEVELS = tuple(MATURITY_LEVELS)
E_RANK = {level: index for index, level in enumerate(E_LEVELS)}

PROTECTED_KEYS = frozenset(
    {
        "protected",
        "examples",
        "private_examples",
        "source_examples",
        "raw_examples",
        "research_notes",
        "weights",
        "behaviour",
        "behavior",
        "training_data",
        "telemetry",
        "private_telemetry",
    }
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}Z)?$")


def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be non-empty text")
    return value


def _payload(value: Any, what: str) -> Any:
    if isinstance(value, str):
        return _text(value, what)
    if isinstance(value, dict):
        if not value:
            raise ValidationError(f"{what} must not be empty")
        return value
    if isinstance(value, (list, tuple)):
        if not value:
            raise ValidationError(f"{what} must not be empty")
        return list(value)
    raise ValidationError(f"{what} must be non-empty text, object or list")


def _text_list(value: Any, what: str, *, nonempty: bool = True) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{what} must be a list of text values")
    items = list(value)
    if nonempty and not items:
        raise ValidationError(f"{what} must not be empty")
    for item in items:
        _text(item, what)
    return items


def _number01(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{what} must be a number between 0 and 1")
    if not math.isfinite(float(value)) or not 0.0 <= float(value) <= 1.0:
        raise ValidationError(f"{what} must be a number between 0 and 1")
    return float(value)


def _composite_id(prefix: str, value: str) -> str:
    raw = f"{prefix}-{value}"
    if len(raw) <= 80:
        return check_id(raw, "record id")
    return check_id(f"{prefix}-{sha256_hex(raw)[:24]}", "record id")


def _base(pid: str, kind: str, rid: str) -> dict[str, Any]:
    return {"schema_version": 1, "kind": kind, "id": rid, "principal": pid}


def _principal_kinds(store: Store, pid: str) -> list[str]:
    root = store.principal_dir(pid) / "records"
    if not root.exists():
        return []
    return sorted(entry.name for entry in root.iterdir() if entry.is_dir())


def _resolve_ref(
    store: Store,
    default_pid: str | None,
    ref: Any,
    *,
    kinds: tuple[str, ...] | None = None,
) -> tuple[str, str, str, dict[str, Any]]:
    allowed = kinds
    if isinstance(ref, dict):
        if "id" not in ref or "kind" not in ref:
            raise ValidationError(f"reference must contain kind and id: {ref!r}")
        kind = check_id(ref["kind"], "record kind")
        rid = check_id(ref["id"], "record id")
        if allowed is not None and kind not in allowed:
            raise ValidationError(f"reference kind {kind!r} is not allowed")
        pid = ref.get("principal", default_pid)
        if pid is None:
            raise ValidationError("reference is missing a principal")
        pid = check_id(pid, "principal id")
        return pid, kind, rid, store.get_record(pid, kind, rid)
    if not isinstance(ref, str) or not ref.strip():
        raise ValidationError(f"invalid reference: {ref!r}")
    if ":" in ref:
        kind, _, rid = ref.partition(":")
        kind = check_id(kind, "record kind")
        rid = check_id(rid, "record id")
        if allowed is not None and kind not in allowed:
            raise ValidationError(f"reference kind {kind!r} is not allowed")
        if default_pid is None:
            raise ValidationError("principal required for qualified reference")
        return default_pid, kind, rid, store.get_record(default_pid, kind, rid)
    rid = check_id(ref, "record id")
    if default_pid is None:
        raise ValidationError("principal required for reference lookup")
    candidates = list(allowed) if allowed is not None else _principal_kinds(store, default_pid)
    for kind in candidates:
        if store.has_record(default_pid, kind, rid):
            return default_pid, kind, rid, store.get_record(default_pid, kind, rid)
    raise NotFound(f"record {ref!r} not found for {default_pid}")


def _resolve_target(
    store: Store,
    default_pid: str | None,
    ref: Any,
    *,
    kinds: tuple[str, ...] = ("hypotheses", "findings", "claims"),
) -> tuple[str, str, str, dict[str, Any]]:
    if isinstance(ref, dict):
        return _resolve_ref(store, default_pid, ref, kinds=kinds)
    if not isinstance(ref, str) or not ref.strip():
        raise ValidationError(f"invalid target reference: {ref!r}")
    matches: list[tuple[str, str, str, dict[str, Any]]] = []
    if ":" in ref:
        kind, _, rid = ref.partition(":")
        if kind not in kinds:
            raise ValidationError(f"target kind {kind!r} is not allowed")
        pids = [default_pid] if default_pid is not None else store.principal_ids()
        for pid in pids:
            if pid and store.has_record(pid, kind, rid):
                matches.append((pid, kind, rid, store.get_record(pid, kind, rid)))
    else:
        rid = check_id(ref, "record id")
        pids = [default_pid] if default_pid is not None else store.principal_ids()
        for pid in pids:
            if not pid:
                continue
            for kind in kinds:
                if store.has_record(pid, kind, rid):
                    matches.append((pid, kind, rid, store.get_record(pid, kind, rid)))
    if default_pid is not None:
        own = [match for match in matches if match[0] == default_pid]
        if len(own) == 1:
            return own[0]
        if len(own) > 1:
            raise ValidationError(f"ambiguous target reference {ref!r}")
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise NotFound(f"target {ref!r} not found")
    raise ValidationError(f"ambiguous target reference {ref!r}")


def _target_key(pid: str, kind: str, rid: str) -> dict[str, str]:
    return {"principal": pid, "kind": kind, "id": rid}


def _ensure_record(store: Store, pid: str, kind: str, rid: str) -> dict[str, Any]:
    return store.get_record(pid, kind, rid)


def _ref_id(ref: Any) -> str | None:
    if isinstance(ref, str):
        return ref.partition(":")[2] if ":" in ref else ref
    if isinstance(ref, dict) and isinstance(ref.get("id"), str):
        return ref["id"]
    return None


def _ensure_no_protected(value: Any, where: str = "transferable_object") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and key.lower() in PROTECTED_KEYS:
                raise ValidationError(f"{where} must not contain protected field {key!r}")
            _ensure_no_protected(item, where)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _ensure_no_protected(item, where)


class AcquisitionAdapter:
    """Contract for local source acquisition adapters."""

    source_type: ClassVar[str] = ""
    type_fields: ClassVar[tuple[str, ...]] = ()

    def normalize(self, descriptor: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(descriptor, dict):
            raise ValidationError("source descriptor must be an object")
        if descriptor.get("source_type") != self.source_type:
            raise ValidationError(f"descriptor source_type must be {self.source_type!r}")
        identity = _text(descriptor.get("identity"), "source identity")
        revision = _text(descriptor.get("revision"), "source revision")
        date = _text(descriptor.get("date"), "source date")
        if not _DATE_RE.match(date):
            raise ValidationError("source date must be YYYY-MM-DD or YYYY-MM-DDT00:00:00Z")
        permissions = descriptor.get("permissions")
        if not isinstance(permissions, (list, tuple)) or not permissions:
            raise ValidationError("source permissions must be a non-empty list")
        permissions = list(permissions)
        for permission in permissions:
            _text(permission, "source permission")
            if permission not in PURPOSES:
                raise ValidationError(f"unsupported source permission: {permission!r}")
        if "restrictions" not in descriptor:
            raise ValidationError("source restrictions are required")
        restrictions = _text_list(
            descriptor.get("restrictions"), "source restrictions", nonempty=False
        )
        normalized: dict[str, Any] = {
            "source_type": self.source_type,
            "identity": identity,
            "revision": revision,
            "date": date,
            "permissions": permissions,
            "restrictions": restrictions,
        }
        for field in self.type_fields:
            if field not in descriptor:
                raise ValidationError(f"{self.source_type} source requires {field!r}")
            normalized[field] = self._validate_field(field, descriptor[field])
        if "content" in descriptor:
            normalized["content"] = descriptor["content"]
        return normalized

    def _validate_field(self, field: str, value: Any) -> Any:
        if field == "dimensions":
            if isinstance(value, dict):
                try:
                    width = int(value["width"])
                    height = int(value["height"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValidationError("image dimensions require width and height") from exc
            elif isinstance(value, (list, tuple)) and len(value) == 2:
                width, height = value
            else:
                raise ValidationError("image dimensions must be [width, height] or object")
            if isinstance(width, bool) or isinstance(height, bool):
                raise ValidationError("image dimensions must be positive integers")
            if (
                not isinstance(width, int)
                or not isinstance(height, int)
                or width <= 0
                or height <= 0
            ):
                raise ValidationError("image dimensions must be positive integers")
            return {"width": width, "height": height}
        if field in {"page_count", "pages"}:
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValidationError("page count must be a positive integer")
            return value
        if field == "row_count":
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValidationError("row_count must be a non-negative integer")
            return value
        return _text(value, f"source {field}")


class DocumentAdapter(AcquisitionAdapter):
    source_type = "document"
    type_fields = ("title",)


class ImageAdapter(AcquisitionAdapter):
    source_type = "image"
    type_fields = ("dimensions",)


class PublicationAdapter(AcquisitionAdapter):
    source_type = "publication"
    type_fields = ("title", "venue")


class WebsiteAdapter(AcquisitionAdapter):
    source_type = "website"
    type_fields = ("url",)


class StructuredDataAdapter(AcquisitionAdapter):
    source_type = "structured_data"
    type_fields = ("schema",)


ADAPTERS: dict[str, AcquisitionAdapter] = {
    cls.source_type: cls()
    for cls in (
        DocumentAdapter,
        ImageAdapter,
        PublicationAdapter,
        WebsiteAdapter,
        StructuredDataAdapter,
    )
}


class ResearchOffice:
    """Library-first research contracts backed by a harness :class:`Store`."""

    def __init__(self, store: Store):
        self.store = store

    # -- H09: programmes, studies, hypotheses and protocols -------------
    def create_programme(
        self,
        pid: str,
        programme_id: str,
        *,
        title: str,
        objectives: list[str],
        questions: list[str],
        methods: list[str],
        capabilities: list[str] | None = None,
    ) -> dict[str, Any]:
        rid = check_id(programme_id, "programme id")
        _text(title, "programme title")
        objective_list = _text_list(objectives, "programme objectives")
        question_list = _text_list(questions, "programme questions")
        method_list = _text_list(methods, "programme methods")
        for method in method_list:
            if method not in METHODS:
                raise ValidationError(f"unsupported research method: {method!r}")
        record = _base(pid, "programmes", rid)
        record.update(
            {
                "title": title,
                "objectives": objective_list,
                "questions": question_list,
                "methods": method_list,
                "capabilities": _text_list(capabilities or [], "capabilities", nonempty=False),
            }
        )
        return self.store.put_record(pid, "programmes", rid, record)

    def create_study(
        self,
        pid: str,
        study_id: str,
        *,
        programme: str,
        title: str,
        objectives: list[str],
        questions: list[str],
        methods: list[str],
        capabilities: list[str] | None = None,
    ) -> dict[str, Any]:
        rid = check_id(study_id, "study id")
        program_id = check_id(programme, "programme id")
        _ensure_record(self.store, pid, "programmes", program_id)
        _text(title, "study title")
        objective_list = _text_list(objectives, "study objectives")
        question_list = _text_list(questions, "study questions")
        method_list = _text_list(methods, "study methods")
        for method in method_list:
            if method not in METHODS:
                raise ValidationError(f"unsupported research method: {method!r}")
        record = _base(pid, "studies", rid)
        record.update(
            {
                "programme": program_id,
                "title": title,
                "objectives": objective_list,
                "questions": question_list,
                "methods": method_list,
                "capabilities": _text_list(capabilities or [], "capabilities", nonempty=False),
            }
        )
        return self.store.put_record(pid, "studies", rid, record)

    def define_hypothesis(
        self,
        pid: str,
        hypothesis_id: str,
        *,
        study: str,
        statement: str,
        controls: list[str],
        measures: list[str],
        decision_criteria: list[str],
    ) -> dict[str, Any]:
        rid = check_id(hypothesis_id, "hypothesis id")
        study_id = check_id(study, "study id")
        _ensure_record(self.store, pid, "studies", study_id)
        record = _base(pid, "hypotheses", rid)
        record.update(
            {
                "study": study_id,
                "statement": _text(statement, "hypothesis statement"),
                "controls": _text_list(controls, "hypothesis controls"),
                "measures": _text_list(measures, "hypothesis measures"),
                "decision_criteria": _text_list(decision_criteria, "hypothesis decision criteria"),
            }
        )
        return self.store.put_record(pid, "hypotheses", rid, record)

    def define_protocol(
        self,
        pid: str,
        protocol_id: str,
        *,
        study: str,
        hypothesis: str,
        method: str,
        controls: list[str],
        measures: list[str],
        decision_criteria: list[str],
        procedure: str = "",
    ) -> dict[str, Any]:
        rid = check_id(protocol_id, "protocol id")
        study_id = check_id(study, "study id")
        hypothesis_id = check_id(hypothesis, "hypothesis id")
        _ensure_record(self.store, pid, "studies", study_id)
        hypothesis_record = _ensure_record(self.store, pid, "hypotheses", hypothesis_id)
        if hypothesis_record.get("study") != study_id:
            raise ValidationError("hypothesis does not belong to the study")
        if method not in METHODS:
            raise ValidationError(f"unsupported research method: {method!r}")
        record = _base(pid, "protocols", rid)
        record.update(
            {
                "study": study_id,
                "hypothesis": hypothesis_id,
                "method": method,
                "controls": _text_list(controls, "protocol controls"),
                "measures": _text_list(measures, "protocol measures"),
                "decision_criteria": _text_list(decision_criteria, "protocol decision criteria"),
                "procedure": procedure,
            }
        )
        if procedure:
            _text(procedure, "protocol procedure")
        return self.store.put_record(pid, "protocols", rid, record)

    def record_review(
        self,
        pid: str,
        review_id: str,
        *,
        study: str,
        reviewer: str,
        verdict: str,
        notes: str,
    ) -> dict[str, Any]:
        rid = check_id(review_id, "review id")
        study_id = check_id(study, "study id")
        _ensure_record(self.store, pid, "studies", study_id)
        if verdict not in {"approved", "rejected", "changes_requested"}:
            raise ValidationError(f"unsupported review verdict: {verdict!r}")
        record = _base(pid, "reviews", rid)
        record.update(
            {
                "study": study_id,
                "reviewer": _text(reviewer, "reviewer"),
                "verdict": verdict,
                "notes": _text(notes, "review notes"),
            }
        )
        return self.store.put_record(pid, "reviews", rid, record)

    def study_report(self, pid: str, study_id: str) -> dict[str, Any]:
        study = _ensure_record(self.store, pid, "studies", study_id)
        programme = _ensure_record(self.store, pid, "programmes", study["programme"])
        hypotheses = [
            record
            for record in self.store.list_records(pid, "hypotheses")
            if record.get("study") == study_id
        ]
        protocols = [
            record
            for record in self.store.list_records(pid, "protocols")
            if record.get("study") == study_id
        ]
        hypothesis_ids = {record["id"] for record in hypotheses}
        findings = []
        for record in self.store.list_records(pid, "findings"):
            origins = {_ref_id(ref) for ref in record.get("origin_hypotheses", [])}
            if record.get("study") == study_id or origins & hypothesis_ids:
                findings.append(record)
        reviews = [
            record
            for record in self.store.list_records(pid, "reviews")
            if record.get("study") == study_id
        ]
        outcome_counts = {"positive": 0, "negative": 0, "inconclusive": 0}
        for finding in findings:
            outcome = finding.get("outcome")
            if outcome in outcome_counts:
                outcome_counts[outcome] += 1
        reviewed = any(review.get("verdict") == "approved" for review in reviews)
        complete = bool(programme and hypotheses and protocols and findings and reviewed)
        return {
            "programme": programme,
            "study": study,
            "hypotheses": hypotheses,
            "protocols": protocols,
            "findings": findings,
            "reviews": reviews,
            "outcomes": outcome_counts,
            "reviewed": reviewed,
            "complete": complete,
            "trained_model_required": False,
        }

    # -- H10: source acquisition, citations and evidence -----------------
    def acquire_source(
        self,
        pid: str,
        source_id: str,
        descriptor: dict[str, Any],
        *,
        adapter: AcquisitionAdapter | None = None,
    ) -> dict[str, Any]:
        rid = check_id(source_id, "source id")
        if not isinstance(descriptor, dict):
            raise ValidationError("source descriptor must be an object")
        source_type = descriptor.get("source_type")
        if adapter is not None:
            if not isinstance(adapter, AcquisitionAdapter):
                raise ValidationError("adapter must be an AcquisitionAdapter")
            if source_type != adapter.source_type:
                raise ValidationError("descriptor does not match adapter source_type")
            chosen = adapter
        else:
            if not isinstance(source_type, str) or source_type not in ADAPTERS:
                raise ValidationError(f"unsupported source type: {source_type!r}")
            chosen = ADAPTERS[source_type]
        normalized = chosen.normalize(descriptor)
        content = normalized.pop("content", None)
        record = _base(pid, "sources", rid)
        record.update(normalized)
        record["provenance"] = {
            key: normalized[key]
            for key in (
                "source_type",
                "identity",
                "revision",
                "date",
                "permissions",
                "restrictions",
            )
        }
        record["provenance"]["adapter"] = chosen.source_type
        if content is not None:
            if not isinstance(content, (bytes, bytearray, str)):
                raise ValidationError("source content must be bytes or text")
            record["content_digest"] = self.store.put_blob(pid, content)
        return self.store.put_record(pid, "sources", rid, record)

    def cite_source(
        self,
        pid: str,
        citation_id: str,
        *,
        source: str,
        locator: dict[str, Any],
        quote: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        rid = check_id(citation_id, "citation id")
        source_id = check_id(source, "source id")
        _ensure_record(self.store, pid, "sources", source_id)
        normalized = self._validate_locator(pid, locator)
        record = _base(pid, "citations", rid)
        record.update(
            {
                "source": source_id,
                "locator": normalized,
                "quote": quote,
                "note": note,
            }
        )
        if quote is not None:
            _text(quote, "citation quote")
        if note is not None:
            _text(note, "citation note")
        return self.store.put_record(pid, "citations", rid, record)

    def _validate_locator(self, pid: str, locator: Any) -> dict[str, Any]:
        if not isinstance(locator, dict):
            raise ValidationError("citation locator must be an object")
        locator_type = locator.get("type")
        if locator_type not in LOCATOR_TYPES:
            raise ValidationError(f"unsupported citation locator type: {locator_type!r}")
        if locator_type == "page":
            page = locator.get("page")
            if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                raise ValidationError("page locator requires a positive page number")
            return {"type": "page", "page": page}
        if locator_type == "region":
            result: dict[str, Any] = {"type": "region"}
            if "page" in locator:
                page = locator["page"]
                if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                    raise ValidationError("region page must be a positive integer")
                result["page"] = page
            if "bbox" in locator:
                bbox = locator["bbox"]
                if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                    raise ValidationError("region bbox must be [x, y, width, height]")
                for value in bbox:
                    if isinstance(value, bool) or not isinstance(value, (int, float)):
                        raise ValidationError("region bbox values must be numbers")
                if bbox[2] <= 0 or bbox[3] <= 0:
                    raise ValidationError("region bbox width and height must be positive")
                result["bbox"] = list(bbox)
            elif isinstance(locator.get("region"), str) and locator["region"].strip():
                result["region"] = locator["region"]
            else:
                raise ValidationError("region locator requires bbox or region text")
            return result
        if locator_type == "passage":
            if isinstance(locator.get("passage"), str) and locator["passage"].strip():
                return {"type": "passage", "passage": locator["passage"]}
            start, end = locator.get("start"), locator.get("end")
            if (
                isinstance(start, int)
                and not isinstance(start, bool)
                and isinstance(end, int)
                and not isinstance(end, bool)
                and start >= 0
                and end > start
            ):
                return {"type": "passage", "start": start, "end": end}
            raise ValidationError("passage locator requires passage text or start/end offsets")
        if locator_type == "figure":
            figure = locator.get("figure")
            if (
                not isinstance(figure, (str, int))
                or isinstance(figure, bool)
                or not str(figure).strip()
            ):
                raise ValidationError("figure locator requires a figure identifier")
            result = {"type": "figure", "figure": figure}
            if "page" in locator:
                page = locator["page"]
                if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                    raise ValidationError("figure page must be a positive integer")
                result["page"] = page
            return result
        kind = locator.get("kind")
        record_id = locator.get("id")
        record_pid = locator.get("principal", pid)
        if not isinstance(kind, str) or not isinstance(record_id, str):
            raise ValidationError("record locator requires kind and id")
        _, _, _, record = _resolve_ref(
            self.store,
            pid,
            {"principal": record_pid, "kind": kind, "id": record_id},
        )
        return {
            "type": "record",
            "principal": record_pid,
            "kind": kind,
            "id": record["id"],
        }

    def register_evidence(
        self,
        pid: str,
        evidence_id: str,
        *,
        source: str,
        statement: str,
        origin: str,
        independence: str,
        quality: str,
        citation: str | None = None,
        derivative_of: Any = None,
        notes: str = "",
    ) -> dict[str, Any]:
        rid = check_id(evidence_id, "evidence id")
        source_id = check_id(source, "source id")
        _ensure_record(self.store, pid, "sources", source_id)
        _text(statement, "evidence statement")
        if origin not in {"original", "derivative"}:
            raise ValidationError(f"unsupported evidence origin: {origin!r}")
        if independence not in {"independent", "derived", "correlated"}:
            raise ValidationError(f"unsupported evidence independence: {independence!r}")
        if quality not in {"high", "moderate", "low", "unverified"}:
            raise ValidationError(f"unsupported evidence quality: {quality!r}")
        if citation is not None:
            citation_id = check_id(citation, "citation id")
            citation_record = _ensure_record(self.store, pid, "citations", citation_id)
            if citation_record.get("source") != source_id:
                raise ValidationError("citation does not belong to the evidence source")
        if origin == "derivative":
            if derivative_of is None:
                raise ValidationError("derivative evidence requires derivative_of")
            _resolve_ref(
                self.store,
                pid,
                derivative_of,
                kinds=("evidence", "citations", "sources"),
            )
            if independence == "independent":
                raise ValidationError("derivative evidence cannot be independent")
        else:
            if derivative_of is not None:
                raise ValidationError("original evidence cannot have derivative_of")
            if independence == "derived":
                raise ValidationError("original evidence cannot have derived independence")
        record = _base(pid, "evidence", rid)
        record.update(
            {
                "source": source_id,
                "citation": citation,
                "statement": statement,
                "origin": origin,
                "independence": independence,
                "quality": quality,
                "derivative_of": derivative_of,
                "notes": notes,
            }
        )
        if notes:
            _text(notes, "evidence notes")
        return self.store.put_record(pid, "evidence", rid, record)

    def trace_conclusion(self, pid: str, finding_id: str) -> dict[str, Any]:
        finding = _ensure_record(self.store, pid, "findings", finding_id)
        supporting = [
            _resolve_ref(self.store, pid, ref, kinds=("evidence",))[3]
            for ref in finding.get("supporting_evidence", [])
        ]
        contradicting = [
            _resolve_ref(self.store, pid, ref, kinds=("evidence",))[3]
            for ref in finding.get("contradicting_evidence", [])
        ]
        independent_supporting = [
            item["id"]
            for item in supporting
            if item.get("origin") == "original" and item.get("independence") == "independent"
        ]
        derivative_supporting = [
            item["id"] for item in supporting if item.get("origin") == "derivative"
        ]
        if supporting and contradicting:
            status = "contested"
        elif supporting:
            status = "supported"
        elif contradicting:
            status = "refuted"
        else:
            status = "unresolved"
        return {
            "finding": finding,
            "supporting_evidence": supporting,
            "contradicting_evidence": contradicting,
            "supporting_count": len(supporting),
            "contradicting_count": len(contradicting),
            "independent_supporting": independent_supporting,
            "derivative_supporting": derivative_supporting,
            "contradicted": bool(contradicting),
            "status": status,
        }

    # -- H11: principal-defined ontologies and claims --------------------
    @staticmethod
    def _ontology_rid(ontology: str, version: str) -> str:
        ontology_id = check_id(ontology, "ontology id")
        version_id = check_id(version, "ontology version")
        return f"{ontology_id}.{version_id}"

    def publish_ontology(
        self,
        pid: str,
        ontology: str,
        version: str,
        *,
        concepts: list[dict[str, Any]],
        relationships: list[dict[str, Any]] | None = None,
        terminology: list[dict[str, Any]] | None = None,
        name: str | None = None,
        supersedes: str | None = None,
    ) -> dict[str, Any]:
        ontology_id = check_id(ontology, "ontology id")
        version_id = check_id(version, "ontology version")
        rid = self._ontology_rid(ontology_id, version_id)
        if not isinstance(concepts, (list, tuple)) or not concepts:
            raise ValidationError("ontology requires at least one concept")
        normalized_concepts: list[dict[str, Any]] = []
        concept_ids: set[str] = set()
        terms: set[str] = set()
        for concept in concepts:
            if not isinstance(concept, dict):
                raise ValidationError("ontology concepts must be objects")
            concept_id = check_id(concept.get("id"), "concept id")
            if concept_id in concept_ids:
                raise ValidationError(f"duplicate concept id: {concept_id!r}")
            term = _text(concept.get("term"), "concept term")
            if term in terms:
                raise ValidationError(f"duplicate concept term: {term!r}")
            definition = _text(concept.get("definition"), "concept definition")
            normalized = {"id": concept_id, "term": term, "definition": definition}
            if concept.get("scope") is not None:
                normalized["scope"] = _payload(concept["scope"], "concept scope")
            normalized_concepts.append(normalized)
            concept_ids.add(concept_id)
            terms.add(term)
        normalized_relationships: list[dict[str, Any]] = []
        for relationship in relationships or []:
            if not isinstance(relationship, dict):
                raise ValidationError("ontology relationships must be objects")
            source = check_id(relationship.get("source"), "relationship source")
            target = check_id(relationship.get("target"), "relationship target")
            if source not in concept_ids or target not in concept_ids:
                raise ValidationError("relationship references an unknown concept")
            predicate = _text(relationship.get("predicate"), "relationship predicate")
            normalized_relationships.append(
                {"source": source, "predicate": predicate, "target": target}
            )
        normalized_terminology: list[dict[str, Any]] = []
        term_set: set[str] = set()
        for entry in terminology or []:
            if not isinstance(entry, dict):
                raise ValidationError("ontology terminology entries must be objects")
            term = _text(entry.get("term"), "terminology term")
            concept = check_id(entry.get("concept"), "terminology concept")
            if concept not in concept_ids:
                raise ValidationError("terminology references an unknown concept")
            if term in term_set:
                raise ValidationError(f"duplicate terminology term: {term!r}")
            item = {"term": term, "concept": concept}
            if entry.get("definition") is not None:
                item["definition"] = _text(entry["definition"], "terminology definition")
            normalized_terminology.append(item)
            term_set.add(term)
        supersedes_rid = None
        if supersedes is not None:
            supersedes_rid = self._ontology_rid(ontology_id, supersedes)
            _ensure_record(self.store, pid, "ontologies", supersedes_rid)
        record = _base(pid, "ontologies", rid)
        record.update(
            {
                "ontology": ontology_id,
                "version": version_id,
                "name": name or ontology_id,
                "concepts": normalized_concepts,
                "relationships": normalized_relationships,
                "terminology": normalized_terminology,
                "supersedes": supersedes_rid,
            }
        )
        return self.store.put_record(pid, "ontologies", rid, record)

    def get_ontology(self, pid: str, ontology: str, version: str) -> dict[str, Any]:
        return _ensure_record(self.store, pid, "ontologies", self._ontology_rid(ontology, version))

    def ontology_versions(self, pid: str, ontology: str) -> list[dict[str, Any]]:
        ontology_id = check_id(ontology, "ontology id")
        records = [
            record
            for record in self.store.list_records(pid, "ontologies")
            if record.get("ontology") == ontology_id
        ]
        return sorted(
            records,
            key=lambda record: [
                int(part) if part.isdigit() else part
                for part in str(record.get("version", "")).split(".")
            ],
        )

    def resolve_term(self, pid: str, ontology: str, version: str, term: str) -> dict[str, Any]:
        _text(term, "term")
        record = self.get_ontology(pid, ontology, version)
        for concept in record["concepts"]:
            if concept["id"] == term or concept["term"] == term:
                return {
                    "ontology": record["ontology"],
                    "version": record["version"],
                    "concept": concept,
                }
        for entry in record.get("terminology", []):
            if entry["term"] == term:
                for concept in record["concepts"]:
                    if concept["id"] == entry["concept"]:
                        return {
                            "ontology": record["ontology"],
                            "version": record["version"],
                            "concept": concept,
                            "terminology": entry,
                        }
        raise NotFound(f"term {term!r} not found in {ontology}@{version}")

    def record_claim(
        self,
        pid: str,
        claim_id: str,
        *,
        statement: str,
        ontology: str,
        ontology_version: str,
        scope: Any,
        confidence: float,
        references: list[Any] | None = None,
        concepts: list[str] | None = None,
        subject: str | None = None,
        predicate: str | None = None,
        object: str | None = None,
        contradicts: Any = None,
        notes: str = "",
    ) -> dict[str, Any]:
        rid = check_id(claim_id, "claim id")
        ontology_record = self.get_ontology(pid, ontology, ontology_version)
        _text(statement, "claim statement")
        scope_value = _payload(scope, "claim scope")
        confidence_value = _number01(confidence, "claim confidence")
        normalized_refs = []
        for ref in references or []:
            _, _, _, record = _resolve_ref(
                self.store,
                pid,
                ref,
                kinds=("sources", "evidence", "findings", "claims", "ontologies"),
            )
            normalized_refs.append(record["id"])
        concept_ids = [check_id(item, "concept id") for item in concepts or []]
        known_concepts = {concept["id"] for concept in ontology_record["concepts"]}
        for concept_id in concept_ids:
            if concept_id not in known_concepts:
                raise ValidationError(f"claim references unknown concept {concept_id!r}")
        contradiction = None
        if contradicts is not None:
            _, _, contradiction_id, _ = _resolve_ref(
                self.store, pid, contradicts, kinds=("claims",)
            )
            if contradiction_id == rid:
                raise ValidationError("a claim cannot contradict itself")
            contradiction = contradiction_id
        record = _base(pid, "claims", rid)
        record.update(
            {
                "statement": statement,
                "ontology": ontology_record["ontology"],
                "ontology_version": ontology_record["version"],
                "scope": scope_value,
                "confidence": confidence_value,
                "references": normalized_refs,
                "concepts": concept_ids,
                "subject": subject,
                "predicate": predicate,
                "object": object,
                "contradicts": contradiction,
                "notes": notes,
            }
        )
        return self.store.put_record(pid, "claims", rid, record)

    def interpret_claim(self, pid: str, claim_id: str) -> dict[str, Any]:
        claim = _ensure_record(self.store, pid, "claims", claim_id)
        ontology_record = self.get_ontology(pid, claim["ontology"], claim["ontology_version"])
        concepts = {concept["id"]: concept for concept in ontology_record["concepts"]}
        concept_ids = claim.get("concepts") or list(concepts)
        return {
            "claim": claim,
            "ontology": ontology_record,
            "concepts": [concepts[item] for item in concept_ids if item in concepts],
        }

    def contradictions(self, pid: str) -> list[dict[str, str]]:
        pairs = []
        for claim in self.store.list_records(pid, "claims"):
            other = claim.get("contradicts")
            if other:
                pairs.append({"claim": claim["id"], "contradicts": other})
        return sorted(pairs, key=lambda item: (item["claim"], item["contradicts"]))

    # -- H12: findings, corrections and withdrawal impact ----------------
    def _validate_finding_record(self, pid: str, payload: dict[str, Any]) -> dict[str, Any]:
        _text(payload.get("statement"), "finding statement")
        if payload.get("outcome") not in FINDING_OUTCOMES:
            raise ValidationError(f"unsupported finding outcome: {payload.get('outcome')!r}")
        _text_list(payload.get("limits"), "finding limits")
        _payload(payload.get("uncertainty"), "finding uncertainty")
        _text_list(payload.get("populations"), "finding populations")
        origins = payload.get("origin_hypotheses")
        if not isinstance(origins, (list, tuple)) or not origins:
            raise ValidationError("finding requires originating hypotheses")
        study_id = None
        if payload.get("study") is not None:
            _, _, study_id, _ = _resolve_ref(self.store, pid, payload["study"], kinds=("studies",))
        for ref in origins:
            _, _, _, hypothesis = _resolve_ref(self.store, pid, ref, kinds=("hypotheses",))
            if study_id is not None and hypothesis.get("study") != study_id:
                raise ValidationError("originating hypothesis does not belong to the finding study")
        supporting = payload.get("supporting_evidence", [])
        contradicting = payload.get("contradicting_evidence", [])
        if not isinstance(supporting, (list, tuple)) or not isinstance(
            contradicting, (list, tuple)
        ):
            raise ValidationError("finding evidence references must be lists")
        for ref in list(supporting) + list(contradicting):
            _resolve_ref(self.store, pid, ref, kinds=("evidence",))
        if not supporting and not contradicting:
            raise ValidationError("finding requires supporting or contradicting evidence")
        links = payload.get("decision_links", {})
        if not isinstance(links, dict):
            raise ValidationError("finding decision_links must be an object")
        for category, refs in links.items():
            if category not in FINDING_LINK_CATEGORIES:
                raise ValidationError(f"unsupported decision link category: {category!r}")
            if not isinstance(refs, (list, tuple)):
                raise ValidationError("decision link references must be lists")
            for ref in refs:
                _, _, _, decision = _resolve_ref(self.store, pid, ref, kinds=("decisions",))
                if decision.get("decision_type") != category:
                    raise ValidationError(
                        f"decision {decision.get('id')!r} is not a {category} decision"
                    )
        if payload.get("method") is not None and payload["method"] not in METHODS:
            raise ValidationError(f"unsupported research method: {payload['method']!r}")
        if payload.get("supersedes") is not None:
            _resolve_ref(self.store, pid, payload["supersedes"], kinds=("findings",))
        return payload

    def record_finding(
        self,
        pid: str,
        finding_id: str,
        *,
        statement: str,
        outcome: str,
        limits: list[str],
        uncertainty: Any,
        populations: list[str],
        origin_hypotheses: list[Any],
        supporting_evidence: list[Any] | None = None,
        contradicting_evidence: list[Any] | None = None,
        decision_links: dict[str, list[Any]] | None = None,
        study: str | None = None,
        method: str | None = None,
        conclusion: str | None = None,
        supersedes: Any = None,
        notes: str = "",
    ) -> dict[str, Any]:
        rid = check_id(finding_id, "finding id")
        record = _base(pid, "findings", rid)
        record.update(
            {
                "statement": statement,
                "outcome": outcome,
                "limits": list(limits) if isinstance(limits, (list, tuple)) else limits,
                "uncertainty": uncertainty,
                "populations": (
                    list(populations) if isinstance(populations, (list, tuple)) else populations
                ),
                "origin_hypotheses": list(origin_hypotheses)
                if isinstance(origin_hypotheses, (list, tuple))
                else origin_hypotheses,
                "supporting_evidence": list(supporting_evidence or []),
                "contradicting_evidence": list(contradicting_evidence or []),
                "decision_links": (
                    {
                        key: list(value) if isinstance(value, (list, tuple)) else value
                        for key, value in decision_links.items()
                    }
                    if isinstance(decision_links, dict)
                    else (decision_links if decision_links is not None else {})
                ),
                "study": study,
                "method": method,
                "conclusion": conclusion,
                "supersedes": supersedes,
                "notes": notes,
            }
        )
        if conclusion is not None:
            _text(conclusion, "finding conclusion")
        if notes:
            _text(notes, "finding notes")
        self._validate_finding_record(pid, record)
        return self.store.put_record(pid, "findings", rid, record)

    def correct_finding(
        self,
        pid: str,
        finding_id: str,
        new_id: str,
        *,
        changes: dict[str, Any],
        reason: str,
        actor: str | None = None,
    ) -> dict[str, Any]:
        return self._revise_finding(
            pid,
            finding_id,
            new_id,
            changes=changes,
            reason=reason,
            actor=actor,
            relation="correction",
        )

    def supersede_finding(
        self,
        pid: str,
        finding_id: str,
        new_id: str,
        *,
        changes: dict[str, Any],
        reason: str,
        actor: str | None = None,
    ) -> dict[str, Any]:
        return self._revise_finding(
            pid,
            finding_id,
            new_id,
            changes=changes,
            reason=reason,
            actor=actor,
            relation="supersession",
        )

    def _revise_finding(
        self,
        pid: str,
        finding_id: str,
        new_id: str,
        *,
        changes: dict[str, Any],
        reason: str,
        actor: str | None,
        relation: str,
    ) -> dict[str, Any]:
        old_id = check_id(finding_id, "finding id")
        new_rid = check_id(new_id, "finding id")
        if old_id == new_rid:
            raise ValidationError("a revised finding requires a new identifier")
        old = _ensure_record(self.store, pid, "findings", old_id)
        if not isinstance(changes, dict) or not changes:
            raise ValidationError("finding revision requires a non-empty changes object")
        forbidden = {
            "id",
            "kind",
            "principal",
            "schema_version",
            "correction_of",
            "correction_reason",
            "supersession_reason",
        }
        if set(changes) & forbidden:
            raise ValidationError("finding revision cannot change record identity fields")
        _text(reason, "finding revision reason")
        actor_name = _text(actor or pid, "revision actor")
        merged = dict(old)
        merged.update(changes)
        for key in ("correction_of", "correction_reason", "supersession_reason"):
            merged.pop(key, None)
        merged["schema_version"] = 1
        merged["kind"] = "findings"
        merged["id"] = new_rid
        merged["principal"] = pid
        merged["supersedes"] = old_id
        if relation == "correction":
            merged["correction_of"] = old_id
            merged["correction_reason"] = reason
        else:
            merged["supersession_reason"] = reason
        self._validate_finding_record(pid, merged)
        self.store.put_record(pid, "findings", new_rid, merged)
        self.store.append_event(
            pid,
            f"finding.{relation}",
            {
                "kind": "findings",
                "id": old_id,
                "new": new_rid,
                "reason": reason,
                "relation": relation,
                "actor": actor_name,
            },
            actor=actor_name,
        )
        return merged

    def is_withdrawn(self, pid: str, kind: str, rid: str) -> bool:
        check_id(kind, "record kind")
        check_id(rid, "record id")
        for withdrawal in self.store.list_records(pid, "withdrawals"):
            target = withdrawal.get("target", {})
            if (
                isinstance(target, dict)
                and target.get("principal") == pid
                and target.get("kind") == kind
                and target.get("id") == rid
            ):
                return True
        return False

    def withdraw_source(
        self,
        pid: str,
        source_id: str,
        *,
        reason: str,
        actor: str | None = None,
        withdrawal_id: str | None = None,
    ) -> dict[str, Any]:
        return self._withdraw(
            pid,
            "sources",
            source_id,
            reason=reason,
            actor=actor,
            withdrawal_id=withdrawal_id,
        )

    def withdraw_finding(
        self,
        pid: str,
        finding_id: str,
        *,
        reason: str,
        actor: str | None = None,
        withdrawal_id: str | None = None,
    ) -> dict[str, Any]:
        return self._withdraw(
            pid,
            "findings",
            finding_id,
            reason=reason,
            actor=actor,
            withdrawal_id=withdrawal_id,
        )

    def _withdraw(
        self,
        pid: str,
        kind: str,
        rid: str,
        *,
        reason: str,
        actor: str | None,
        withdrawal_id: str | None,
    ) -> dict[str, Any]:
        record_id = check_id(rid, "record id")
        check_id(kind, "record kind")
        _ensure_record(self.store, pid, kind, record_id)
        _text(reason, "withdrawal reason")
        actor_name = _text(actor or pid, "withdrawal actor")
        if self.is_withdrawn(pid, kind, record_id):
            raise Conflict(f"record {kind}/{record_id} is already withdrawn")
        wid = (
            check_id(withdrawal_id, "withdrawal id")
            if withdrawal_id is not None
            else _composite_id("withdraw", f"{kind}-{record_id}")
        )
        impact = self.assess_impact(record_id, kind=kind, principal=pid)
        record = _base(pid, "withdrawals", wid)
        record.update(
            {
                "target": _target_key(pid, kind, record_id),
                "reason": reason,
                "actor": actor_name,
                "status": "withdrawn",
                "impact": impact,
            }
        )
        self.store.put_record(pid, "withdrawals", wid, record)
        singular = kind.removesuffix("s")
        self.store.append_event(
            pid,
            f"{singular}.withdrawn",
            {
                "kind": kind,
                "id": record_id,
                "reason": reason,
                "withdrawal": wid,
                "actor": actor_name,
            },
            actor=actor_name,
        )
        return record

    def assess_impact(
        self,
        target_id: str,
        *,
        kind: str = "sources",
        principal: str | None = None,
    ) -> dict[str, Any]:
        rid = check_id(target_id, "record id")
        check_id(kind, "record kind")
        if principal is None:
            matches = [
                pid for pid in self.store.principal_ids() if self.store.has_record(pid, kind, rid)
            ]
            if not matches:
                raise NotFound(f"record {kind}/{rid} not found")
            if len(matches) > 1:
                raise ValidationError(
                    f"target {kind}/{rid} exists for multiple principals; specify principal"
                )
            principal = matches[0]
        else:
            principal = check_id(principal, "principal id")
            _ensure_record(self.store, principal, kind, rid)
        nodes = self._all_nodes()
        target = _target_key(principal, kind, rid)
        seen = {(principal, kind, rid)}
        frontier: list[dict[str, Any]] = [
            {"principal": principal, "kind": kind, "id": rid, "depth": 0}
        ]
        dependents: list[dict[str, Any]] = []
        while frontier:
            next_level: list[dict[str, Any]] = []
            for node in nodes:
                node_key = (node["principal"], node["kind"], node["id"])
                if node_key in seen:
                    continue
                matched = None
                for item in frontier:
                    if _record_references(
                        node["data"], item["principal"], item["kind"], item["id"]
                    ):
                        matched = item
                        break
                if matched is None:
                    continue
                seen.add(node_key)
                dependent = {
                    "principal": node["principal"],
                    "kind": node["kind"],
                    "id": node["id"],
                    "depth": matched["depth"] + 1,
                    "via": {
                        "principal": matched["principal"],
                        "kind": matched["kind"],
                        "id": matched["id"],
                    },
                }
                dependents.append(dependent)
                next_level.append(dependent)
            frontier = next_level
        dependents.sort(
            key=lambda item: (
                item["depth"],
                item["principal"] or "",
                item["kind"],
                item["id"],
            )
        )
        counts: dict[str, int] = {}
        for item in dependents:
            counts[item["kind"]] = counts.get(item["kind"], 0) + 1
        return {
            "target": target,
            "dependents": dependents,
            "affected_kinds": sorted(counts),
            "counts_by_kind": dict(sorted(counts.items())),
            "total": len(dependents),
        }

    def _all_nodes(self) -> list[dict[str, Any]]:
        nodes: list[dict[str, Any]] = []
        for pid in self.store.principal_ids():
            root = self.store.principal_dir(pid) / "records"
            if not root.exists():
                continue
            for kind_dir in sorted(root.iterdir()):
                if not kind_dir.is_dir():
                    continue
                kind = kind_dir.name
                for path in sorted(kind_dir.glob("*.json")):
                    record_id = path.stem
                    nodes.append(
                        {
                            "scope": "principal",
                            "principal": pid,
                            "kind": kind,
                            "id": record_id,
                            "data": self.store.get_record(pid, kind, record_id),
                        }
                    )
        shared = self.store.root / "shared"
        if shared.exists():
            for kind_dir in sorted(shared.iterdir()):
                if not kind_dir.is_dir():
                    continue
                kind = kind_dir.name
                for path in sorted(kind_dir.glob("*.json")):
                    record_id = path.stem
                    nodes.append(
                        {
                            "scope": "shared",
                            "principal": None,
                            "kind": kind,
                            "id": record_id,
                            "data": self.store.get_shared_record(kind, record_id),
                        }
                    )
        return nodes

    def audit_history(self, pid: str, kind: str, rid: str) -> dict[str, Any]:
        record_id = check_id(rid, "record id")
        check_id(kind, "record kind")
        record = _ensure_record(self.store, pid, kind, record_id)
        events = []
        for event in self.store.read_events(pid):
            data = event.get("data", {})
            if not isinstance(data, dict):
                continue
            if data.get("kind") == kind and (
                data.get("id") == record_id
                or data.get("new") == record_id
                or data.get("old") == record_id
            ):
                events.append(event)
            elif isinstance(data.get("target"), dict):
                target = data["target"]
                if (
                    target.get("principal") == pid
                    and target.get("kind") == kind
                    and target.get("id") == record_id
                ):
                    events.append(event)
        revisions = [
            item
            for item in self.store.list_records(pid, kind)
            if item.get("supersedes") == record_id or item.get("correction_of") == record_id
        ]
        withdrawals = [
            item
            for item in self.store.list_records(pid, "withdrawals")
            if item.get("target", {}).get("principal") == pid
            and item.get("target", {}).get("kind") == kind
            and item.get("target", {}).get("id") == record_id
        ]
        return {
            "target": _target_key(pid, kind, record_id),
            "record": record,
            "events": events,
            "revisions": revisions,
            "withdrawals": withdrawals,
        }

    # -- H30: controlled cross-principal learning -------------------------
    def register_discovery(
        self,
        pid: str,
        discovery_id: str,
        *,
        title: str,
        summary: str,
        classification: str,
        provenance: Any,
        protected: Any = None,
    ) -> dict[str, Any]:
        rid = check_id(discovery_id, "discovery id")
        if classification not in DISCOVERY_CLASSES:
            raise ValidationError(f"unsupported discovery classification: {classification!r}")
        record = _base(pid, "discoveries", rid)
        record.update(
            {
                "title": _text(title, "discovery title"),
                "summary": _text(summary, "discovery summary"),
                "classification": classification,
                "provenance": _payload(provenance, "discovery provenance"),
                "protected": protected,
            }
        )
        return self.store.put_record(pid, "discoveries", rid, record)

    def publish_improvement(
        self,
        pid: str,
        publication_id: str,
        *,
        discovery: str,
        title: str,
        summary: str,
        classification: str,
        transferable_object: Any,
        scope: Any,
        permissions: list[str],
        review: dict[str, Any],
        provenance: Any = None,
    ) -> dict[str, Any]:
        pub_id = check_id(publication_id, "publication id")
        discovery_id = check_id(discovery, "discovery id")
        discovery_record = _ensure_record(self.store, pid, "discoveries", discovery_id)
        if classification not in DISCOVERY_CLASSES:
            raise ValidationError(f"unsupported discovery classification: {classification!r}")
        if discovery_record["classification"] != classification:
            raise ValidationError("publication classification must match discovery classification")
        _text(title, "publication title")
        _text(summary, "publication summary")
        transfer = _payload(transferable_object, "transferable_object")
        _ensure_no_protected(transfer)
        scope_value = _payload(scope, "publication scope")
        permission_list = _text_list(permissions, "publication permissions")
        for permission in permission_list:
            if permission not in PURPOSES:
                raise ValidationError(f"unsupported publication permission: {permission!r}")
        if "publication" not in permission_list:
            raise ValidationError("publication permissions must include 'publication'")
        if not isinstance(review, dict):
            raise ValidationError("publication review must be an object")
        reviewer = _text(review.get("reviewer"), "review reviewer")
        verdict = review.get("verdict")
        if verdict != "approved":
            raise ValidationError("shared publication requires an approved review")
        notes = _text(review.get("notes"), "review notes")
        provenance_value = _payload(
            provenance if provenance is not None else discovery_record["provenance"],
            "publication provenance",
        )
        record = {
            "schema_version": 1,
            "kind": "publications",
            "id": pub_id,
            "origin_principal": pid,
            "origin_identity": pid,
            "discovery": discovery_id,
            "title": title,
            "summary": summary,
            "classification": classification,
            "transferable_object": transfer,
            "scope": scope_value,
            "permissions": permission_list,
            "provenance": provenance_value,
            "review": {"reviewer": reviewer, "verdict": verdict, "notes": notes},
        }
        _ensure_no_protected(record.get("transferable_object"))
        return self.store.put_shared_record("publications", pub_id, record)

    def record_independent_validation(
        self,
        pid: str,
        validation_id: str,
        *,
        publication: str,
        outcome: str,
        baseline: Any,
        result: Any,
        metrics: Any,
        safeguards: Any,
        isolation_evidence: Any,
        rollback: Any,
        regression_coverage: list[str] | None = None,
        populations: list[str] | None = None,
        conditions: Any = None,
        validator_identity: str | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        vid = check_id(validation_id, "validation id")
        pid_value = check_id(pid, "principal id")
        pub_id = check_id(publication, "publication id")
        publication_record = self.store.get_shared_record("publications", pub_id)
        origin = publication_record["origin_principal"]
        if pid_value == origin:
            raise ValidationError("independent validation must come from another principal")
        identity = _text(
            validator_identity if validator_identity is not None else pid_value,
            "validator identity",
        )
        if identity == publication_record.get("origin_identity", origin):
            raise ValidationError("renamed principal cannot provide independent validation")
        if outcome not in {"improved", "no_effect", "regressed", "inconclusive"}:
            raise ValidationError(f"unsupported validation outcome: {outcome!r}")
        baseline_value = _payload(baseline, "validation baseline")
        result_value = _payload(result, "validation result")
        metrics_value = _payload(metrics, "validation metrics")
        safeguards_value = _payload(safeguards, "validation safeguards")
        isolation_value = _payload(isolation_evidence, "validation isolation evidence")
        rollback_value = _payload(rollback, "validation rollback")
        coverage = _text_list(
            regression_coverage or [], "validation regression coverage", nonempty=False
        )
        if outcome == "improved" and not coverage:
            raise ValidationError("accepted improvement requires regression coverage")
        record = {
            "schema_version": 1,
            "kind": "validations",
            "id": vid,
            "principal": pid_value,
            "identity": identity,
            "publication": pub_id,
            "origin_principal": origin,
            "outcome": outcome,
            "baseline": baseline_value,
            "result": result_value,
            "metrics": metrics_value,
            "populations": _text_list(populations or [], "validation populations", nonempty=False),
            "conditions": conditions,
            "safeguards": safeguards_value,
            "isolation_evidence": isolation_value,
            "rollback": rollback_value,
            "regression_coverage": coverage,
            "notes": notes,
        }
        if notes:
            _text(notes, "validation notes")
        self.store.put_shared_record("validations", vid, record)
        self.store.append_event(
            pid_value,
            "validation.recorded",
            {"kind": "validations", "id": vid, "publication": pub_id, "outcome": outcome},
            actor=pid_value,
        )
        return record

    def generalise_improvement(
        self,
        pid: str,
        publication_id: str,
        *,
        generalization_id: str | None = None,
    ) -> dict[str, Any]:
        pub_id = check_id(publication_id, "publication id")
        pid_value = check_id(pid, "principal id")
        publication_record = self.store.get_shared_record("publications", pub_id)
        origin = publication_record["origin_principal"]
        validations = [
            item
            for item in self.store.list_shared_records("validations")
            if item.get("publication") == pub_id
            and item.get("principal") != origin
            and item.get("identity") != publication_record.get("origin_identity", origin)
        ]
        if any(item.get("outcome") == "regressed" for item in validations):
            raise ValidationError("contradictory validation outcome blocks generalisation")
        improved = [
            item
            for item in validations
            if item.get("outcome") == "improved" and item.get("regression_coverage")
        ]
        if not improved:
            raise ValidationError(
                "independent validation with positive outcome and regression coverage is required"
            )
        gid = (
            check_id(generalization_id, "generalization id")
            if generalization_id is not None
            else _composite_id("generalise", pub_id)
        )
        coverage = sorted(
            {test for item in improved for test in item.get("regression_coverage", [])}
        )
        record = {
            "schema_version": 1,
            "kind": "generalizations",
            "id": gid,
            "publication": pub_id,
            "origin_principal": origin,
            "generalised_by": pid_value,
            "classification": publication_record["classification"],
            "scope": publication_record["scope"],
            "permissions": publication_record["permissions"],
            "validations": sorted(item["id"] for item in improved),
            "beneficiaries": sorted({item["principal"] for item in improved}),
            "regression_coverage": coverage,
        }
        return self.store.put_shared_record("generalizations", gid, record)

    def adopt_improvement(
        self,
        pid: str,
        adoption_id: str,
        *,
        publication: str,
        baseline: Any,
        local_result: Any,
        metrics: Any = None,
        regression_coverage: list[str] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        aid = check_id(adoption_id, "adoption id")
        pid_value = check_id(pid, "principal id")
        pub_id = check_id(publication, "publication id")
        publication_record = self.store.get_shared_record("publications", pub_id)
        if pid_value == publication_record["origin_principal"]:
            raise ValidationError("adoption must be target-local for another principal")
        baseline_value = _payload(baseline, "adoption baseline")
        result_value = _payload(local_result, "adoption local result")
        coverage = _text_list(
            regression_coverage or [], "adoption regression coverage", nonempty=False
        )
        record = _base(pid_value, "adoptions", aid)
        record.update(
            {
                "publication": pub_id,
                "origin_principal": publication_record["origin_principal"],
                "baseline": baseline_value,
                "local_result": result_value,
                "metrics": metrics,
                "regression_coverage": coverage,
                "notes": notes,
            }
        )
        self.store.put_record(pid_value, "adoptions", aid, record)
        self.store.append_event(
            pid_value,
            "improvement.adopted",
            {"kind": "adoptions", "id": aid, "publication": pub_id},
            actor=pid_value,
        )
        return record

    # -- H34: attributable research decision ledger ----------------------
    def _validate_decision_record(self, pid: str, payload: dict[str, Any]) -> None:
        _text(payload.get("question"), "decision question")
        if payload.get("decision_type") not in DECISION_TYPES:
            raise ValidationError(f"unsupported decision type: {payload.get('decision_type')!r}")
        _payload(payload.get("chosen"), "decision chosen option")
        alternatives = payload.get("alternatives")
        if not isinstance(alternatives, (list, tuple)) or not alternatives:
            raise ValidationError("decision requires alternatives with rejection reasons")
        for alternative in alternatives:
            if not isinstance(alternative, dict):
                raise ValidationError("decision alternatives must be objects")
            _text(alternative.get("option"), "alternative option")
            _text(alternative.get("reason_rejected"), "alternative rejection reason")
        supporting = payload.get("supporting_evidence")
        contradicting = payload.get("contradicting_evidence")
        if not isinstance(supporting, (list, tuple)) or not supporting:
            raise ValidationError("decision requires supporting evidence")
        if not isinstance(contradicting, (list, tuple)):
            raise ValidationError("decision contradicting_evidence must be a list")
        for ref in list(supporting) + list(contradicting):
            _resolve_ref(
                self.store,
                pid,
                ref,
                kinds=("evidence", "findings", "sources", "claims"),
            )
        _number01(payload.get("confidence"), "decision confidence")
        _text_list(payload.get("assumptions"), "decision assumptions")
        _payload(payload.get("scope"), "decision scope")
        _text_list(
            payload.get("reconsideration_conditions"),
            "decision reconsideration conditions",
        )
        _text(payload.get("decided_by"), "decision attribution")

    def record_decision(
        self,
        pid: str,
        decision_id: str,
        *,
        decision_type: str,
        question: str,
        chosen: Any,
        alternatives: list[dict[str, Any]],
        supporting_evidence: list[Any],
        contradicting_evidence: list[Any],
        confidence: float,
        assumptions: list[str],
        scope: Any,
        reconsideration_conditions: list[str],
        decided_by: str,
        notes: str = "",
    ) -> dict[str, Any]:
        rid = check_id(decision_id, "decision id")
        record = _base(pid, "decisions", rid)
        record.update(
            {
                "decision_type": decision_type,
                "question": question,
                "chosen": chosen,
                "alternatives": list(alternatives)
                if isinstance(alternatives, (list, tuple))
                else alternatives,
                "supporting_evidence": list(supporting_evidence)
                if isinstance(supporting_evidence, (list, tuple))
                else supporting_evidence,
                "contradicting_evidence": list(contradicting_evidence)
                if isinstance(contradicting_evidence, (list, tuple))
                else contradicting_evidence,
                "confidence": confidence,
                "assumptions": list(assumptions)
                if isinstance(assumptions, (list, tuple))
                else assumptions,
                "scope": scope,
                "reconsideration_conditions": list(reconsideration_conditions)
                if isinstance(reconsideration_conditions, (list, tuple))
                else reconsideration_conditions,
                "decided_by": decided_by,
                "notes": notes,
            }
        )
        if notes:
            _text(notes, "decision notes")
        self._validate_decision_record(pid, record)
        return self.store.put_record(pid, "decisions", rid, record)

    def supersede_decision(
        self,
        pid: str,
        decision_id: str,
        new_id: str,
        *,
        changes: dict[str, Any],
        reason: str,
        actor: str | None = None,
    ) -> dict[str, Any]:
        old_id = check_id(decision_id, "decision id")
        new_rid = check_id(new_id, "decision id")
        if old_id == new_rid:
            raise ValidationError("superseding decision requires a new identifier")
        old = _ensure_record(self.store, pid, "decisions", old_id)
        if not isinstance(changes, dict) or not changes:
            raise ValidationError("decision supersession requires a non-empty changes object")
        forbidden = {
            "id",
            "kind",
            "principal",
            "schema_version",
            "supersedes",
            "supersession_reason",
        }
        if set(changes) & forbidden:
            raise ValidationError("decision supersession cannot change record identity fields")
        _text(reason, "decision supersession reason")
        actor_name = _text(actor or pid, "decision actor")
        merged = dict(old)
        merged.update(changes)
        merged["schema_version"] = 1
        merged["kind"] = "decisions"
        merged["id"] = new_rid
        merged["principal"] = pid
        merged["supersedes"] = old_id
        merged["supersession_reason"] = reason
        self._validate_decision_record(pid, merged)
        self.store.put_record(pid, "decisions", new_rid, merged)
        self.store.append_event(
            pid,
            "decision.superseded",
            {
                "kind": "decisions",
                "id": old_id,
                "new": new_rid,
                "reason": reason,
                "actor": actor_name,
            },
            actor=actor_name,
        )
        return merged

    def _decision_chain(self, pid: str, decision_id: str) -> list[dict[str, Any]]:
        records = self.store.list_records(pid, "decisions")
        by_id = {record["id"]: record for record in records}
        if decision_id not in by_id:
            raise NotFound(f"decision {decision_id!r} not found")
        chain = [by_id[decision_id]]
        seen = {decision_id}
        current = chain[0]
        while current.get("supersedes"):
            previous_id = current["supersedes"]
            if previous_id in seen:
                raise ValidationError("decision supersession cycle")
            if previous_id not in by_id:
                raise ValidationError("decision supersession history is incomplete")
            current = by_id[previous_id]
            chain.append(current)
            seen.add(previous_id)
        chain.reverse()
        while True:
            latest = chain[-1]
            children = sorted(
                (
                    record
                    for record in records
                    if record.get("supersedes") == latest["id"] and record["id"] not in seen
                ),
                key=lambda record: record["id"],
            )
            if not children:
                break
            if len(children) > 1:
                raise ValidationError("decision supersession history branches")
            chain.append(children[0])
            seen.add(children[0]["id"])
        return chain

    def reconstruct_decision(self, pid: str, decision_id: str) -> dict[str, Any]:
        requested_id = check_id(decision_id, "decision id")
        chain = self._decision_chain(pid, requested_id)
        current = chain[-1]
        supporting = [
            _resolve_ref(
                self.store,
                pid,
                ref,
                kinds=("evidence", "findings", "sources", "claims"),
            )[3]
            for ref in current.get("supporting_evidence", [])
        ]
        contradicting = [
            _resolve_ref(
                self.store,
                pid,
                ref,
                kinds=("evidence", "findings", "sources", "claims"),
            )[3]
            for ref in current.get("contradicting_evidence", [])
        ]
        return {
            "requested_id": requested_id,
            "current_id": current["id"],
            "status": "active" if current["id"] == requested_id else "superseded",
            "decision": current,
            "chain": chain,
            "attribution": current["decided_by"],
            "chosen": current["chosen"],
            "alternatives": current["alternatives"],
            "supporting_evidence": supporting,
            "contradicting_evidence": contradicting,
            "confidence": current["confidence"],
            "assumptions": current["assumptions"],
            "scope": current["scope"],
            "reconsideration_conditions": current["reconsideration_conditions"],
        }

    # -- H43: replication, maturity levels and shared defaults -----------
    def define_replication_requirement(
        self,
        pid: str,
        requirement_id: str,
        *,
        target: Any,
        populations: list[str],
        conditions: Any,
        criteria: list[str],
        origin_sources: list[str] | None = None,
        origin_run_ids: list[str] | None = None,
        origin_identity: str | None = None,
        required_level: str = "E3",
    ) -> dict[str, Any]:
        rid = check_id(requirement_id, "requirement id")
        tgt_pid, tgt_kind, tgt_id, _ = _resolve_target(
            self.store, pid, target, kinds=("hypotheses", "findings", "claims")
        )
        if tgt_pid != pid:
            raise ValidationError("replication requirements are owned by the target principal")
        if required_level not in E_LEVELS:
            raise ValidationError(f"unsupported required maturity level: {required_level!r}")
        record = _base(pid, "replication_requirements", rid)
        record.update(
            {
                "target": _target_key(tgt_pid, tgt_kind, tgt_id),
                "populations": _text_list(populations, "replication populations"),
                "conditions": _payload(conditions, "replication conditions"),
                "criteria": _text_list(criteria, "replication criteria"),
                "origin_sources": _text_list(
                    origin_sources or [], "origin sources", nonempty=False
                ),
                "origin_run_ids": _text_list(
                    origin_run_ids or [], "origin run ids", nonempty=False
                ),
                "origin_identity": _text(
                    origin_identity if origin_identity is not None else pid,
                    "origin identity",
                ),
                "required_level": required_level,
            }
        )
        return self.store.put_record(pid, "replication_requirements", rid, record)

    def record_replication(
        self,
        pid: str,
        replication_id: str,
        *,
        target: Any,
        requirement: Any,
        outcome: str,
        populations: list[str],
        conditions: Any,
        sources: list[str],
        run_id: str,
        scope: str = "original",
        identity: str | None = None,
        evidence_refs: list[Any] | None = None,
        supersedes: Any = None,
        notes: str = "",
    ) -> dict[str, Any]:
        rid = check_id(replication_id, "replication id")
        pid_value = check_id(pid, "principal id")
        tgt_pid, tgt_kind, tgt_id, _ = _resolve_target(
            self.store, pid_value, target, kinds=("hypotheses", "findings", "claims")
        )
        target_key = _target_key(tgt_pid, tgt_kind, tgt_id)
        _, _, req_id, req_record = _resolve_ref(
            self.store, tgt_pid, requirement, kinds=("replication_requirements",)
        )
        if req_record.get("target") != target_key:
            raise ValidationError("replication requirement does not target this claim or finding")
        if outcome not in REPLICATION_OUTCOMES:
            raise ValidationError(f"unsupported replication outcome: {outcome!r}")
        if scope not in {"original", "extended"}:
            raise ValidationError(f"unsupported replication scope: {scope!r}")
        pop_list = _text_list(populations, "replication populations")
        cond_value = _payload(conditions, "replication conditions")
        source_list = _text_list(sources, "replication sources")
        run_value = _text(run_id, "replication run id")
        if scope == "original":
            if pop_list != req_record["populations"] or cond_value != req_record["conditions"]:
                raise ValidationError(
                    "original-scope replication must match required populations and conditions"
                )
        elif pop_list == req_record["populations"] and cond_value == req_record["conditions"]:
            raise ValidationError(
                "extended replication must declare target-local populations or conditions"
            )
        normalized_evidence = list(evidence_refs or [])
        for ref in normalized_evidence:
            _resolve_ref(
                self.store,
                pid_value,
                ref,
                kinds=("evidence", "findings", "sources", "claims"),
            )
        supersedes_ref = None
        if supersedes is not None:
            sup_pid, sup_kind, sup_id, _ = _resolve_ref(
                self.store, pid_value, supersedes, kinds=("replications",)
            )
            if sup_pid != pid_value:
                raise ValidationError("a replication can only supersede a local replication")
            if sup_id == rid:
                raise ValidationError("a replication cannot supersede itself")
            supersedes_ref = _target_key(sup_pid, sup_kind, sup_id)
        record = _base(pid_value, "replications", rid)
        record.update(
            {
                "target": target_key,
                "requirement": _target_key(tgt_pid, "replication_requirements", req_id),
                "outcome": outcome,
                "populations": pop_list,
                "conditions": cond_value,
                "scope": scope,
                "sources": source_list,
                "run_id": run_value,
                "identity": _text(
                    identity if identity is not None else pid_value,
                    "replication identity",
                ),
                "evidence_refs": normalized_evidence,
                "supersedes": supersedes_ref,
                "notes": notes,
            }
        )
        if notes:
            _text(notes, "replication notes")
        self.store.put_record(pid_value, "replications", rid, record)
        self.store.append_event(
            pid_value,
            "replication.recorded",
            {
                "kind": "replications",
                "id": rid,
                "target": target_key,
                "outcome": outcome,
                "scope": scope,
            },
            actor=pid_value,
        )
        return record

    def _requirement_for(
        self, target_key: dict[str, str]
    ) -> tuple[str | None, str | None, dict[str, Any] | None]:
        matches: list[tuple[str, str, dict[str, Any]]] = []
        for pid in self.store.principal_ids():
            for record in self.store.list_records(pid, "replication_requirements"):
                if record.get("target") == target_key:
                    matches.append((pid, record["id"], record))
        if not matches:
            return None, None, None
        if len(matches) > 1:
            raise ValidationError("multiple replication requirements target the same record")
        pid, rid, record = matches[0]
        return pid, rid, record

    def _replications_for(self, target_key: dict[str, str]) -> list[dict[str, Any]]:
        entries = []
        for pid in self.store.principal_ids():
            for record in self.store.list_records(pid, "replications"):
                if record.get("target") == target_key:
                    entries.append({"principal": pid, "record": record})
        return entries

    @staticmethod
    def _replication_independence(
        entry: dict[str, Any],
        requirement: dict[str, Any],
        entries: list[dict[str, Any]],
    ) -> tuple[bool, str | None]:
        principal = entry["principal"]
        record = entry["record"]
        target = requirement["target"]
        if principal == target["principal"]:
            return False, "same_principal"
        origin_identity = requirement.get("origin_identity", target["principal"])
        identity = record.get("identity", principal)
        if identity in {origin_identity, target["principal"]}:
            return False, "renamed_principal"
        if set(record.get("sources", [])) & set(requirement.get("origin_sources", [])):
            return False, "duplicated_source"
        if record.get("run_id") in set(requirement.get("origin_run_ids", [])):
            return False, "repeated_run"
        for other in entries:
            if other is entry:
                continue
            if other["principal"] != principal and other["record"].get("run_id") == record.get(
                "run_id"
            ):
                return False, "repeated_run"
        return True, None

    def replication_report(self, target: Any, *, principal: str | None = None) -> dict[str, Any]:
        tgt_pid, tgt_kind, tgt_id, tgt_record = _resolve_target(
            self.store, principal, target, kinds=("hypotheses", "findings", "claims")
        )
        target_key = _target_key(tgt_pid, tgt_kind, tgt_id)
        base_level = "E1" if tgt_kind in {"findings", "claims"} else "E0"
        blockers: list[str] = []
        if tgt_kind == "hypotheses":
            observations = [
                finding
                for finding in self.store.list_records(tgt_pid, "findings")
                if tgt_id in {_ref_id(ref) for ref in finding.get("origin_hypotheses", [])}
            ]
            if observations:
                base_level = "E1"
            else:
                blockers.append("no_observation")
        _, _, requirement = self._requirement_for(target_key)
        if requirement is None:
            blockers.append("missing_replication_requirement")
        entries = self._replications_for(target_key)
        superseded_keys: set[tuple[str | None, str | None]] = set()
        for entry in entries:
            supersedes = entry["record"].get("supersedes")
            if isinstance(supersedes, dict):
                superseded_keys.add((supersedes.get("principal"), supersedes.get("id")))
        outcomes = []
        contradictory: list[str] = []
        independent_principals: set[str] = set()
        same_principal_original_positive = False
        independent_original_positive = False
        independent_extended_positive = False
        for entry in entries:
            record = entry["record"]
            key = (entry["principal"], record["id"])
            is_superseded = key in superseded_keys
            independent = None
            reason = None
            if requirement is not None:
                independent, reason = self._replication_independence(entry, requirement, entries)
            outcomes.append(
                {
                    "principal": entry["principal"],
                    "id": record["id"],
                    "outcome": record.get("outcome"),
                    "scope": record.get("scope"),
                    "sources": record.get("sources", []),
                    "run_id": record.get("run_id"),
                    "identity": record.get("identity"),
                    "independent": independent,
                    "independence_reason": reason,
                    "superseded": is_superseded,
                }
            )
            if is_superseded:
                continue
            if record.get("outcome") == "negative":
                contradictory.append(record["id"])
            if record.get("outcome") != "positive":
                continue
            if entry["principal"] == tgt_pid and record.get("scope") == "original":
                same_principal_original_positive = True
            if independent:
                independent_principals.add(entry["principal"])
                if record.get("scope") == "original":
                    independent_original_positive = True
                elif record.get("scope") == "extended":
                    independent_extended_positive = True
        level = base_level
        if requirement is not None:
            if same_principal_original_positive:
                level = "E2"
            if not contradictory and level == "E2" and independent_original_positive:
                level = "E3"
            if not contradictory and level == "E3" and independent_extended_positive:
                level = "E4"
        if contradictory:
            blockers.append("contradictory_outcome")
        if not same_principal_original_positive:
            blockers.append("no_repeated_original")
        if level == "E2" and not independent_original_positive:
            blockers.append("no_independent_reproduction")
        if level == "E3" and not independent_extended_positive:
            blockers.append("no_independent_target_extension")
        approval = None
        for item in self.store.list_shared_records("approvals"):
            if item.get("target") == target_key and self._approval_valid(item, tgt_pid):
                approval = item
                break
        if level == "E4" and approval is not None and not contradictory:
            level = "E5"
        elif level == "E4" and approval is None:
            blockers.append("no_reviewed_approval")
        return {
            "target": target_key,
            "record": tgt_record,
            "level": level,
            "meaning": MATURITY_LEVELS[level],
            "requirement": requirement,
            "outcomes": outcomes,
            "contradictory_outcomes": contradictory,
            "independent_principals": sorted(independent_principals),
            "principals": sorted({entry["principal"] for entry in entries} | {tgt_pid}),
            "approval": approval,
            "blockers": blockers,
        }

    def evaluate_maturity(self, target: Any, *, principal: str | None = None) -> dict[str, Any]:
        return self.replication_report(target, principal=principal)

    @staticmethod
    def _approval_valid(record: dict[str, Any], origin_principal: str) -> bool:
        try:
            reviewer = _text(record.get("reviewer"), "approval reviewer")
            if reviewer == origin_principal:
                return False
            _payload(record.get("applicability"), "approval applicability")
            if not isinstance(record.get("contrary_outcomes"), (list, tuple)):
                return False
            permissions = record.get("permissions")
            if not isinstance(permissions, (list, tuple)) or not permissions:
                return False
            for permission in permissions:
                if not isinstance(permission, str) or permission not in PURPOSES:
                    return False
            _payload(record.get("costs"), "approval costs")
            _payload(record.get("safeguards"), "approval safeguards")
            _payload(record.get("reversal"), "approval reversal")
        except ValidationError:
            return False
        return True

    def record_approval(
        self,
        pid: str,
        approval_id: str,
        *,
        target: Any,
        reviewer: str,
        applicability: Any,
        contrary_outcomes: list[Any],
        permissions: list[str],
        costs: Any,
        safeguards: Any,
        reversal: Any,
        scope: Any = None,
    ) -> dict[str, Any]:
        aid = check_id(approval_id, "approval id")
        pid_value = check_id(pid, "principal id")
        tgt_pid, tgt_kind, tgt_id, _ = _resolve_target(
            self.store, None, target, kinds=("hypotheses", "findings", "claims")
        )
        target_key = _target_key(tgt_pid, tgt_kind, tgt_id)
        report = self.replication_report(target_key)
        if report["level"] not in {"E4", "E5"}:
            raise ValidationError("E5 review requires independent target-local evidence at E4")
        if pid_value == tgt_pid:
            raise ValidationError("maturity approval must come from an independent principal")
        reviewer_name = _text(reviewer, "approval reviewer")
        if reviewer_name == tgt_pid:
            raise ValidationError("reviewer must be independent of the origin principal")
        applicability_value = _payload(applicability, "approval applicability")
        if not isinstance(contrary_outcomes, (list, tuple)):
            raise ValidationError("approval contrary_outcomes must be a list")
        acknowledged = {str(item) for item in contrary_outcomes}
        if not set(report["contradictory_outcomes"]).issubset(acknowledged):
            raise ValidationError("approval must review all contradictory outcomes")
        permission_list = _text_list(permissions, "approval permissions")
        for permission in permission_list:
            if permission not in PURPOSES:
                raise ValidationError(f"unsupported approval permission: {permission!r}")
        costs_value = _payload(costs, "approval costs")
        safeguards_value = _payload(safeguards, "approval safeguards")
        reversal_value = _payload(reversal, "approval reversal")
        scope_value = _payload(
            scope if scope is not None else applicability_value, "approval scope"
        )
        record = {
            "schema_version": 1,
            "kind": "approvals",
            "id": aid,
            "principal": pid_value,
            "reviewer": reviewer_name,
            "target": target_key,
            "origin_principal": tgt_pid,
            "applicability": applicability_value,
            "contrary_outcomes": list(contrary_outcomes),
            "permissions": permission_list,
            "costs": costs_value,
            "safeguards": safeguards_value,
            "reversal": reversal_value,
            "scope": scope_value,
        }
        self.store.put_shared_record("approvals", aid, record)
        self.store.append_event(
            pid_value,
            "maturity.approved",
            {"kind": "approvals", "id": aid, "target": target_key},
            actor=pid_value,
        )
        return record

    def approve_shared_default(
        self,
        pid: str,
        default_id: str,
        *,
        target: Any,
        approval: str,
        scope: Any = None,
    ) -> dict[str, Any]:
        did = check_id(default_id, "default id")
        pid_value = check_id(pid, "principal id")
        approval_id = check_id(approval, "approval id")
        tgt_pid, tgt_kind, tgt_id, _ = _resolve_target(
            self.store, None, target, kinds=("hypotheses", "findings", "claims")
        )
        target_key = _target_key(tgt_pid, tgt_kind, tgt_id)
        approval_record = self.store.get_shared_record("approvals", approval_id)
        if approval_record.get("target") != target_key:
            raise ValidationError("approval does not target the requested record")
        if pid_value == tgt_pid:
            raise ValidationError(
                "shared default requires approval by a principal other than the origin"
            )
        report = self.replication_report(target_key)
        if report["level"] != "E5":
            raise ValidationError(
                "shared default requires E5 maturity with independent reviewed approval"
            )
        scope_value = _payload(
            scope
            if scope is not None
            else approval_record.get("scope") or approval_record.get("applicability"),
            "default scope",
        )
        requirement = report.get("requirement") or {}
        record = {
            "schema_version": 1,
            "kind": "defaults",
            "id": did,
            "approved_by": pid_value,
            "origin_principal": tgt_pid,
            "target": target_key,
            "approval": approval_id,
            "maturity": "E5",
            "scope": scope_value,
            "populations": requirement.get("populations", []),
            "conditions": requirement.get("conditions"),
            "permissions": approval_record["permissions"],
            "safeguards": approval_record["safeguards"],
            "reversal": approval_record["reversal"],
        }
        return self.store.put_shared_record("defaults", did, record)

    def shared_defaults(self) -> list[dict[str, Any]]:
        return self.store.list_shared_records("defaults")


def _value_references(
    value: Any,
    target_principal: str | None,
    target_kind: str,
    target_id: str,
) -> bool:
    if isinstance(value, dict):
        explicit_principal = value.get("principal")
        if (
            explicit_principal is not None
            and target_principal is not None
            and explicit_principal != target_principal
        ):
            return False
        if value.get("id") == target_id:
            value_kind = value.get("kind")
            if value_kind is None or value_kind == target_kind:
                return True
        for key, item in value.items():
            if key in {"id", "kind", "principal"}:
                continue
            if _value_references(item, target_principal, target_kind, target_id):
                return True
        return False
    if isinstance(value, (list, tuple)):
        return any(
            _value_references(item, target_principal, target_kind, target_id) for item in value
        )
    if isinstance(value, str):
        if value == target_id or value == f"{target_kind}:{target_id}":
            return True
        if target_principal is not None:
            return value == f"{target_principal}/{target_kind}/{target_id}"
        return False
    return False


def _record_references(
    data: dict[str, Any],
    target_principal: str | None,
    target_kind: str,
    target_id: str,
) -> bool:
    for key, value in data.items():
        if key in {"id", "kind", "principal", "schema_version"}:
            continue
        if _value_references(value, target_principal, target_kind, target_id):
            return True
    return False


__all__ = [
    "ADAPTERS",
    "DECISION_TYPES",
    "DISCOVERY_CLASSES",
    "E_LEVELS",
    "FINDING_LINK_CATEGORIES",
    "FINDING_OUTCOMES",
    "LOCATOR_TYPES",
    "MATURITY_LEVELS",
    "METHODS",
    "REPLICATION_OUTCOMES",
    "SOURCE_TYPES",
    "DocumentAdapter",
    "ImageAdapter",
    "PublicationAdapter",
    "ResearchOffice",
    "StructuredDataAdapter",
    "WebsiteAdapter",
]
