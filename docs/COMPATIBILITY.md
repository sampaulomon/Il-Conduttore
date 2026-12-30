# Compatibility and Release Policy

This document defines how versions, compatibility, controlled adoption, rollback,
capabilities, and continuous improvements are managed in the harness.

## Independently versioned components

Harness releases carry independent versions for the components they ship:

| Component key | Meaning |
| --- | --- |
| `harness` | Harness control/execution code |
| `principals.<principal_id>` | Principal runtime/adapter |
| `schemas.<name>` | Persisted record schemas |
| `recipes.<name>` | Reusable workflow recipes |
| `adapters.<name>` | External workflow or tool adapters |
| `benchmarks.<name>` | Evaluation benchmark definitions |

Every version is `major.minor[.patch]`. Compatibility comparison follows semantic
versioning:

- a **major** change (`major` increased) is breaking;
- a removed or changed component is breaking;
- a **minor** increase for an existing component is compatible;
- a **patch** increase is compatible;
- a newly added component is compatible.

Releases are stored as shared `releases` records with a deterministic component
digest and declared deployment `conditions` (for example platform and environment
keys). A new release may point at the release it supersedes.

## Registered principals and release verification

Principals register their version, component versions, and deployment environment.
`release.verify_release(store, release_id)` evaluates a release across all
registered principals and reports:

- component changes and breaking changes relative to the superseded release;
- recorded migrations that move between the two releases;
- per-principal `adoptable` status and `issues`.

A principal is adoptable only when its components are compatible, its environment
matches the release conditions, it has active authorization, and every breaking
component change is covered by a recorded migration for that principal. Decisions
are derived from recorded state; verification is repeatable and does not mutate
deployment state.

## Controlled adoption

Adoption is an explicit, attributable action:

1. `record_verification` records independent verification of a release with
   evidence references.
2. `adopt_release` requires that verification, fresh eligibility, active
   authorization, an approver, evidence references, an effective deployment id,
   and a monitoring description.
3. The previous active deployment is retained as the default rollback target.

Adoption, suspension, and rollback are append-only records and ledger events.
Reversal never deletes the prior decision: `current_deployment`,
`recompute_eligibility`, and stored history all remain explainable.

## Re-verification and rollback triggers

Eligibility is recomputed from recorded changes, not cached. The following reasons
make a principal ineligible and require re-verification or rollback:

- `authorization_withdrawn` — authorization was explicitly withdrawn;
- `no_deployment` — nothing is deployed yet;
- `adoption_suspended` — adoption is suspended pending re-verification;
- `evidence_withdrawn` — supporting evidence was withdrawn;
- `contradictory_finding:<id>` — a recorded finding contradicts the deployment;
- `environment_changed:<key>` — the effective environment changed;
- `dependency_change:<component>` — a dependency changed incompatibly.

`suspend_adoption` pauses an active deployment without discarding it. Rollback
requires an explicit trigger (`contradictory_finding`, `authorization_withdrawal`,
`dependency_change`, `environment_change`, `manual`), approver, evidence, and
reason, and records the restored release.

## Migration policy

Breaking changes require a `migrations` record scoped to the principal, source
release, target release, and affected component, with explicit steps, approval,
and evidence. Migration steps are rehearsable before adoption; a breaking change
without a completed migration remains non-adoptable for that principal. Migrations
are stored as immutable records so each release decision remains auditable.

## Continuous improvement compatibility scope

Improvements are proposed against an originating finding and a compatibility
scope containing component constraints and optional environment constraints. A
constraint is one or more `>=`, `<=`, `<`, `>`, or exact version clauses, or `*`.
`check_improvement_compatibility` reports principal exclusions, missing or
incompatible components, environment mismatches, and inactive authorization.

An improvement must be qualified, released into an existing release, and adopted
by a principal with a target-local result, monitoring, and rollback target. Cross-
principal adoption is recorded in the shared `improvement_adoptions` registry, so
discovery, qualification, release, adoption, regression, withdrawal, and rollback
form one traceable chain.

## Module references

- `src/il_conduttore/release.py` — release verification, adoption, rollback,
  and continuous improvement registry.
- `src/il_conduttore/migration.py` — workflow stage migration and baseline
  regression verification; see `docs/MIGRATION.md`.
- `src/il_conduttore/capability.py` — versioned capabilities, links, changes,
  and deprecation chains.
