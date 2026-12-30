"""Principal-independent contracts for research, execution and adoption.

The package implements the three-plane harness described in
``docs/ARCHITECTURE.md``.  Modules import only ``core`` and each other
along the documented dependency direction; principal-specific code lives outside
the package.
"""

from __future__ import annotations

from .core import (
    AccessDenied,
    Conflict,
    Harness,
    HarnessError,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    digest_object,
    sha256_hex,
    utc_now,
)

HARNESS_SCHEMA_VERSION = "1.0"

__all__ = [
    "HARNESS_SCHEMA_VERSION",
    "AccessDenied",
    "Conflict",
    "Harness",
    "HarnessError",
    "NotFound",
    "Store",
    "ValidationError",
    "canonical_json",
    "digest_object",
    "sha256_hex",
    "utc_now",
]
