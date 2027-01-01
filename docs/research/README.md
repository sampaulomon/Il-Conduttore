# Harness research notes

Status: research evidence retrieved 2026-12-30 against the originating project snapshot
`dfd4595`. These notes do not change contracts and are not normative.

Research notes for the principal-independent research and model-development harness (#109).
Each note covers one research question (R01–R12) and records a decision, evidence, limitations and the plan changes it implies.
These notes do not change contracts; implementation work packages cite them as research evidence.
Retrieved 2026-12-30 against the originating project snapshot `dfd4595`.

Issue numbers (`#110`), work-package codes (`H01`, `R01`) and the snapshot commit are
identifiers from the originating project's private tracker at the time of the research.
They are kept for traceability only; they do not link into this repository, and issue or
board references from that tracker may not resolve publicly.

## Index

| Note | Issue | Work package | Verdict |
|---|---|---|---|
| [`component_reuse_research.md`](component_reuse_research.md) | #110 | H01 — component reuse audit | Extract a small mechanical core, not the existing pipeline. |
| [`model_selection_research.md`](model_selection_research.md) | #145 | H17 — model discovery and qualification | Select by role and capability, but qualify against the principal's actual task, data and operating constraints. |
| [`data_representation_research.md`](data_representation_research.md) | #146 | H15, H23, H28, H37 — data representation and modulation | Make representation an independently versioned experimental variable, but do not select a universal winning representation. |
| [`synthetic_data_research.md`](synthetic_data_research.md) | #147 | H35 — govern synthetic training data (H14, H15, H23) | [INFERENCE] Adopt synthetic data as a governed derivative, never as independent evidence. |
| [`duplicate_detection_research.md`](duplicate_detection_research.md) | #148 | H16, H36 — data quality and contamination controls | Adopt layered detection, with separate policies for identity, similarity, ancestry and prohibited overlap. |
| [`behavioural_fingerprinting_research.md`](behavioural_fingerprinting_research.md) | #149 | H24, H25, H26 — fingerprints and promotion gates | Adopt behavioural fingerprints as versioned statistical measurements, not cryptographic identities. |
| [`compute_economics_research.md`](compute_economics_research.md) | #150 | H39 — compute economics (H20, H21) | No permitted host can presently be identified as the cheapest for any workload. High confidence in this negative finding; insufficient evidence for a performance or cost ranking. |
| [`retrieval_vs_adaptation_research.md`](retrieval_vs_adaptation_research.md) | #151 | H40 — adaptation decision framework (H23) | Adopt the capability-gap hypothesis, with an important qualification: classify the gap to choose the first experiment, not to predetermine its winner. |
| [`cross_principal_transfer_research.md`](cross_principal_transfer_research.md) | #152 | H30, H43 — cross-principal learning and transfer | Accept the hypothesis with one important distinction: a finding remains principal-scoped until independently replicated, but an authorised, generalised proposal may leave the originating principal earlier for the purpose of testing it. |
| [`framework_evaluation_research.md`](framework_evaluation_research.md) | #111 | H02 — framework evaluation (H04, H07, H08) | Retain the existing domain contracts; selectively adopt infrastructure behind adapters. High confidence in the architectural boundary, moderate confidence in the individual infrastructure choices. |
| [`judge_reliability_research.md`](judge_reliability_research.md) | #153 | H41 — evaluator and judge calibration (H24, H25) | A model judge is a measurement instrument, not ground truth. Grant no current judge independent decision authority in Il-Divino. |
| [`principal_isolation_research.md`](principal_isolation_research.md) | #154 | H42 — principal isolation (H06) | [INFERENCE] Accept the hypothesis in #154, with one material qualification: share the control plane, keep protected data principal-owned behind a scoped access broker, and treat execution as a separate enforcement boundary. |

## Review

| Note | Issue | Summary |
|---|---|---|
| [`synthesis_research.md`](synthesis_research.md) | #155 | R13 — Cross-workstream synthesis and proposed revisions to the shared harness plan |
| [`adversarial_review_research.md`](adversarial_review_research.md) | #156 | R14 — Adversarial review of the shared research, model-development and training harness |

## Non-functional analyses

| Note | Scope | Summary |
|---|---|---|
| [`runtime_performance_research.md`](runtime_performance_research.md) | Runtime performance — Python control plane versus Rust rewrite | Do not rewrite in Rust for performance; fix the O(n²) ledger append and duplicate-detection paths first. |
