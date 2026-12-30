# R10 — Framework selection and validation of the research basis

Issue: #111 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope:** H02, selection of replaceable infrastructure for the principal-independent research and model-development harness, including comparison with the existing Il-Divino implementation and validation of #109’s research basis.

**Evidence status:** Primary-source documentation, upstream licence information, release records and repository source retrieved. PyTorch licence verification is incomplete. The purported design-review bibliography is absent from the fetched parent issue. No integration experiments were run.

## Verdict

**Retain the existing domain contracts; selectively adopt infrastructure behind adapters. High confidence in the architectural boundary, moderate confidence in the individual infrastructure choices.**

[INFERENCE] Build the missing principal, experiment, evidence, identity and execution contracts. Preserve JSON Schema, portable records, deterministic manifests and the append-only ledger. Adopt Parquet as an optional interchange format and SQLite as a replaceable local index. Adapt Arrow, DuckDB, fsspec and the existing Hugging Face training stack where justified. Keep MLflow and DVC optional; do not introduce an orchestration service or mandatory tracking server.

The evidence does **not** establish that these integrations improve performance, guarantee recovery, satisfy isolation requirements, or support the exact target models. Those properties require bounded validation.

**The bibliography requirement is blocked by a missing source, not a failed literature review.** The fetched parent issue #109 contains no external bibliography URLs and has no comments supplying them. Its references are repository documents and #88. It is impossible to truthfully identify which claims an absent bibliography supports or contradicts.

## Findings

### What the existing implementation already establishes

The correct comparator is the working implementation, not a hypothetical greenfield harness.

| Existing capability | Evidence at `dfd4595` | Consequence [INFERENCE] |
|---|---|---|
| Small Python runtime | `pyproject.toml:1-19` declares Python ≥3.12, Apache-2.0 and nine runtime dependencies | Keep heavyweight research infrastructure out of core installation. |
| Validated, portable records | `src/ildivino/schemas.py:1-7,23-37`; `docs/CONVENTIONS.md:116-122` | Retain local JSON Schema validation and explicit schema versions. |
| Auditable correction history | `src/ildivino/ledger.py:1-10,127-161,199-203,325-358`; `docs/CONVENTIONS.md:225-231` | Preserve append-only events, supersession and regenerable projections. |
| Content identity | `src/ildivino/hashing.py:21-43` | Preserve full SHA-256 provenance; shortened deduplication keys are not provenance identifiers. |
| Data-use enforcement | `src/ildivino/licensing.py:17-27,42-43,69`; `docs/CONVENTIONS.md:31-47` | Separate package licensing from data-use eligibility and preserve principal-specific gates. |
| Model capability declarations | `src/ildivino/model_profiles.py:1-13,23-28` | Preserve explicit modality, tokenizer, limits, masking and evidence status rather than inferring capability from backend availability. |
| Deterministic training exports | `src/ildivino/train.py:19-20,94,210-211,1711-1763` | Keep contracted exports independent of the downstream trainer. |

There are also material gaps. `src/ildivino/paths.py:1-30` resolves a single repository root. `src/ildivino/ledger.py:74` describes an informational lock marker and single-line append operations; that is **not evidence** of transactional coordination across hosts or atomic commitment of events and artifacts. The existing `docs/schemas/ledger_event.json` has no required principal identifier.

[INFERENCE] Preserve the existing event semantics while changing namespace ownership and execution guarantees. Do not confuse preserving a contract with freezing its current implementation.

### Framework comparison and maintenance evidence

The following matrix addresses the capabilities requested by #111. Four additional evaluation/orchestration comparators test whether the proposed harness should instead be a thin configuration layer over an existing framework.

**Scoring [INFERENCE]:** `P` portability, `E` integration ease, `F` fit to required failure semantics, `R` ease of replacement and `X` independent export. Each runs from 0 (poor) through 1 (conditional) to 2 (good); `?` means insufficient evidence. Scores concern the proposed integration boundary, not general product quality. `F` is conservative: a successful API call is not proof of recoverable execution. Licence and maintenance are separately evidenced rather than collapsed into a misleading aggregate score.

Maintenance dates are upstream release dates, except fsspec’s package upload and W3C’s Recommendation date. All release dates below are in 2026 unless specified. Licence links identify upstream repositories whose licence files or metadata were fetched.

| Capability / candidate | Licence; maintenance evidence | P/E/F/R/X | Decision and rationale [INFERENCE] |
|---|---|---|---|
| Existing JSON Schema, JSONL, manifests, ledger | Apache-2.0 project; `pyproject.toml:1-19`, `src/ildivino/ledger.py:1-10` | 2/2/1/2/2 | **Adopt/retain** as compatibility baseline. Add missing principal and recovery contracts. |
| Experiment tracking — [MLflow](https://github.com/mlflow/mlflow) | Apache-2.0; [3.19.0, Dec 21](https://github.com/mlflow/mlflow/releases/tag/v3.19.0) | 1/1/?/2/1 | **Adapt**, optional projection. [Tracking and registry](https://mlflow.org/docs/latest/index.html) are useful; independent restoration of the complete domain history is unproven. |
| Data versioning — [DVC](https://github.com/treeverse/dvc) | Apache-2.0; [3.68.0, Dec 25](https://github.com/treeverse/dvc/releases/tag/3.68.0) | 1/1/1/1/1 | **Adapt**, optional transport/cache. [Remote storage and pointer files](https://doc.dvc.org/start) do not replace immutable harness manifests. |
| Dataset loading — [HF Datasets](https://github.com/huggingface/datasets) | Apache-2.0; [5.2.0, Nov 9](https://github.com/huggingface/datasets/releases/tag/5.2.0) | 2/2/1/2/2 | **Adapt** for training readers and multimodal loading. [Local formats and streaming](https://raw.githubusercontent.com/huggingface/datasets/main/README.md) are useful; streaming does not establish immutable inputs. |
| Columnar memory — [Arrow](https://github.com/apache/arrow) | Apache-2.0; [27.0.0, Dec 21](https://github.com/apache/arrow/releases/tag/apache-arrow-27.0.0) | 2/1/1/2/2 | **Adapt** for batched interchange where [columnar operations](https://arrow.apache.org/overview/) are beneficial; not a compulsory domain object. |
| Columnar files — [Parquet](https://github.com/apache/parquet-format) | Apache-2.0 metadata; [format 2.14.0, Sep 11](https://github.com/apache/parquet-format/releases/tag/apache-parquet-format-2.14.0) | 2/1/1/2/2 | **Adopt** as optional bulk export. [Cross-language storage](https://parquet.apache.org/docs/overview/) is valuable; require schema/manifest sidecars and round-trip checks. |
| Analytical queries — [DuckDB](https://github.com/duckdb/duckdb) | MIT; [2.0.1, Nov 20](https://github.com/duckdb/duckdb/releases/tag/v2.0.1) | 2/2/1/2/2 | **Adapt** for derived analysis. [JSON and Parquet readers/writers](https://raw.githubusercontent.com/duckdb/duckdb/main/README.md) allow file-based interchange without making database state canonical. |
| Local index — [SQLite](https://www.sqlite.org/) | [Public domain](https://www.sqlite.org/copyright.html); [3.55.0, Dec 7](https://www.sqlite.org/changes.html) | 2/2/1/2/2 | **Adopt** for disposable local indexes when needed. [Upstream explicitly limits the many-writer use case](https://www.sqlite.org/whentouse.html). |
| Storage interface — [fsspec](https://github.com/fsspec/filesystem_spec) | BSD-3-Clause; [2026.9.0, Sep 18](https://pypi.org/pypi/fsspec/json) | 2/1/?/2/2 | **Adapt** behind a narrow storage interface. [Uniform operations and optional filesystem dependencies](https://filesystem-spec.readthedocs.io/en/latest/) do not imply uniform durability or atomicity. |
| Tensor execution — [PyTorch](https://github.com/pytorch/pytorch) | Licence incomplete, API `NOASSERTION`; [2.16.0, Dec 17](https://github.com/pytorch/pytorch/releases/tag/v2.16.0) | 1/1/?/1/1 | **Adapt conditionally**, external execution environment only. [CPU/GPU tensor functionality](https://docs.pytorch.org/docs/2.16/index.html) is established; distribution clearance is not. |
| Model loading/training — [Transformers](https://github.com/huggingface/transformers) | Apache-2.0; [5.27.1, Dec 11](https://github.com/huggingface/transformers/releases/tag/v5.27.1) | 1/1/1/1/1 | **Adapt** via model profiles and versioned recipes. [Trainer and inference APIs](https://huggingface.co/docs/transformers/index) are not a capability-validation system. |
| Adapter training — [PEFT](https://github.com/huggingface/peft) | Apache-2.0; [0.22.0, Nov 19](https://github.com/huggingface/peft/releases/tag/v0.22.0) | 1/1/1/1/1 | **Adapt** for supported methods. [Base-model wrapping](https://raw.githubusercontent.com/huggingface/peft/main/README.md) requires preserving exact base revision, configuration and targets. |
| Objective-specific trainers — [TRL](https://github.com/huggingface/trl) | Apache-2.0; [1.21.0, Dec 29](https://github.com/huggingface/trl/releases/tag/v1.21.0) | 1/1/1/1/1 | **Adapt** selectively. [SFT, DPO and other trainers](https://huggingface.co/docs/trl/index) implement objectives, not the programme’s supervision or acceptance policy. |
| Inference serving — [vLLM](https://github.com/vllm-project/vllm) | Apache-2.0; [0.36.0, Dec 25](https://github.com/vllm-project/vllm/releases/tag/v0.36.0) | 1/0/?/1/1 | **Reject** as mandatory infrastructure. [Serving capability](https://raw.githubusercontent.com/vllm-project/vllm/main/README.md) does not establish an authorised deployment or workload need. |
| Native inference — [llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT; [1.2.0, Dec 16](https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0) | 1/0/?/1/1 | **Reject** for current execution. [GGUF examples](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/README.md) do not establish target conversion or fidelity. |
| Apple-oriented execution — [MLX](https://github.com/ml-explore/mlx) | MIT; [0.33.0, Dec 18](https://github.com/ml-explore/mlx/releases/tag/v0.33.0) | 0/0/0/1/1 | **Reject** for this project’s local execution, regardless of [technical features](https://ml-explore.github.io/mlx/build/html/index.html); prohibited by compute policy. |
| Provenance interchange — [PROV-DM](https://www.w3.org/TR/prov-dm/), [PROV-O](https://www.w3.org/TR/prov-o/) | W3C Recommendations, 2013-04-30; [document terms](https://www.w3.org/copyright/document-license-2023/) | 2/1/1/2/2 | **Adapt** as an export vocabulary, not the internal event or authorisation model. |
| Standard LM tasks — [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) | MIT; [0.4.13, Aug 31](https://github.com/EleutherAI/lm-evaluation-harness/releases/tag/v0.4.13) | 1/1/1/2/1 | **Adapt** for applicable benchmarks through [plugins and task definitions](https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/README.md), not all programme evaluations. |
| LLM/agent evaluations — [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) | MIT; [0.3.298, Dec 16](https://github.com/UKGovernmentBEIS/inspect_ai/releases/tag/0.3.298) | 1/1/1/2/1 | **Adapt** where its [dataset–solver–scorer structure](https://inspect.aisi.org.uk/) fits. Sandbox support does not establish principal isolation. |
| Asset orchestration — [Dagster](https://github.com/dagster-io/dagster) | Apache-2.0; [1.13.35, Dec 18](https://github.com/dagster-io/dagster/releases/tag/1.13.35) | 1/0/?/1/1 | **Reject** as initial control plane. [Declarative assets and lineage](https://dagster.io/docs) overlap missing capabilities, but no demonstrated requirement warrants the added integration. |
| Holistic evaluation — [HELM](https://github.com/stanford-crfm/helm) | Apache-2.0; [0.5.16, Apr 30](https://github.com/stanford-crfm/helm/releases/tag/v0.5.16) | 1/1/?/1/1 | **Adapt** its [multi-metric evaluation approach](https://crfm.stanford.edu/helm/); reject its benchmark definitions as universal programme objectives. |
| Principal, evidence, experiment and policy contracts | Existing Apache-2.0 code; #109 invariants | 2/1/1/2/2 | **Build** the missing semantics, not another tensor engine, database, tracker or general-purpose scheduler. |

Maintenance evidence demonstrates recent publication, **not** a support guarantee. fsspec’s GitHub Releases endpoint returned 404; its PyPI wheel upload and repository push on December 10 provide alternative evidence. DVC’s original repository redirects to `treeverse/dvc`. The PyTorch licence response supplied only a partial text; assigning a standard SPDX licence from memory would be unjustified. The Parquet format repository’s licence metadata is not a licence audit of every reader/writer implementation.

### Research-basis audit and counterevidence

The H02 issue refers to a design-review bibliography in #109. The fetched parent instead references `docs/STANDARDS.md`, `docs/CONVENTIONS.md`, `AGENTS.md`, `docs/release_recommendation.md`, `docs/audits/` and #88. No separate harness bibliography was located in the supplied repository search. The uncommitted working-tree search also found no `docs/harness` directory.

Consequently, the following is a **substitute claim audit**, not a reconstruction of missing citations.

| Claim or potential design inference | What the retrieved primary evidence actually supports |
|---|---|
| A provenance standard can replace the ledger. | **Unsupported.** [PROV-DM](https://www.w3.org/TR/prov-dm/) models provenance; [PROV-O](https://www.w3.org/TR/prov-o/) specifies its OWL representation. Neither retrieved source establishes append-only corrections, crash recovery, access control or licence enforcement. |
| Data versioning establishes content identity and reproducibility. | **Overbroad.** [DVC’s quick start](https://doc.dvc.org/start) demonstrates MD5-based pointers and remotes. It does not establish the harness’s SHA-256 provenance, immutable upstream references or policy-compliant reuse. |
| A uniform filesystem API makes storage semantics interchangeable. | **Unsupported.** [fsspec](https://filesystem-spec.readthedocs.io/en/latest/) establishes interface uniformity and optional implementations, not equivalent consistency or atomic publication. |
| A local embedded database is suitable for every deployment. | **Contradicted for high writer concurrency.** [SQLite’s own guidance](https://www.sqlite.org/whentouse.html) recommends client/server alternatives for many concurrent writers. |
| A supported model family implies correct training and quantisation. | **Contradicted as a blanket assumption.** [Transformers 5.27.1](https://github.com/huggingface/transformers/releases/tag/v5.27.1) documents Inkling 2 quantisation fixes and a Trainer gradient-accumulation correction. `docs/training.md:219-235` additionally records a resolver conflict between the existing Unsloth recipe and required Transformers version. |
| Standard evaluation frameworks eliminate benchmark risks. | **Contradicted as a blanket assumption.** [lm-evaluation-harness 0.4.13](https://github.com/EleutherAI/lm-evaluation-harness/releases/tag/v0.4.13) reports few-shot leakage, filtering and standard-error fixes; [HELM 0.5.16](https://github.com/stanford-crfm/helm/releases/tag/v0.5.16) reports a judge change following provider deprecation. |
| Existing orchestration frameworks cannot express research workflows. | **Unsupported.** [Dagster](https://dagster.io/docs) provides declarative assets and lineage; [Inspect](https://inspect.aisi.org.uk/) composes evaluation tasks. Rejection as a universal control plane is a scope decision, not evidence of incapability. |
| Columnar formats necessarily improve this workload. | **Unverified.** [Arrow](https://arrow.apache.org/overview/) explains vectorisation; [Parquet](https://parquet.apache.org/docs/overview/) describes bulk storage. Neither measures the repository’s nested records, images or access patterns. |

`research/scraping_compliance_research.md:21,130` already cites PROV-DM and PROV-O. Their retrieved specifications substantiate the provenance-modelling use, not stronger operational guarantees.

## Decision / recommendation

[INFERENCE] Establish four replaceable layers:

1. **Authoritative contracts:** versioned schemas, principal-scoped identifiers, immutable experiment specifications, event history, artifact digests, evidence statuses and policy decisions. No framework-native object is mandatory for reading these records.
2. **Storage and computation:** portable JSON/JSONL and content-addressed files first; optional Parquet, Arrow, SQLite and DuckDB. Indexes and analytical tables must be reproducible from authoritative artifacts.
3. **Execution adapters:** explicit capability negotiation for dataset readers, trainers, inference providers and evaluators. Record exact resolved packages, model revisions, templates, seeds, supported settings, hardware and output hashes. Unsupported measurements remain unavailable, never zero.
4. **External projections:** tracking, data transport, dashboards and provenance interchange. An unavailable projection must not invalidate a successfully committed authoritative record; an unsuccessful execution must never become a successful run merely because a tracker accepted an event.

[INFERENCE] Define completion as a validated manifest referencing complete artifacts and mandatory metering, followed by an accepted completion event. Interrupted attempts remain distinguishable from completed work. Reuse requires matching input, implementation, environment and policy identities as applicable—not just a tracker run ID or cached file path.

## Plan changes

### H02 — Evaluate existing frameworks and validate the research basis

Add:

> Maintain the capability register above, with upstream licence evidence, release date, supported interface, independent export path, failure assumptions and replacement conditions. Mandatory dependencies require demonstrated need. Recover the original design-review bibliography or correct the parent issue’s reference; retain a claim-to-source ledger including contrary evidence.

### H04 — Define harness architecture, contracts and ownership

Add:

> The authoritative representation is harness-owned and independently readable. Framework adapters consume and produce versioned records through explicit capabilities. No tracking server, workflow platform, database, trainer or model registry is required to reconstruct programme history.

### H07 — Implement artifact identity, provenance and fingerprinting

Add:

> Preserve full content digests, immutable manifests and correction history. Treat storage pointers, backend fingerprints, abbreviated deduplication keys and PROV exports as secondary representations. Specify publication and recovery semantics per storage backend.

### H08 — Implement pipeline and experiment foundations

Add:

> Persist experiment specifications before execution. Distinguish attempted, interrupted, failed, completed and reused stages. Validate required artifacts and metering before completion; make external tracking a rebuildable projection.

These are [INFERENCE] recommendations against the dependency structure in #109, not assertions about unexamined child-issue wording.

## Cross-workstream

- **R01/H01:** Extract existing contracts and gates before introducing optional dependencies.
- **H03:** Establish the current JSONL/manifest baseline before claiming columnar or database improvements.
- **R07/R08:** A framework release is not proof of an executable authorised training recipe. Resolve the documented package conflict under the actual Colab environment.
- **R11:** Preserve evaluator versions, judge substitutions, prompts and statistical procedures independently of evaluation-framework defaults.
- **R12:** Storage interfaces, tracker namespaces and evaluation sandboxes are not evidence of cross-principal isolation.
- **R13/R14:** Challenge whether the proposed build boundary is wider than necessary, particularly for execution orchestration.

## Limitations and replication status

No experimental result is reported. No models were downloaded or run, no training or benchmarking performed, and no repository or issue mutations made.

**Named follow-up — H02 bibliography recovery.** Obtain the original design-review document or owner-supplied citation list. Map each source to its exact claim, tested population, workload, limitations and contrary primary literature. The substitute audit above cannot discharge that obligation.

**Named follow-up — H02 licence closure.** Retrieve the complete PyTorch licence at the selected distribution revision, the Parquet format licence text and applicable W3C software terms before bundling upstream components. Audit transitive and binary distribution terms separately from project licences.

**Named follow-up — H03/H08 adapter round-trip and interruption study [INFERENCE], not run.**

- **Hypothesis:** Optional infrastructure preserves the authoritative record and execution semantics across two materially different principals.
- **Design:** On an authorised Colab T4/L4 session, use small deterministic, non-sensitive fixtures representing multimodal design records and a second, non-design programme. Compare existing JSONL/manifest handling with Parquet/Arrow, SQLite/DuckDB projections and optional tracking. Interrupt before artifact publication, after publication and before completion recording; retry and rebuild projections.
- **Measures:** Required-field preservation, digest equality, correction-history reconstruction, duplicate completed operations, lost artifacts, missing metering, cross-principal leakage, elapsed time and peak memory.
- **Pass/fail:** Zero unaccounted record changes, false completions, duplicate committed operations, missing mandatory measurements or cross-principal reads. All projections rebuild without their original services. Performance determines whether optional acceleration is warranted, not whether correctness exceptions are acceptable.

**Named follow-up — authorised training compatibility [INFERENCE], not run.** Compare the existing two-install Colab recipe with a fully resolved, recorded compatible environment using the smallest valid supported fixture. Pass only if the selected model loads, objective and masking are verified, trainable targets match the declared profile, output artifacts reload, and validated compliant evidence is returned. Follow `AGENTS.md`’s Unsloth-on-Colab T4/L4 restriction; use ProxyCLIAPI only for permitted generation or judge work.

## Acceptance criteria

| #111 checkbox | Status | Evidence |
|---|---|---|
| An adopt / adapt / build / reject decision per capability with cited primary sources. | **Met for architectural selection; conditional for distribution.** | All named candidates assessed, with the existing implementation and four additional comparators. PyTorch distribution approval remains unresolved. |
| No framework becomes the authoritative domain model. | **Met in the recommendation.** | Explicit ownership, portable records, replaceable adapters and rebuildable projections. Runtime enforcement is not demonstrated. |
| Verification command or evidence recorded here; affected docs updated. | **Partially met.** | Retrieved evidence and proposed changes are recorded in this note. Read-only assignment prevents publication, indexing and confirmation of documentation updates. |

The separate scope requirement to verify the parent bibliography is **not met** because the bibliography was not present. H02 should remain open for evidence and documentation closure.

## Sources

All sources linked inline in the framework matrix and claim audit were fetched on the stated retrieval date, except where explicitly qualified. The following groups identify their ownership and evidentiary purpose.

- #111 and #109 — fetched; scope, acceptance, invariants, dependencies and absence of external bibliography entries.
- `dfd4595`: `pyproject.toml`, `AGENTS.md`, `docs/STANDARDS.md` §5, `docs/CONVENTIONS.md`, `docs/training.md`, `docs/audits/training_backends.md`, `docs/schemas/ledger_event.json`, `src/ildivino/{ledger,hashing,licensing,schemas,paths,model_profiles,train}.py` — fetched repository evidence; implementation and compute-policy baseline.
- [MLflow](https://mlflow.org/docs/latest/index.html), [DVC](https://doc.dvc.org/start), [Datasets](https://raw.githubusercontent.com/huggingface/datasets/main/README.md), [Arrow](https://arrow.apache.org/overview/), [Parquet](https://parquet.apache.org/docs/overview/), [DuckDB](https://raw.githubusercontent.com/duckdb/duckdb/main/README.md), [SQLite](https://www.sqlite.org/whentouse.html), [fsspec](https://filesystem-spec.readthedocs.io/en/latest/) — fetched; data, tracking and storage scope.
- [PyTorch](https://docs.pytorch.org/docs/2.16/index.html), [Transformers](https://huggingface.co/docs/transformers/index), [PEFT](https://raw.githubusercontent.com/huggingface/peft/main/README.md), [TRL](https://huggingface.co/docs/trl/index), [vLLM](https://docs.vllm.ai/en/latest/), [llama.cpp](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/README.md), [MLX](https://ml-explore.github.io/mlx/build/html/index.html) — fetched; execution capabilities, not model-specific compatibility.
- [PROV-DM](https://www.w3.org/TR/prov-dm/), [PROV-O](https://www.w3.org/TR/prov-o/), [W3C document licence](https://www.w3.org/copyright/document-license-2023/) — fetched; provenance interchange and document terms. [W3C software licence](https://www.w3.org/copyright/software-license/) — **[UNVERIFIED]**, separate retrieval timed out.
- [lm-evaluation-harness](https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/README.md), [Inspect AI](https://inspect.aisi.org.uk/), [Dagster](https://dagster.io/docs), [HELM](https://crfm.stanford.edu/helm/) — fetched; counterexamples to blanket claims that evaluation and orchestration must be built from scratch.
- Upstream licence repositories and dated release links are individually recorded in the matrix. PyTorch’s full raw licence retrieval returned HTTP 429; partial API evidence only.

## Implications for Il-Divino

| Finding | Consumer | Status |
|---|---|---|
| Portable contracts, provenance and licensing gates already exist | H01/H04 | Implemented for the existing principal; generalisation deferred |
| Principal-scoped identity and recoverable execution require explicit ownership | H04/H07/H08 | Deferred |
| Optional columnar storage and local indexes have plausible integration paths | H02/H03 | Deferred; performance not statically checkable |
| Existing training dependencies have documented compatibility risks | H02/H03 | Recipe implemented; execution compatibility not statically checkable |
| Tracking, orchestration and evaluation frameworks should remain replaceable | H04/H08 | Deferred |
| Original design-review bibliography is missing | H02 | Deferred pending source recovery |
| Compliant execution evidence cannot be inferred from upstream releases | H03 | Not statically checkable |

## Deliberate non-claims

- No framework is demonstrated to outperform the existing implementation.
- No release date establishes long-term maintenance, security or compatibility.
- No upstream code licence grants permission to train on particular datasets or redistribute particular weights.
- No storage abstraction establishes atomicity, isolation or exactly-once execution by itself.
- No model backend, trainer, evaluation framework or standard benchmark is universally appropriate.
- No absent bibliography has been reconstructed or represented as verified.
- No non-compliant local execution evidence counts toward a gate.

## Retrieval requests

- Original design-review bibliography referenced by #111: obtain the exact source document or citation list from the owner of the private upstream repository
- https://api.github.com/repos/pytorch/pytorch/contents/LICENSE?ref=v2.16.0 — complete licence text for the evaluated PyTorch release.
- https://raw.githubusercontent.com/apache/parquet-format/apache-parquet-format-2.14.0/LICENSE — release-specific format licence.
- https://www.w3.org/copyright/software-license/ — applicable software-component licence.
- the private upstream repository — reconcile the proposed authoritative boundary with the complete H04 specification.
- the private upstream repository and the private upstream repository — reconcile proposed provenance and execution requirements with H07/H08.
