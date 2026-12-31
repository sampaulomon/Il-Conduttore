# Il-Conduttore

[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache%202.0-blue.svg)](LICENSE)

**A principal-independent research harness: immutable contracts, explicit boundaries and
recorded evidence for research work that has to stay reproducible, auditable and
transferable across principals.**

A *principal* is one domain-specific research project (an ontology, its data, its models
and its workflows) that lives in its own repository and registers itself here through a
manifest. Il-Conduttore defines the control-plane records, registries and adapters all
principals share; it does not train models or run experiments itself.

> Status: v0.1.0, contract-first and early. The package is stdlib-only Python (>= 3.12) and
> its execution adapters are deterministic simulated executors, not real compute. Versioning
> and release rules are in [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md).

## Three planes

| Plane | Owns | Must not depend on |
|---|---|---|
| Control | Canonical contracts, schemas, registries, decision and audit records, release policy | Principal data, model weights, training code, execution backends |
| Execution | Portable job manifests, runners, metering, inference and training adapters | Principal-private storage or principal-specific code in core |
| Principal data | Sources, evidence, datasets, models, private caches, principal plugins and workflows | Another principal's data unless explicitly published |

Dependency direction is one-way: principal plugins and execution adapters depend on control
contracts, and control never imports them. Records are immutable JSON with content identity
`sha256:<hex>` over canonical JSON; corrections supersede rather than overwrite; principal
data is stored in principal-scoped subtrees and reaches `shared/` only through an explicit
release.

## Quick start

```bash
uv run pytest -q          # unit and architecture checks
uv run ruff check src tests
uv run ruff format --check src tests
```

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/). There are no runtime
dependencies outside the standard library.

## Layout

```
src/il_conduttore/   control-plane contracts and registries (stdlib only)
tests/               pytest suite, including one-way import boundary checks
principals/          principal manifests (one directory per principal)
docs/                architecture, threat model, compatibility, baselines, migration
docs/research/       harness platform research notes
```

## Documentation

| Document | Covers |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Boundary specification: the three planes, canonical entities, extension contracts, rejected alternatives |
| [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) | Trust boundaries, protected assets, implemented controls, supported deployment profiles, unsupported security claims |
| [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md) | Versioning, release policy, controlled adoption, rollback, capability tracking |
| [`docs/EXTENSION_AUTHORING.md`](docs/EXTENSION_AUTHORING.md) | Adding a principal without editing shared-core source |
| [`docs/MIGRATION.md`](docs/MIGRATION.md) | Wrapping an existing project's workflows as harness stages |
| [`docs/BASELINE.md`](docs/BASELINE.md) | Repeatable local baselines and failure semantics |
| [`docs/VERTICAL_SLICE.md`](docs/VERTICAL_SLICE.md) | End-to-end slice: research → controlled experiment → recorded negative result |
| [`docs/research/`](docs/research/README.md) | Platform research notes, one question per note |

## Boundaries for contributors

- `src/il_conduttore/` contains no principal-specific domain logic. Principal code lives in
  its own repository and is reached through a manifest.
- Control contracts are immutable, content-addressed JSON records; principal data is
  scoped to its principal and published only through explicit releases.
- Tests enforce the one-way import direction between modules.

Read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before changing contracts or adding a
principal.

## Contributing, security, licence

- [`CONTRIBUTING.md`](CONTRIBUTING.md) — setup, checks and pull-request expectations.
- [`SECURITY.md`](SECURITY.md) — how to report a vulnerability privately.
- [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) — community expectations.

Licensed under the [Apache License 2.0](LICENSE); see [`NOTICE`](NOTICE) for attribution.
