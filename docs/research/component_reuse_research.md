# R01 — Reusable component and dependency audit
Issue: #110 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope:** Python package, training drivers, operational scripts, record schemas, declared and observed dependencies, and the data, ledger and documentation boundaries visible through their consumers.  
**Evidence status:** Pinned-source static audit. All individually enumerated Python modules, schemas and declared dependencies are classified below. The complete data/document inventory, transitive dependency closure and runtime compatibility remain unverified.

## Verdict

**Extract a small mechanical core, not the existing pipeline.** Confidence: high in the ownership boundary; moderate in individual extraction costs and compatibility; insufficient evidence to certify H01 complete.

The strongest extraction candidates are content hashing and JSONL primitives. Ledger mechanics, schema resolution, provenance, export guards, research validation and statistical functions are promising, but their present implementations mix reusable mechanisms with repository locations, fixed vocabularies or principal policy. Browser rendering, provider access and training drivers belong behind optional execution interfaces. HTML interpretation, aesthetic judgement, supervision semantics and release objectives belong to Il-Divino.

Three findings materially change the plan:

1. **The inventory count needs reconciliation.** #110 reports 31 source modules; the supplied pinned-source inventory enumerates **32 distinct filenames**, including both package entry files. This report classifies all 32 rather than dropping one to match the headline.
2. **The declared runtime is neither complete nor a good shared-runtime boundary.** `model_profiles.py` imports two development-group packages and an undeclared package; `schemas.py` directly imports an undeclared transitive dependency. Conversely, browser and HTML dependencies are declared unconditionally (`pyproject.toml:9–27`; `src/ildivino/model_profiles.py:47–136`; `src/ildivino/schemas.py:17–19`).
3. **Replacing `paths.py` alone cannot establish isolation.** Research validation and multiple execution drivers construct their own repository roots. The existing schema registry is also a global, cached, fixed catalogue (`research_registry.py:16–21`; `schemas.py:23–57`; `training/host_preflight.py:32–60`).

The evidence cannot establish exhaustive runtime dependency closure, whether `lxml` is indirectly required, preservation of historical output semantics after extraction, or compatibility with a second principal.

## Findings

### Classification and evidence conventions

All dispositions and proposed owners below are **[INFERENCE]** based on the cited implementation. `E` = extract existing mechanics; `G` = generalise before extraction; `W` = wrap behind a contract; `P` = principal-owned; `R` = retain in its existing role; `X` = replace; `T` = retire from supported execution.

Owners: **C** shared control/core; **A** optional execution adapter; **I** Il-Divino; **D** development/build tooling. A split disposition identifies separate responsibilities, not permission to move an entire module.

Source paths in the first table are relative to `src/ildivino/`. Dependencies include observed external imports and identifiable internal contracts. Resource and failure descriptions distinguish visible controls from proposed safeguards; they are not measured performance results.

### Source extraction matrix

| Source | Disposition → owner | Dependencies, consumers, coupling and compatibility boundary |
|---|---|---|
| `__init__.py:1,14–15` | R → I | Design package identity and schema/rubric versions. Shared package needs independent versioning. |
| `__main__.py:1–3` | R → I | Delegates to CLI; preserve existing invocation during migration. |
| `cli.py:28–32,65–81` | P → I | Fixed stage imports and design description. Principal composition root, not shared plugin discovery. |
| `paths.py:11–65` | X → C/I | Global repository, writable roots, designer manifest and stage indexes. Replace with explicitly scoped stores; outside-root paths currently survive `repo_relative`. |
| `hashing.py:14–41` | E → C | Standard-library byte/text/file/JSON digests and content keys. Preserve serialization and chunked-file semantics; file I/O failures must remain visible. |
| `jsonl.py:17–75` | E → C | Append/read/iterate/index primitives and `JsonlError`. Preserve line escaping and malformed-record behaviour; indexing and streaming have different memory requirements. |
| `ids.py:19–58` | G → C | ULID, prefixes, derived IDs and dataset versions. Preserve historical IDs; separate entity namespace and naming policy from `webui` examples. |
| `ledger.py:26–325` | G → C | IDs, event vocabulary, lock, Git identity, append, effective events, dataset/run projections and verification. Preserve correction semantics; parameterise storage and event types. Lock presence does not establish distributed safety. |
| `schemas.py:17–85` | G → C | `jsonschema`, `referencing`, paths and cached catalogue. Preserve offline Draft 2020-12 resolution, unknown-key failure and validation errors; isolate catalogues and caches. |
| `licensing.py:32–72` | G → C/I | Trainability checks, share-alike/noncommercial markers and `LicenseError`. Share enforcement; principal supplies reviewed eligibility policy. |
| `holdout.py:21–35,105–188` | G → C/I | Designer/calibration manifests, digest extraction, forbidden sets and export errors. Share exclusion enforcement; inject protected sets and record digest adapters. |
| `sources.py:20–88` | G → C/I | YAML, revision/review checks, trainability and consistency errors. Generalise source envelope; catalogues and source-specific review remain principal-owned. |
| `collect.py:36–109,348–458,1129` | W → A/I | HTTPX, Hub, robots/opt-outs, media mappings and response-size error. Share bounded retrieval adapters; keep page globs, font/CSS handling and collection policy outside core. |
| `assets.py:31–54,113–196,480–491` | P → I | Beautiful Soup, HTML/CSS references and offline staging for signals/rendering. Preserve local-reference and missing-asset behaviour; filesystem-heavy. |
| `render.py:1–3,48–105,340` | W → A/I | Playwright browser, staged HTML, CSP, JavaScript policy, time/request/byte/pixel limits. Optional isolated execution; preserve resource rejection and render status. |
| `signals.py:1–8,35–73` | P → I | Beautiful Soup, Playwright, CSS, motion, accessibility and design conventions. Static and browser evidence have different costs; preserve extractor versions and skip/force semantics. |
| `annotate.py:4,32–65,82` | W/P → A/I | HTTPX judge transport, bounded attempts/backoff/timeouts and `JudgeError`; aesthetic rubric, axes, signal context and audit thresholds stay I. |
| `annotation_quality.py:20–91,327–703` | G/P → C/I | Audit selection and agreement mechanics versus aesthetic anchors, axes, compatibility rules and reference adjudication. Preserve sampling identity and distinguish invalid evidence from disagreement. |
| `build.py:5,27–46,122` | G/P → C/I | Pillow, Beautiful Soup, interim indexes, deterministic splitting and family thresholds. Extract grouping/split orchestration; image/text similarity policy, viewport and `DesignSample` assembly stay I. |
| `curated.py:30–85,436–708` | P → I | HTML exports, design-score policy, rubric checks and explicit empty/uncurated/holdout errors. Consume shared guards; do not universalise the selection threshold. |
| `generation_supervision.py:28–40,80,111,228–258` | P → I | Beautiful Soup, JSON Schema, holdout, HTML prompts, facets and token estimates. Preserve projection versions, exclusions and budget failure; estimation is not tokenizer equivalence. |
| `preference_supervision.py:29–101,1380,1806,1895–1908` | G/P → C/I | Extract format projection where independent; comparable-design rules, source priority, prompt, rubric and rejection reasons stay I. Preserve pair provenance and validation status. |
| `revision_supervision.py:29–44,157–238` | P → I | Beautiful Soup/element, JSON Schema, HTML surgery, design hypotheses and validation status. Keep transformation families and collateral checks principal-owned. |
| `model_profiles.py:47–79,102–136` | G/W → C/A | JSON Schema, Jinja2, tokenizers, tiktoken. Share capability/budget contracts; wrap tokenizer/template implementations. Preserve unavailable-tokenizer, template, output and context failures. |
| `train.py:21,82–110,297–481,908–1618` | G/P → C/I | Holdout, profiles, manifest and format adaptation versus design samples, web-designer prompts, objective thresholds and provider defaults. Share export lineage; retain domain projections. |
| `bench.py:1–9,45–98,134–184,1543,1813–2136` | G/P → C/I | NumPy, Beautiful Soup, Playwright, annotate/signals. Extract bootstrap/ordinal agreement only after equivalence checks; HTML checks, requirement mapping, suite and calibration policy stay I. |
| `slop_bench.py:1–3,32–33,499–572` | P → I | Offline existing-signal evaluation and versioned design-rule concepts. Preserve report-only meaning; not a generic quality gate. |
| `pilot.py:1–3,45–48,130–144` | P → I | Fixed designer protocol, blinded artifacts, calibration quotas, seeds and agreement bars. Sensitive freeze/holdout material; never shared research state. |
| `readiness.py:7,41–103,188,618–977` | G/P → C/I | Manifest integrity and export assertion versus 5,000-record target, coverage floor and `design_sample` validity. Generalise check/result machinery, not thresholds. |
| `release.py:20–21,522–721` | G → C/I | Ledger verification and extracts, successful-status vocabulary and dataset version conventions. Share verification mechanics; principal authorises release and disclosure. |
| `research_registry.py:16–43,100,248–439` | G → C/I | JSON Schema, independent root, fixed research/training-map documents and reconciliation. Share claim/disposition validation; inject document parsers, locations and dispositions. |
| `pipeline.py:33–34,54–125,193–305,576,710` | X/P → C/I | Snapshot, holdout and readiness orchestration hardcode aesthetic rubric and `build_dataset(name="webui")`. Replace orchestration; retain current sequence as Il-Divino's declared recipe. |

The important counterexample to keyword-based extraction is `research_registry.py`: even without aesthetic keyword hits, its repository root and W01/W02 paths are hardwired. Conversely, a `webui` example alone does not invalidate ID generation (`ids.py:57–58`).

### Training and operational entry points

| Source | Disposition → owner | Dependencies, failure/resource and compatibility boundary |
|---|---|---|
| `training/backend_preflight.py:36–70,154–556` | G → A | Offline backend checks, cookbook pins, local policy, evidence locations and exit codes. Separate backend capabilities from organisational permission. |
| `training/host_preflight.py:32–75,144–594` | G → A/I | Host aliases, credentials, packages, sidecars, split/export checks and `sft_html`. Share environment diagnostics; inject dataset contract. |
| `training/colab_quant_matrix.py:36–45,65–75` | W → A/I | JSON Schema, torch, Transformers, PEFT; T4/L4 memory budget and unsupported-combination skips. Remove fixed design suite and dataset defaults from adapter. |
| `training/colab_unsloth_sft.py:35–79,233,282–295` | W → A | Pillow, datasets, torch, TRL, Unsloth. Preserve stack preflight, message boundaries and accelerator configuration as versioned execution requirements. |
| `training/mlx_lora_sft.py:31–61,354–393,1034` | T → historical I | MLX/MLX-LM, Hub, hashing, profiles and ledger; explicitly historical/non-compliant local driver. Retain provenance, not supported execution or shared dependencies. |
| `scripts/independent_evaluation.py:20–57,102–121` | G/P → C/I | Offline fixed-N/tie-adjusted power calculations versus designer suite, calibration exclusions, evidence and release blockers. Preserve assumptions with statistical functions. |
| `scripts/proxy_base_eval.py:38–60,664` | W/P → A/I | YAML, ProxyCLIAPI and `bench`; retries, concurrency, token cap and seeded HTML baseline. Share provider client, not E00 protocol. |
| `scripts/proxy_quant_pair.py:4–5,38–58` | W/P → A/I | YAML, paired provider requests, repeats, bootstrap and HTML/CSS scoring. Share request accounting; keep suite/scorer I. |
| `scripts/quantization_probe.py:32–47,82–125,162–191` | G → A/I | Imports profiles through `sys.path`; offline stack detection and evidence matrix include CSS and fixed dataset. Replace import-path manipulation with installed contracts. |
| `scripts/training_experiments.py:26–61,244,903` | G/P → C/I | JSON Schema and package imports; preregistration, matched flags, fixed data and `design_score`. Share comparison/evidence structure, not metric or experiment IDs. |
| `scripts/validate_quant_evidence.py:44–143,433–437` | G → C/A/I | JSON Schema, evidence levels, hardware/package requirements, sensitive-key detection and HTML parse rate. Separate evidence envelope, provider checks and domain metrics. |

An execution environment is a dependency even when no Python import represents it. Browser installation, proxy endpoints, credentials, Colab accelerators, model snapshots, writable storage and Git identity must be explicit capabilities, not assumptions of the core (`render.py:48–76`; `scripts/proxy_base_eval.py:45–58`; `training/host_preflight.py:51–58`; `ledger.py:91–127`).

### Schema ownership

The pinned inventory contains **19 schemas**, but `schemas.py:23–36` registers only **13**. Six contracts therefore require separate reconciliation; a missing literal schema-key reference does not prove a schema is unused.

Paths below are `docs/schemas/<name>.json`. Dependencies and consumers are based on required fields and observed schema-key references, not inferred successful validation.

| Schema(s) | Disposition → owner | Contract and consumers |
|---|---|---|
| `ledger_event` | G → C | Event identity, actor, payload and corrections; ledger, release, train. Add scoped identity without rewriting historical events. |
| `raw_record`, `source_entry` | G → C/I | Artifact provenance/local path and source licence/review; collect and sources. Replace ambient paths with scoped references. |
| `export_manifest` | G → C | Output/source/template digests, model profile, transformations and row mapping; train. Not in central catalogue. |
| `finding_registry` | G → C/I | Findings, reconciliation and dispositions; reconcile direct schema path in `research_registry.py:16–18`. |
| `model_capability_profile` | G → C/A | Tokenizer, template, modality, masking and precision capabilities; reconcile `model_profiles.py:47–79`. |
| `annotation_record`, `signal_record`, `render_record` | P → I | Rubric annotations, design signals and screenshot status; annotate/preference, signals, render/generation respectively. |
| `design_sample`, `curated_export_manifest` | P → I | Rendered design and selected HTML training rows; build, curated, readiness, train, generation and revision consumers. |
| `generation_supervision`, `preference_supervision`, `revision_supervision` | P → I | Objective projections, pair/manifest and design-hypothesis transformation evidence. All outside central catalogue; preference literal consumer unresolved. |
| `designer_pilot_candidates`, `designer_pilot_manifest`, `designer_pilot_prerequisites`, `designer_pilot_calibration_manifest`, `designer_pilot_calibration_responses` | P → I | Pilot roster, freezes, exclusions, sealed response slots and study prerequisites; pilot and schema registry. Restricted principal data. |

[INFERENCE] Keep historical contracts readable. Add versioned schema catalogue interfaces rather than forcing every existing record into one universal artifact schema.

### Data, ledger and documentation

| Pinned evidence | Disposition → owner | Consumer and boundary |
|---|---|---|
| `paths.py:18–24,39–46`; `sources.py:32–88` | P → I | Source catalogue, raw bytes, interim indexes, processed datasets, manifests and holdout registry. Principal data; shared storage API only. |
| `paths.py:26–29`; `ledger.py:127–325` | G → C; records P → I | Append-only events and derived dataset/run views. Preserve correction and verification semantics; no cross-principal default projection. |
| `paths.py:31–37`; `pilot.py:45–48` | P → I | Suites, results, preregistration and runs. Sealed manifests require access controls separate from ordinary reports. |
| `paths.py:13–16`; `annotation_quality.py:20–29`; `research_registry.py:16–21` | P → I | Rubrics, research, anchors, training maps and findings. Share validation machinery, never inherit the findings as general domain knowledge. |
| `pyproject.toml:1–7,29–37` | R → I | Existing project metadata, CLI and wheel target. New distribution needs independent identity and packaged schema resources. |

These are consumer-derived boundaries, not an exhaustive census of tracked data and documentation files.

### Dependency disposition

All declared constraints below are from `pyproject.toml:6–37`; import evidence is the pinned AST inventory cross-referenced to the source matrices.

| Dependency | Disposition → owner | Observed requirement |
|---|---|---|
| Python `>=3.12` | R → C/I initially | Existing compatibility floor; no evidence supports lowering it. |
| `jsonschema>=4.22` | R → C | Schema/registry/profile validation, supervision and experiment/evidence scripts. |
| `pyyaml>=6.0` | W → A/I | Sources and both proxy scripts; optional configuration reader. |
| `httpx>=0.27` | W → A | Collection and judge transport. |
| `numpy>=1.26` | W → A | Only `bench.py` in observed imports; statistical extra, not unconditional core. |
| `pillow>=10.3` | W → A/I | Build image operations and Colab Unsloth driver. |
| `beautifulsoup4>=4.12` | P → I | Assets, bench, build, signals, generation and revision HTML processing. |
| `lxml>=5.2` | R → I pending verification | No direct Python import. Parser selection remains unresolved; do not remove on import evidence alone. |
| `playwright>=1.46` | W → A | Render, signals and bench; browser environment separately required. |
| `huggingface-hub>=0.24` | W → A | Collect and historical MLX snapshot resolution. |
| `jinja2>=3.1.6`, `tokenizers>=0.23.3` | W → A | Both declared dev-only but imported by model profiles. Make runtime adapter requirements explicit. |
| `pytest>=8.2`, `ruff>=0.5` | R → D | Development tools, not shared runtime. |
| `hatchling` | R → D | Existing build backend, not an execution requirement. |
| `referencing` | R → C | Direct schema import (`schemas.py:18–19`) currently relying on transitive installation; declare directly. |
| `tiktoken` | W → A | Undeclared profile import. #109 reports CI failure. **Uncommitted working tree:** adds `>=0.14.0`; not part of this baseline. |
| `torch`, `transformers`, `peft` | W → A | Colab quantization stack; torch also used by Unsloth. Isolate from general installation. |
| `datasets`, `trl`, `unsloth` | W → A | Colab SFT stack; preserve backend-specific preflight. |
| `mlx`, `mlx_lm` | T → historical I | Historical local driver only in observed inventory; no supported shared installation. |

[INFERENCE] Runtime extras should follow capabilities, not the current directory layout. Lazy adapters must fail explicitly when selected without their dependencies; installing core alone must not import optional execution stacks.

## Decision / recommendation

[INFERENCE] Extract in this order:

1. Freeze historical fixtures and failure outcomes before moving code.
2. Establish scoped storage, identity and offline schema resolution; eliminate ambient repository-root dependencies.
3. Move hashing and JSONL mechanics, then generalise ledger, exclusion, licence and manifest enforcement.
4. Separate provider/browser/training adapters from principal recipes.
5. Move statistical functions only after preserving estimands, sampling units, seed handling and invalid-input behaviour.
6. Keep the existing design pipeline operational as the first principal. Require a materially different second programme to exercise the same interfaces before declaring them general.

Reject both wholesale package extraction and a universal `DesignSample` replacement containing optional fields for every anticipated domain. The former preserves hidden coupling; the latter conceals it in contracts.

## Plan changes

- **H01:** Adopt the matrices as the static baseline. Reconcile the 31/32 discrepancy, catalogue all tracked data/docs, resolve dynamic dependencies, and record consumer-level migration ownership before closure.
- **H02:** Evaluate frameworks against the actual seams: offline schemas, append/correction semantics, scoped artifacts, adapter installation and projection compatibility. Do not assume the nine declared runtime packages describe the effective environment.
- **H03:** Freeze representative valid and invalid records, hashes, event corrections, split membership, export rejection, tokenizer budgets and statistical outputs before extraction.
- **H04:** Define control-plane contracts, optional execution adapters and principal-owned data separately. Require core imports to exclude Il-Divino, browser, tokenizer and accelerator implementations.
- **H05/H06:** Replace global paths and independent roots with scoped capabilities, including schema caches, temporary staging, manifests, ledger projections and sealed pilot materials.
- **H07/H08:** Preserve historical digest, identifier, manifest and correction semantics; represent the current pipeline as a principal recipe rather than a default harness sequence.

These changes follow the dependency order and ownership goals in #109 and the architecture blocker in #113.

## Cross-workstream

- **R05/R06:** Split and digest mechanics may be shared; similarity thresholds, semantic equivalence and behavioural fingerprints require independent evidence.
- **R07/R08:** Backend capability is not permission to execute. Preserve historical MLX evidence without enabling that driver.
- **R10:** Framework selection must account for existing evidence contracts and effective dependencies, not manifest declarations alone.
- **R11:** Extract transport and agreement arithmetic separately from aesthetic validity, rubric axes and decision thresholds.
- **R12:** Ambient paths, cached registries, staged assets and ledger projections are isolation surfaces, not merely configuration details.

## Limitations and replication status

The retrieval agent inspected commit `dfd45957697c7bc6f46672b97d98e160596c43cf` using `git archive dfd4595 src/ildivino training scripts docs/schemas pyproject.toml`, `git show dfd4595:<path>`, Python AST import/symbol inventory and schema-key searches. No benchmark, training, quantization or model download was performed. The working tree differed in 21 files; none is treated as committed evidence.

**Named follow-up — inventory reconciliation:** enumerate tracked data, ledger, research, documentation, tests, environment files and non-Python entry points; resolve import aliases, parser strings, subprocess executables, package metadata and schema references. Static import absence is not proof of disuse.

**Named follow-up — H03 compatibility validation, not run:** On an authorised Colab T4/L4 environment, compare the pinned and extracted implementations over identical small, frozen fixtures. Hypothesis: extraction preserves deterministic record identity, correction projections, exclusion/licence decisions and error categories without loading unrelated adapters. Pass only with identical deterministic outputs and rejection decisions, zero protected-record leakage and no optional-backend imports during core-only operations. Separately preregister tolerances for numerical statistics; do not equate numerical reproducibility with byte determinism. No model execution is required for these fixture checks.

## Acceptance criteria

| Issue #110 checkbox | Status | Evidence |
|---|---|---|
| Every in-scope component has a source reference, dependencies, classification and recommended owner. | **Partially met** | All 32 enumerated package files, five training modules, six scripts, 19 schemas, declared dependencies and observed additional imports classified. Complete data/docs enumeration, indirect dependencies and exhaustive failure paths remain unverified. |
| Verification command or evidence recorded here; affected docs updated. | **Partially met** | Pinned retrieval method, source references and proposed H01–H08 changes recorded. Repository documentation and issue updates were not performed under the read-only assignment. |

## Sources

- Issue #110 — H01/R01 — fetched; scope, current-state claims and acceptance criteria.
- Issue #109 — shared harness plan — fetched; ownership, dependency order, CI failure, release status and architecture risks.
- Issue #111 — H02 — fetched; declared dependency baseline and framework-evaluation context.
- Issue #113 — H04 — fetched; architecture scope and blocking relationships.
- `dfd4595:src/ildivino/`, `dfd4595:training/`, `dfd4595:scripts/` — fetched through Git; module responsibilities, symbols, dependencies and coupling evidence cited inline.
- `dfd4595:docs/schemas/`, `dfd4595:pyproject.toml` — fetched through Git; schema requirements, consumers, runtime and development declarations.
- `dfd4595:docs/STANDARDS.md`, `dfd4595:AGENTS.md` — [UNVERIFIED] in the supplied evidence; documentation and compute requirements were supplied by the orchestrator.

## Implications for Il-Divino

| Finding | Consuming work package | Status |
|---|---|---|
| Hashing, JSONL, ledger and offline validation mechanisms exist. | H01, H07 | Implemented in Il-Divino; shared extraction deferred. |
| Fixed paths and independent roots violate the proposed ownership boundary. | H04–H06 | Replacement deferred. |
| Runtime declarations omit directly used packages. | H01–H03 | Packaging correction deferred; working-tree change excluded. |
| HTML, aesthetic rubrics, designer studies and supervision objectives are principal policy. | H04, H08 | Existing implementation retained; formal separation deferred. |
| Cross-principal isolation, adapter independence and numerical compatibility require execution evidence. | H03, H06, H07 | Not statically checkable. |

## Deliberate non-claims

- Reusable implementation does not establish transferable research findings.
- No dependency is certified removable solely because it lacks a direct import.
- No existing lock, path check or holdout guard is certified sufficient for multi-principal isolation.
- No adapter is certified operational, reproducible or suitable for release.
- No historical dataset, pilot result or model objective is designated shared harness knowledge.
- This audit does not reverse the parent issue's NO RELEASE position or establish completion of H01.

## Retrieval requests

- `git ls-tree -r --name-only dfd4595 -- data ledger docs research bench tests training scripts src/ildivino`
- `git ls-tree -r --name-only dfd4595 | grep -E '(^|/)(.*lock|requirements.*|.*\.ipynb|.*\.sh|.*\.ya?ml)$'`
- `git grep -nE 'lxml|BeautifulSoup\(|import_module|__import__|subprocess\.|shutil\.which|find_spec|importlib\.metadata' dfd4595 -- src/ildivino training scripts`
- `git grep -nE 'from \. import|from ildivino import|SCHEMA_PATH|schema_filename|\$ref' dfd4595 -- src/ildivino training scripts docs/schemas`
- `dfd4595:docs/STANDARDS.md`
- `dfd4595:AGENTS.md`
