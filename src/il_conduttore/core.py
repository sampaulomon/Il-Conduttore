"""Core storage, canonicalisation, identity and ledger primitives for the harness.

The harness keeps research state in immutable, content-addressed records under a
single root directory.  Principals own separate subtrees; shared registries hold
only explicitly published, non-protected records.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")

PURPOSES = frozenset(
    {"research", "retrieval", "training", "evaluation", "derivation", "publication"}
)


class HarnessError(Exception):
    """Base class for harness failures."""


class ValidationError(HarnessError):
    """A record or request violates the harness contract."""


class AccessDenied(HarnessError):
    """A principal lacks permission for the requested operation."""


class NotFound(HarnessError):
    """A requested record, blob or principal does not exist."""


class Conflict(HarnessError):
    """An immutable record already exists with different content."""


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_id(value: Any, what: str = "id") -> str:
    if not isinstance(value, str) or not SAFE_ID.match(value):
        raise ValidationError(f"invalid {what}: {value!r}")
    return value


def canonical_json(obj: Any) -> str:
    """Return deterministic, strict JSON for hashing and on-disk storage."""
    try:
        return json.dumps(
            obj,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"object is not canonical JSON: {exc}") from exc


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def digest_object(obj: Any) -> str:
    return f"sha256:{sha256_hex(canonical_json(obj))}"


def check_digest(value: Any) -> str:
    if not isinstance(value, str) or not DIGEST_RE.match(value):
        raise ValidationError(f"invalid digest: {value!r}")
    return value


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise NotFound(str(path)) from exc
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"corrupt JSON at {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValidationError(f"record at {path} is not an object")
    return value


class Store:
    """Filesystem-backed harness store rooted at a directory."""

    def __init__(self, root: str | os.PathLike[str]):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._ledger_tails: dict[str, tuple[tuple[int, int, int, int], int, str | None]] = {}

    # -- paths ---------------------------------------------------------
    def _path(self, *parts: str) -> Path:
        candidate = self.root.joinpath(*parts).resolve()
        if self.root != candidate and self.root not in candidate.parents:
            raise ValidationError("path escapes harness root")
        return candidate

    def principal_dir(self, pid: str) -> Path:
        check_id(pid, "principal id")
        return self._path("principals", pid)

    def _ensure_principal(self, pid: str) -> Path:
        directory = self.principal_dir(pid)
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    # -- records -------------------------------------------------------
    def record_path(self, pid: str, kind: str, rid: str) -> Path:
        check_id(kind, "record kind")
        check_id(rid, "record id")
        return self._path(
            "principals", check_id(pid, "principal id"), "records", kind, f"{rid}.json"
        )

    def put_record(
        self,
        pid: str,
        kind: str,
        rid: str,
        data: dict[str, Any],
        *,
        immutable: bool = True,
    ) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise ValidationError("record must be an object")
        self._ensure_principal(pid)
        path = self.record_path(pid, kind, rid)
        with self._lock:
            if path.exists() and immutable:
                existing = _read_json_file(path)
                if existing != data:
                    raise Conflict(f"immutable record {kind}/{rid} already exists")
                return existing
            _atomic_write(path, (canonical_json(data) + "\n").encode("utf-8"))
        return data

    def get_record(self, pid: str, kind: str, rid: str) -> dict[str, Any]:
        path = self.record_path(pid, kind, rid)
        return _read_json_file(path)

    def has_record(self, pid: str, kind: str, rid: str) -> bool:
        return self.record_path(pid, kind, rid).exists()

    def list_records(self, pid: str, kind: str) -> list[dict[str, Any]]:
        check_id(kind, "record kind")
        directory = self._path("principals", check_id(pid, "principal id"), "records", kind)
        if not directory.exists():
            return []
        records = []
        for path in sorted(directory.glob("*.json")):
            records.append(_read_json_file(path))
        return records

    # -- shared registry ----------------------------------------------
    def shared_path(self, kind: str, rid: str) -> Path:
        check_id(kind, "registry kind")
        check_id(rid, "record id")
        return self._path("shared", kind, f"{rid}.json")

    def put_shared_record(self, kind: str, rid: str, data: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise ValidationError("record must be an object")
        path = self.shared_path(kind, rid)
        with self._lock:
            if path.exists():
                existing = _read_json_file(path)
                if existing != data:
                    raise Conflict(f"shared record {kind}/{rid} already exists")
                return existing
            _atomic_write(path, (canonical_json(data) + "\n").encode("utf-8"))
        return data

    def get_shared_record(self, kind: str, rid: str) -> dict[str, Any]:
        return _read_json_file(self.shared_path(kind, rid))

    def list_shared_records(self, kind: str) -> list[dict[str, Any]]:
        check_id(kind, "registry kind")
        directory = self._path("shared", kind)
        if not directory.exists():
            return []
        return [_read_json_file(p) for p in sorted(directory.glob("*.json"))]

    # -- blobs ---------------------------------------------------------
    def blob_path(self, pid: str, digest: str) -> Path:
        check_digest(digest)
        return self._path(
            "principals", check_id(pid, "principal id"), "blobs", "sha256", digest.split(":", 1)[1]
        )

    def put_blob(self, pid: str, data: bytes | str) -> str:
        if isinstance(data, str):
            data = data.encode("utf-8")
        if not isinstance(data, (bytes, bytearray)):
            raise ValidationError("blob must be bytes or str")
        self._ensure_principal(pid)
        digest = f"sha256:{sha256_hex(bytes(data))}"
        path = self.blob_path(pid, digest)
        with self._lock:
            if not path.exists():
                _atomic_write(path, bytes(data))
        return digest

    def get_blob(self, pid: str, digest: str) -> bytes:
        path = self.blob_path(pid, digest)
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise NotFound(f"blob {digest}") from exc

    def has_blob(self, pid: str, digest: str) -> bool:
        return self.blob_path(pid, digest).exists()

    # -- ledger --------------------------------------------------------
    def ledger_path(self, pid: str) -> Path:
        return self._path("principals", check_id(pid, "principal id"), "ledger.jsonl")

    def read_events(self, pid: str, event_type: str | None = None) -> list[dict[str, Any]]:
        path = self.ledger_path(pid)
        if not path.exists():
            return []
        events = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValidationError(f"corrupt ledger for {pid}: {exc}") from exc
            if event_type is None or event.get("type") == event_type:
                events.append(event)
        return events

    def _ledger_tail(self, pid: str) -> tuple[int, str | None]:
        """Return the ledger's last sequence and digest, caching unchanged files."""
        path = self.ledger_path(pid)
        try:
            stat = path.stat()
        except FileNotFoundError:
            self._ledger_tails.pop(pid, None)
            return 0, None
        key = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
        cached = self._ledger_tails.get(pid)
        if cached is not None and cached[0] == key:
            return cached[1], cached[2]
        events = self.read_events(pid)
        seq = len(events)
        prev = events[-1]["digest"] if events else None
        self._ledger_tails[pid] = (key, seq, prev)
        return seq, prev

    def append_event(
        self,
        pid: str,
        event_type: str,
        data: dict[str, Any],
        *,
        actor: str | None = None,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        check_id(pid, "principal id")
        if not isinstance(data, dict):
            raise ValidationError("event data must be an object")
        self._ensure_principal(pid)
        path = self.ledger_path(pid)
        with self._lock:
            seq, prev = self._ledger_tail(pid)
            seq += 1
            body = {
                "seq": seq,
                "type": event_type,
                "actor": actor or pid,
                "timestamp": timestamp or utc_now(),
                "data": data,
                "prev": prev,
            }
            body["digest"] = digest_object(body)
            with path.open("ab") as handle:
                handle.write((canonical_json(body) + "\n").encode("utf-8"))
                handle.flush()
                os.fsync(handle.fileno())
            stat = path.stat()
            self._ledger_tails[pid] = (
                (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns),
                seq,
                body["digest"],
            )
        return body

    def verify_ledger(self, pid: str) -> bool:
        prev = None
        for index, event in enumerate(self.read_events(pid), start=1):
            if event.get("seq") != index or event.get("prev") != prev:
                raise ValidationError(f"ledger chain broken at seq {index} for {pid}")
            digest = event.get("digest")
            body = {k: v for k, v in event.items() if k != "digest"}
            if digest != digest_object(body):
                raise ValidationError(f"ledger digest mismatch at seq {index} for {pid}")
            prev = digest
        return True

    # -- listing -------------------------------------------------------
    def principal_ids(self) -> list[str]:
        directory = self._path("principals")
        if not directory.exists():
            return []
        return sorted(p.name for p in directory.iterdir() if p.is_dir())

    def iter_records(self, kind: str) -> Iterable[tuple[str, dict[str, Any]]]:
        check_id(kind, "record kind")
        for pid in self.principal_ids():
            for record in self.list_records(pid, kind):
                yield pid, record


class Harness:
    """Convenience facade owning a :class:`Store`."""

    def __init__(self, root: str | os.PathLike[str]):
        self.store = Store(root)
