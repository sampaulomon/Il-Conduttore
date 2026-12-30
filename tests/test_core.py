from __future__ import annotations

import pytest

from il_conduttore.core import (
    Conflict,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    digest_object,
)


def test_canonical_json_is_order_independent_and_strict():
    assert canonical_json({"b": 1, "a": [2, 3]}) == canonical_json({"a": [2, 3], "b": 1})
    assert digest_object({"a": 1}) == digest_object({"a": 1})
    with pytest.raises(ValidationError):
        canonical_json({"x": float("nan")})


def test_records_are_immutable_and_principal_scoped(store: Store):
    payload = {"kind": "study", "title": "example"}
    assert store.put_record("alpha", "studies", "s1", payload) == payload
    assert store.get_record("alpha", "studies", "s1") == payload
    assert store.list_records("alpha", "studies") == [payload]
    assert store.list_records("beta", "studies") == []
    with pytest.raises(Conflict):
        store.put_record("alpha", "studies", "s1", {"kind": "study", "title": "changed"})
    with pytest.raises(NotFound):
        store.get_record("alpha", "studies", "missing")


def test_blob_round_trip_and_missing(store: Store):
    digest = store.put_blob("alpha", b"payload")
    assert digest.startswith("sha256:")
    assert store.get_blob("alpha", digest) == b"payload"
    assert store.has_blob("alpha", digest)
    assert not store.has_blob("beta", digest)
    with pytest.raises(NotFound):
        store.get_blob("beta", digest)


def test_ledger_detects_tampering(store: Store):
    first = store.append_event("alpha", "registered", {"x": 1}, timestamp="2026-01-01T00:00:00Z")
    second = store.append_event("alpha", "published", {"x": 2}, timestamp="2026-01-01T00:00:01Z")
    assert first["seq"] == 1 and first["prev"] is None
    assert second["seq"] == 2 and second["prev"] == first["digest"]
    assert store.verify_ledger("alpha")
    path = store.ledger_path("alpha")
    path.write_text(path.read_text().replace('"x":1', '"x":9'), encoding="utf-8")
    with pytest.raises(ValidationError):
        store.verify_ledger("alpha")


def test_ledger_cache_refreshes_after_external_append(store: Store):
    store.append_event("alpha", "registered", {"x": 1}, timestamp="2026-01-01T00:00:00Z")
    other = Store(store.root)
    second = other.append_event("alpha", "published", {"x": 2}, timestamp="2026-01-01T00:00:01Z")
    third = store.append_event("alpha", "verified", {"x": 3}, timestamp="2026-01-01T00:00:02Z")
    assert third["seq"] == 3
    assert third["prev"] == second["digest"]
    assert store.verify_ledger("alpha")


def test_path_traversal_is_rejected(store: Store):
    with pytest.raises(ValidationError):
        store.put_record("../escape", "studies", "s1", {"a": 1})
    with pytest.raises(ValidationError):
        store.put_record("alpha", "studies", "../escape", {"a": 1})
