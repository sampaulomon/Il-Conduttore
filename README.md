# Il-Conduttore

[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache%202.0-blue.svg)](LICENSE)

Il-Conduttore is a principal-independent research harness: a small, stdlib-only Python
library that keeps research state reproducible, auditable and transferable across projects.
It provides shared control-plane contracts, registries and simulated execution adapters so
domain research projects can record what was done and why without sharing private data or
code.

A **principal** is one domain-specific research project (for example an ontology, its data,
models and workflows) that lives in its own repository and registers with the harness through
a manifest under `principals/`.

> Status: v0.1.0, contract-first and early. Python >= 3.12, no runtime dependencies outside
> the standard library. Execution adapters in this repository are deterministic simulated
> executors, not real compute. Versioning and release rules are in
> [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md).

## Core concepts

A principal lives outside this repository. Il-Conduttore defines the records, registries and
contracts that all principals share; it does not train models or run experiments itself.

### Three planes

| Plane | Owns | Must not depend on |
|---|---|---|
| Control | Canonical contracts, schemas, registries, decision and audit records, release policy | Principal data, model weights, training code, execution backends |
| Execution | Portable job manifests, runners, metering, inference and training adapters | Principal-private storage or principal-specific code in core |
| Principal data | Sources, evidence, datasets, models, private caches, principal plugins and workflows | Another principal's data unless explicitly published |

Dependency direction is one-way: principal plugins and execution adapters depend on control
contracts, and control never imports them. Tests enforce the module boundaries.

### Immutable records

Records are immutable JSON with content identity `sha256:<hex>` over canonical JSON.
Corrections supersede existing records rather than overwriting them. Principal data is stored
in principal-scoped subtrees and reaches `shared/` only through an explicit release. Each
principal also has an append-only, hash-chained event ledger that can be verified.

## Quick start

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/). Development tools (`pytest`
and `ruff`) are declared in the `dev` dependency group.

```bash
uv sync --group dev
uv run pytest -q          # unit and architecture checks
uv run ruff check src tests
uv run ruff format --check src tests
```

CI runs the same three checks on Python 3.12 and 3.13.

### Small Python example

```python
from tempfile import TemporaryDirectory

from il_conduttore import Store

with TemporaryDirectory() as root:
    store = Store(root)
    digest = store.put_blob("example", b"evidence")
    store.put_record("example", "studies", "s1", {"title": "demo", "evidence": digest})
    event = store.append_event("example", "study-recorded", {"study": "s1"})
    print(digest)                          # sha256:<hex>
    print(event["seq"])                    # 1
    print(store.verify_ledger("example"))  # True
```

## Repository layout

```
src/il_conduttore/   control-plane contracts, registries and simulated execution adapters
principals/          principal manifests, one directory per principal
tests/               pytest suite, including one-way import boundary checks
scripts/             CI checks, deployment and operations scripts
deploy/              machine-checked deployment configuration and templates
docs/                architecture, threat model, research, operations and programme history
.github/             CI and tooling workflows, issue and pull-request templates
```

## Documentation

[`docs/README.md`](docs/README.md) is the annotated index of the full documentation set,
including normativity, status and programme-history notes. Main documents:

| Document | Covers |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Boundary specification: the three planes, canonical entities, extension contracts, rejected alternatives |
| [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) | Trust boundaries, protected assets, implemented controls, supported deployment profiles, unsupported security claims |
| [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md) | Versioning, release policy, controlled adoption, rollback, capability tracking |
| [`docs/EXTENSION_AUTHORING.md`](docs/EXTENSION_AUTHORING.md) | Adding a principal without editing shared-core source |
| [`docs/MIGRATION.md`](docs/MIGRATION.md) | Wrapping an existing project's workflows as harness stages |
| [`docs/BASELINE.md`](docs/BASELINE.md) | Repeatable local baselines and failure semantics |
| [`docs/VERTICAL_SLICE.md`](docs/VERTICAL_SLICE.md) | End-to-end slice: research → controlled experiment → recorded negative result |
| [`docs/TOOLING.md`](docs/TOOLING.md) | CI/QA checks, scripts and gates |

## Contributing, security, licence

- [`CONTRIBUTING.md`](CONTRIBUTING.md) — setup, checks, ground rules and pull-request
  expectations.
- [`SECURITY.md`](SECURITY.md) — how to report a vulnerability privately.
- [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) — community expectations.

Licensed under the [Apache License 2.0](LICENSE); see [`NOTICE`](NOTICE) for attribution.
