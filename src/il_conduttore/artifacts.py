"""Artifact identity, typed fingerprinting and provenance contracts (H07).

Artifacts are immutable manifests backed by content-addressed blobs in a
principal-scoped :class:`~il_conduttore.core.Store`.  Identity dimensions are
kept separate: byte identity, logical identity, construction lineage, execution
context, semantic-equivalence evidence and current authorization.  A matching
digest is neither necessary nor sufficient evidence of scientific equivalence.

Fingerprint providers are deterministic and pluggable.  Each provider declares a
kind, a version and a pure ``compute(payload) -> descriptor`` function; the
registry namespaces the resulting digest with the provider identity so provider
revisions are explicit derivation dependencies.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .core import (
    Conflict,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
    sha256_hex,
)

SCHEMA_VERSION = "1.0"
ARTIFACT_KIND = "artifacts"
METERING_KIND = "metering"
FINGERPRINT_KINDS = (
    "content",
    "perceptual",
    "semantic",
    "dataset",
    "pipeline",
    "model",
    "environment",
)
ARTIFACT_PURPOSES = frozenset(
    {"research", "retrieval", "training", "evaluation", "derivation", "publication"}
)

_UNSET = object()


def _check_purposes(purposes: Iterable[str]) -> list[str]:
    if isinstance(purposes, str):
        raise ValidationError("purposes must be a sequence of purpose names")
    result = sorted({str(purpose) for purpose in purposes})
    if not result:
        raise ValidationError("artifact must declare at least one purpose")
    unknown = [p for p in result if p not in ARTIFACT_PURPOSES]
    if unknown:
        raise ValidationError(f"unknown artifact purposes: {unknown}")
    return result


def _normalize_digest(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.startswith("sha256:") or len(value) != 71:
        raise ValidationError(f"invalid {what}: {value!r}")
    int(value.split(":", 1)[1], 16)
    return value


class FingerprintProvider:
    """A deterministic, versioned fingerprint provider."""

    def __init__(
        self,
        kind: str,
        name: str,
        version: str,
        compute: Callable[[Any], Any],
    ):
        if kind not in FINGERPRINT_KINDS:
            raise ValidationError(f"unknown fingerprint kind: {kind!r}")
        if not isinstance(name, str) or not name:
            raise ValidationError("fingerprint provider name must be non-empty")
        if not isinstance(version, str) or not version:
            raise ValidationError("fingerprint provider version must be non-empty")
        if not callable(compute):
            raise ValidationError("fingerprint provider compute must be callable")
        self.kind = kind
        self.name = name
        self.version = version
        self._compute = compute

    def descriptor(self, payload: Any) -> Any:
        return self._compute(payload)

    def fingerprint(self, payload: Any) -> dict[str, Any]:
        try:
            descriptor = self._compute(payload)
            canonical_json(descriptor)
        except ValidationError:
            raise
        except Exception as exc:  # pragma: no cover - defensive boundary
            raise ValidationError(f"{self.kind} fingerprint provider failed: {exc}") from exc
        digest = digest_object(
            {
                "kind": self.kind,
                "provider": self.name,
                "version": self.version,
                "descriptor": descriptor,
            }
        )
        return {
            "kind": self.kind,
            "provider": self.name,
            "version": self.version,
            "digest": digest,
            "descriptor_digest": digest_object(descriptor),
        }


# -- deterministic built-in providers --------------------------------------


def _content_descriptor(payload: Any) -> dict[str, Any]:
    if isinstance(payload, (bytes, bytearray)):
        return {"bytes": f"sha256:{sha256_hex(bytes(payload))}"}
    if isinstance(payload, str):
        return {"bytes": f"sha256:{sha256_hex(payload)}"}
    if isinstance(payload, Mapping):
        return {"object": digest_object(dict(payload))}
    raise ValidationError("content fingerprint payload must be bytes, str or mapping")


def _perceptual_descriptor(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValidationError("perceptual fingerprint payload must be a descriptor mapping")
    for key in ("method", "representation"):
        if key not in payload or not isinstance(payload[key], str) or not payload[key]:
            raise ValidationError(f"perceptual descriptor requires non-empty {key!r}")
    return dict(payload)


def _semantic_descriptor(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValidationError("semantic fingerprint payload must be a descriptor mapping")
    if "meaning" not in payload:
        raise ValidationError("semantic descriptor requires 'meaning'")
    return dict(payload)


def _dataset_descriptor(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValidationError("dataset fingerprint payload must be a mapping")
    items = payload.get("items")
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes)):
        raise ValidationError("dataset descriptor requires ordered 'items'")
    normalized = []
    for item in items:
        if isinstance(item, str):
            normalized.append(_normalize_digest(item, "dataset item digest"))
        elif isinstance(item, Mapping) and "digest" in item:
            normalized.append(dict(item))
        else:
            raise ValidationError("dataset items must be digests or mappings with digest")
    return {
        "items": normalized,
        "order_sensitive": bool(payload.get("order_sensitive", True)),
        "schema": payload.get("schema"),
    }


def _pipeline_descriptor(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValidationError("pipeline fingerprint payload must be a mapping")
    return dict(payload)


def _model_descriptor(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValidationError("model fingerprint payload must be a mapping")
    weights = payload.get("weights")
    if weights is None:
        raise ValidationError("model descriptor requires 'weights'")
    if isinstance(weights, str):
        _normalize_digest(weights, "model weights digest")
    elif not isinstance(weights, Mapping):
        raise ValidationError("model weights must be a digest or mapping")
    return dict(payload)


def _environment_descriptor(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValidationError("environment fingerprint payload must be a mapping")
    if "software" not in payload:
        raise ValidationError("environment descriptor requires 'software'")
    return dict(payload)


_DEFAULT_PROVIDERS: tuple[FingerprintProvider, ...] = (
    FingerprintProvider("content", "builtin.content", "1", _content_descriptor),
    FingerprintProvider("perceptual", "builtin.perceptual", "1", _perceptual_descriptor),
    FingerprintProvider("semantic", "builtin.semantic", "1", _semantic_descriptor),
    FingerprintProvider("dataset", "builtin.dataset", "1", _dataset_descriptor),
    FingerprintProvider("pipeline", "builtin.pipeline", "1", _pipeline_descriptor),
    FingerprintProvider("model", "builtin.model", "1", _model_descriptor),
    FingerprintProvider("environment", "builtin.environment", "1", _environment_descriptor),
)


class FingerprintRegistry:
    """Registry of deterministic fingerprint providers."""

    def __init__(self, *, include_defaults: bool = True):
        self._providers: dict[str, FingerprintProvider] = {}
        if include_defaults:
            for provider in _DEFAULT_PROVIDERS:
                self._providers[provider.kind] = provider

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))

    def register(self, provider: FingerprintProvider, *, replace: bool = False) -> None:
        if not isinstance(provider, FingerprintProvider):
            raise ValidationError("provider must be a FingerprintProvider")
        existing = self._providers.get(provider.kind)
        if existing is not None:
            if (
                existing.name == provider.name
                and existing.version == provider.version
                and not replace
            ):
                raise Conflict(f"provider already registered for {provider.kind}")
            if not replace:
                raise ValidationError(
                    f"provider {provider.name}@{provider.version} conflicts with "
                    f"{existing.name}@{existing.version} for {provider.kind}"
                )
        self._providers[provider.kind] = provider

    def register_provider(
        self,
        kind: str,
        compute: Callable[[Any], Any],
        *,
        name: str | None = None,
        version: str = "1",
        replace: bool = False,
    ) -> FingerprintProvider:
        provider = FingerprintProvider(kind, name or f"builtin.{kind}", version, compute)
        self.register(provider, replace=replace)
        return provider

    def provider(self, kind: str) -> FingerprintProvider:
        if kind not in FINGERPRINT_KINDS:
            raise ValidationError(f"unknown fingerprint kind: {kind!r}")
        try:
            return self._providers[kind]
        except KeyError as exc:
            raise ValidationError(f"no fingerprint provider registered for {kind!r}") from exc

    def fingerprint(self, kind: str, payload: Any) -> dict[str, Any]:
        return self.provider(kind).fingerprint(payload)


def default_fingerprint_registry() -> FingerprintRegistry:
    return FingerprintRegistry()


@dataclass(frozen=True)
class ReuseDecision:
    """Result of a scoped reuse check for a previously registered artifact."""

    artifact_id: str
    reusable: bool
    reasons: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "artifact_id": self.artifact_id,
            "reusable": self.reusable,
            "reasons": list(self.reasons),
        }


def _normalize_inputs(
    registry: ArtifactRegistry, inputs: Iterable[str | Mapping[str, Any]]
) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for item in inputs:
        if isinstance(item, str):
            artifact_id = check_id(item, "input artifact id")
            role = "input"
            expected = None
        elif isinstance(item, Mapping):
            artifact_id = check_id(item.get("artifact_id"), "input artifact id")
            role = str(item.get("role", "input"))
            expected = item.get("digest")
        else:
            raise ValidationError(f"invalid input declaration: {item!r}")
        if not registry.exists(artifact_id):
            raise ValidationError(f"unknown input artifact: {artifact_id}")
        manifest = registry.get(artifact_id)
        digest = manifest["byte_digest"]
        if expected is not None and expected != digest:
            raise ValidationError(
                f"declared input digest {expected} does not match artifact {artifact_id}"
            )
        normalized.append(
            {
                "artifact_id": artifact_id,
                "role": role,
                "digest": digest,
                "derivation_digest": manifest["derivation"]["derivation_digest"],
            }
        )
    normalized.sort(key=lambda entry: (entry["artifact_id"], entry["role"]))
    return normalized


def _derivation_digest(
    *,
    fingerprint_type: str,
    fingerprint: Mapping[str, Any],
    inputs: Sequence[Mapping[str, str]],
    recipe_digest: str | None,
    execution_digest: str | None,
    representation: Any,
) -> str:
    return digest_object(
        {
            "fingerprint_type": fingerprint_type,
            "fingerprint": {
                "provider": fingerprint["provider"],
                "version": fingerprint["version"],
                "digest": fingerprint["digest"],
            },
            "inputs": [
                {"artifact_id": i["artifact_id"], "role": i["role"], "digest": i["digest"]}
                for i in inputs
            ],
            "recipe_digest": recipe_digest,
            "execution_digest": execution_digest,
            "representation": representation,
        }
    )


class ArtifactRegistry:
    """Principal-scoped registry of immutable artifact manifests."""

    def __init__(
        self,
        store: Store,
        pid: str,
        *,
        fingerprints: FingerprintRegistry | None = None,
    ):
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.fingerprints = fingerprints or default_fingerprint_registry()

    # -- creation ------------------------------------------------------
    def create(
        self,
        artifact_id: str,
        *,
        owner: str,
        artifact_type: str,
        data: bytes | str | None = None,
        blob_digest: str | None = None,
        media_type: str = "application/octet-stream",
        creation: Mapping[str, Any] | None = None,
        inputs: Iterable[str | Mapping[str, Any]] = (),
        fingerprint_type: str = "content",
        fingerprint_payload: Any = None,
        representation: Any = None,
        recipe: Mapping[str, Any] | None = None,
        execution_conditions: Mapping[str, Any] | None = None,
        purposes: Iterable[str] = ("research",),
        semantic_equivalence: Iterable[Mapping[str, Any]] = (),
        supersedes: str | None = None,
        created_at: str | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        check_id(artifact_id, "artifact id")
        if not isinstance(owner, str) or not owner:
            raise ValidationError("artifact owner must be a non-empty string")
        if not isinstance(artifact_type, str) or not artifact_type:
            raise ValidationError("artifact_type must be a non-empty string")
        if data is None and blob_digest is None:
            raise ValidationError("artifact requires data or blob_digest")
        if data is not None and blob_digest is not None:
            raise ValidationError("provide either data or blob_digest, not both")
        if data is not None:
            digest = self.store.put_blob(self.pid, data)
            raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        else:
            digest = _normalize_digest(blob_digest, "blob digest")
            if not self.store.has_blob(self.pid, digest):
                raise ValidationError(f"blob {digest} is not present in the store")
            raw = self.store.get_blob(self.pid, digest)
        creation_details = dict(creation) if creation is not None else {}
        if not isinstance(creation_details, dict):
            raise ValidationError("creation must be a mapping")
        creation_details.setdefault("registered_by", owner)

        normalized_inputs = _normalize_inputs(self, inputs)
        if fingerprint_type not in FINGERPRINT_KINDS:
            raise ValidationError(f"unknown fingerprint kind: {fingerprint_type!r}")
        payload = raw if fingerprint_payload is None else fingerprint_payload
        fingerprint = self.fingerprints.fingerprint(fingerprint_type, payload)
        recipe_digest = digest_object(dict(recipe)) if recipe is not None else None
        execution_digest = (
            digest_object(dict(execution_conditions)) if execution_conditions is not None else None
        )
        derivation_digest = _derivation_digest(
            fingerprint_type=fingerprint_type,
            fingerprint=fingerprint,
            inputs=normalized_inputs,
            recipe_digest=recipe_digest,
            execution_digest=execution_digest,
            representation=representation,
        )
        if supersedes is not None:
            check_id(supersedes, "supersedes artifact id")
            if not self.store.has_record(self.pid, ARTIFACT_KIND, supersedes):
                raise ValidationError(f"superseded artifact {supersedes} does not exist")
            if supersedes == artifact_id:
                raise ValidationError("artifact cannot supersede itself")

        equivalence = []
        for entry in semantic_equivalence:
            if not isinstance(entry, Mapping):
                raise ValidationError("semantic_equivalence entries must be mappings")
            equivalent_to = check_id(entry.get("equivalent_to"), "equivalent artifact id")
            contract = entry.get("contract")
            version = entry.get("version")
            evidence = entry.get("evidence")
            if not contract or not version or evidence is None:
                raise ValidationError(
                    "semantic equivalence requires contract, version and evidence"
                )
            if not self.store.has_record(self.pid, ARTIFACT_KIND, equivalent_to):
                raise ValidationError(f"equivalent artifact {equivalent_to} does not exist")
            equivalence.append(
                {
                    "equivalent_to": equivalent_to,
                    "contract": str(contract),
                    "version": str(version),
                    "evidence": evidence,
                }
            )

        purposes_norm = _check_purposes(purposes)
        logical_identity = digest_object(
            {
                "artifact_type": artifact_type,
                "media_type": media_type,
                "representation": representation,
                "schema_version": SCHEMA_VERSION,
            }
        )
        manifest: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "artifact_id": artifact_id,
            "principal": self.pid,
            "owner": owner,
            "artifact_type": artifact_type,
            "media_type": media_type,
            "byte_digest": digest,
            "byte_size": len(raw),
            "logical_identity": logical_identity,
            "created_at": created_at or _utc(),
            "creation": creation_details,
            "representation": representation,
            "metadata": dict(metadata) if metadata is not None else {},
            "purposes": purposes_norm,
            "authorization": {"principal": self.pid, "purposes": purposes_norm},
            "semantic_equivalence": equivalence,
            "supersedes": supersedes,
            "derivation": {
                "fingerprint_type": fingerprint_type,
                "fingerprint": fingerprint,
                "inputs": normalized_inputs,
                "recipe": dict(recipe) if recipe is not None else None,
                "recipe_digest": recipe_digest,
                "execution_conditions": (
                    dict(execution_conditions) if execution_conditions is not None else None
                ),
                "execution_digest": execution_digest,
                "derivation_digest": derivation_digest,
            },
        }
        manifest["manifest_digest"] = digest_object(manifest)
        stored = self.store.put_record(self.pid, ARTIFACT_KIND, artifact_id, manifest)
        self.store.append_event(
            self.pid,
            "artifact.registered",
            {
                "artifact_id": artifact_id,
                "byte_digest": digest,
                "derivation_digest": derivation_digest,
                "manifest_digest": stored["manifest_digest"],
            },
            actor=owner,
            timestamp=manifest["created_at"],
        )
        return stored

    # -- reading -------------------------------------------------------
    def get(self, artifact_id: str) -> dict[str, Any]:
        check_id(artifact_id, "artifact id")
        return self.store.get_record(self.pid, ARTIFACT_KIND, artifact_id)

    def exists(self, artifact_id: str) -> bool:
        return self.store.has_record(self.pid, ARTIFACT_KIND, check_id(artifact_id, "artifact id"))

    def list(self) -> list[dict[str, Any]]:
        return self.store.list_records(self.pid, ARTIFACT_KIND)

    def read_bytes(self, artifact_id: str) -> bytes:
        manifest = self.get(artifact_id)
        return self.store.get_blob(self.pid, manifest["byte_digest"])

    # -- lineage -------------------------------------------------------
    def lineage(self, artifact_id: str) -> dict[str, Any]:
        """Return the verified derivation graph with sources before dependents."""
        target = check_id(artifact_id, "artifact id")
        order: list[str] = []
        edges: list[dict[str, str]] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(current: str) -> None:
            if current in visited:
                return
            if current in visiting:
                raise ValidationError(f"artifact lineage cycle at {current}")
            visiting.add(current)
            manifest = self.get(current)
            for entry in manifest["derivation"]["inputs"]:
                parent = entry["artifact_id"]
                if not self.exists(parent):
                    raise ValidationError(f"artifact {current} declares missing input {parent}")
                parent_manifest = self.get(parent)
                if parent_manifest["byte_digest"] != entry["digest"]:
                    raise ValidationError(f"artifact {current} input {parent} digest changed")
                visit(parent)
                edges.append({"from": parent, "to": current, "role": entry["role"]})
            visiting.remove(current)
            visited.add(current)
            order.append(current)

        visit(target)
        nodes = [self.get(node) for node in order]
        return {
            "artifact_id": target,
            "order": order,
            "sources": [node for node in order if not self.get(node)["derivation"]["inputs"]],
            "nodes": nodes,
            "edges": edges,
        }

    def ancestry(self, artifact_id: str) -> list[str]:
        return self.lineage(artifact_id)["order"]

    def correction_chain(self, artifact_id: str) -> list[str]:
        chain = [check_id(artifact_id, "artifact id")]
        seen = set(chain)
        current = artifact_id
        while True:
            supersedes = self.get(current).get("supersedes")
            if not supersedes:
                break
            if supersedes in seen:
                raise ValidationError(f"correction cycle at {supersedes}")
            seen.add(supersedes)
            chain.append(supersedes)
            current = supersedes
        return chain

    # -- verification and reuse ---------------------------------------
    def verify(self, artifact_id: str) -> dict[str, Any]:
        """Verify byte, lineage and derivation integrity of an artifact."""
        manifest = self.get(artifact_id)
        problems: list[str] = []
        digest = manifest["byte_digest"]
        if not self.store.has_blob(self.pid, digest):
            problems.append("blob_missing")
        else:
            blob = self.store.get_blob(self.pid, digest)
            if f"sha256:{sha256_hex(blob)}" != digest:
                problems.append("blob_digest_mismatch")
            if len(blob) != manifest["byte_size"]:
                problems.append("byte_size_mismatch")
        derivation = manifest["derivation"]
        inputs = derivation["inputs"]
        for entry in inputs:
            if not self.exists(entry["artifact_id"]):
                problems.append(f"missing_input:{entry['artifact_id']}")
                continue
            parent = self.get(entry["artifact_id"])
            if parent["byte_digest"] != entry["digest"]:
                problems.append(f"input_digest_changed:{entry['artifact_id']}")
        recomputed = _derivation_digest(
            fingerprint_type=derivation["fingerprint_type"],
            fingerprint=derivation["fingerprint"],
            inputs=inputs,
            recipe_digest=derivation["recipe_digest"],
            execution_digest=derivation["execution_digest"],
            representation=manifest["representation"],
        )
        if recomputed != derivation["derivation_digest"]:
            problems.append("derivation_digest_mismatch")
        unsigned = {k: v for k, v in manifest.items() if k != "manifest_digest"}
        if digest_object(unsigned) != manifest["manifest_digest"]:
            problems.append("manifest_digest_mismatch")
        return {
            "artifact_id": artifact_id,
            "valid": not problems,
            "problems": problems,
            "byte_digest": digest,
            "derivation_digest": derivation["derivation_digest"],
        }

    def check_reuse(
        self,
        artifact_id: str,
        *,
        inputs: Iterable[str | Mapping[str, Any]] | None = None,
        input_digests: Mapping[str, str] | None = None,
        recipe: Any = _UNSET,
        execution_conditions: Any = _UNSET,
        representation: Any = _UNSET,
        fingerprint_type: str | None = None,
        fingerprint_payload: Any = _UNSET,
        purpose: str | None = None,
    ) -> ReuseDecision:
        """Check whether an existing artifact may be reused for current conditions.

        Reuse requires intact bytes, current authorization for the requested
        purpose, unchanged declared inputs, and unchanged recipe, execution
        conditions, representation and fingerprint provider identity.
        """
        manifest = self.get(artifact_id)
        reasons: list[str] = []
        if purpose is not None:
            if purpose not in ARTIFACT_PURPOSES:
                raise ValidationError(f"unknown purpose: {purpose!r}")
            if purpose not in manifest["purposes"]:
                reasons.append("purpose_not_authorized")
        verification = self.verify(artifact_id)
        reasons.extend(verification["problems"])
        derivation = manifest["derivation"]
        if inputs is not None:
            expected = _normalize_inputs(self, inputs)
            recorded = derivation["inputs"]
            if [(i["artifact_id"], i["role"], i["digest"]) for i in expected] != [
                (i["artifact_id"], i["role"], i["digest"]) for i in recorded
            ]:
                reasons.append("inputs_changed")
        if input_digests is not None:
            recorded_by_id = {i["artifact_id"]: i["digest"] for i in derivation["inputs"]}
            for parent, digest in input_digests.items():
                if recorded_by_id.get(parent) != digest:
                    reasons.append("inputs_changed")
                    break
                if self.exists(parent) and self.get(parent)["byte_digest"] != digest:
                    reasons.append("inputs_changed")
                    break
        if recipe is not _UNSET:
            current = digest_object(dict(recipe)) if recipe is not None else None
            if current != derivation["recipe_digest"]:
                reasons.append("recipe_changed")
        if execution_conditions is not _UNSET:
            current = (
                digest_object(dict(execution_conditions))
                if execution_conditions is not None
                else None
            )
            if current != derivation["execution_digest"]:
                reasons.append("execution_changed")
        if representation is not _UNSET and representation != manifest["representation"]:
            reasons.append("representation_changed")
        if fingerprint_type is not None or fingerprint_payload is not _UNSET:
            kind = fingerprint_type or derivation["fingerprint_type"]
            payload = (
                fingerprint_payload
                if fingerprint_payload is not _UNSET
                else self.store.get_blob(self.pid, manifest["byte_digest"])
            )
            current_fp = self.fingerprints.fingerprint(kind, payload)
            recorded_fp = derivation["fingerprint"]
            if (
                current_fp["kind"] != recorded_fp["kind"]
                or current_fp["provider"] != recorded_fp["provider"]
                or current_fp["version"] != recorded_fp["version"]
                or current_fp["digest"] != recorded_fp["digest"]
            ):
                reasons.append("fingerprint_changed")
        unique = tuple(dict.fromkeys(reasons))
        return ReuseDecision(artifact_id=artifact_id, reusable=not unique, reasons=unique)

    # -- equivalence and scoped lookup ---------------------------------
    def semantically_equivalent(
        self, first: str, second: str, *, contract: str, version: str
    ) -> bool:
        """True only when explicit equivalence evidence declares the contract."""
        first_manifest = self.get(first)
        second_manifest = self.get(second)
        for source, target in (
            (first_manifest, second_manifest),
            (second_manifest, first_manifest),
        ):
            for entry in source["semantic_equivalence"]:
                if (
                    entry["equivalent_to"] == target["artifact_id"]
                    and entry["contract"] == contract
                    and entry["version"] == version
                ):
                    return True
        return False

    def find_by_fingerprint(
        self,
        kind: str,
        digest: str,
        *,
        purpose: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Scoped lookup within this principal store, optionally filtered by purpose."""
        if kind not in FINGERPRINT_KINDS:
            raise ValidationError(f"unknown fingerprint kind: {kind!r}")
        _normalize_digest(digest, "fingerprint digest")
        matches = []
        for manifest in self.list():
            fp = manifest["derivation"]["fingerprint"]
            if fp["kind"] != kind or fp["digest"] != digest:
                continue
            if purpose is not None and purpose not in manifest["purposes"]:
                continue
            matches.append(manifest)
            if limit is not None and len(matches) >= limit:
                break
        return matches


def _utc() -> str:
    from .core import utc_now

    return utc_now()
