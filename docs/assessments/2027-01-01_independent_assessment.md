> **Provenance** — *Il-Divino & Il-Conduttore — Independent Technical Assessment*, 1 January 2027.
>
> This is a point-in-time assessment produced before a source audit. Where it differs from the current repository, the repository code, tests, issues and the GitHub project board are authoritative. The programme index is [`docs/MASTER_PLAN.md`](../MASTER_PLAN.md); operational tracking is on the Il Conduttore — harness board.
>
> The original text is preserved verbatim below.

---

# Il-Divino & Il-Conduttore — Independent Technical Assessment

**Assessment date:** 1 January 2027  
**Scope:** Architecture, engineering maturity, research methodology, training infrastructure, evaluation, integration, deployment, operational readiness, and delivery strategy.

**Assessment objective:** Determine what exists, what remains unproven, where the significant risks are, and the shortest credible path to a tested, deployable system.

:::important Evidence boundary
This assessment is based on the project documentation and engineering constraints available in the current session. Repository inspection, execution, and filesystem tools are unavailable to me here. I have not independently inspected implementation files, executed tests, reviewed commits, or verified experiment artifacts.

I have performed the assessment myself, without delegation. I distinguish documented facts from engineering inferences and proposed acceptance criteria throughout. This is an architecture and readiness assessment, not a completed source-code audit.
:::

---

## 1. Executive summary

{{The architecture is promising, but production readiness is unproven.|The architecture is promising, particularly the separation of model development from agent infrastructure, but production readiness is unproven. The most important remaining work is establishing that the components produce measurable improvements, integrate correctly, and operate reliably under realistic conditions.}}

The two projects address complementary problems:

- **{{Il-Divino develops design-capable models.|Il-Divino develops design-capable models through a pipeline that collects web interfaces, renders them, extracts design signals, annotates quality, constructs datasets, and fine-tunes open models.}}**
- **{{Il-Conduttore provides a reusable agent runtime.|Il-Conduttore provides a reusable agent runtime intended to remain independent of the particular principal, model, or application consuming it. Its documented scope includes contracts, principal manifests, migration adapters, and harness architecture.}}**

I interpret *Il-Conductor* as **Il-Conduttore**, the sibling repository identified in the project documentation.

{{The highest-priority deliverable is a reproducible vertical slice.|The highest-priority deliverable is a reproducible vertical slice that starts with licensed design data, produces a versioned model, executes an unseen design task through Il-Conduttore, renders the result, evaluates it independently, and records sufficient evidence to reproduce the outcome.}}

### Overall recommendation

**Do not prioritize expanding the architecture, adding training techniques, or increasing model size until the existing approach has demonstrated an independently measurable advantage.**

The immediate sequence should be:

1. {{Establish a trustworthy baseline.|Establish a trustworthy baseline using frozen evaluation prompts, approved inference infrastructure, and independent scoring.}}
2. {{Prove dataset integrity.|Prove dataset integrity through provenance, licensing, deduplication, leakage detection, and reproducibility checks.}}
3. {{Demonstrate a small-model improvement.|Demonstrate a small-model improvement with a controlled, inexpensive fine-tuning experiment on approved remote infrastructure.}}
4. {{Validate the harness independently.|Validate the harness independently of model quality, including contracts, permissions, cancellation, recovery, and execution isolation.}}
5. {{Integrate one end-to-end workflow.|Integrate one end-to-end workflow through a versioned interface between the model and the harness.}}
6. {{Deploy privately before expanding access.|Deploy privately before expanding access, using fixed budgets, immutable artifacts, observability, and rollback.}}

---

## 2. Evidence and maturity assessment

### 2.1 Assessment terminology

| Classification | Meaning |
|---|---|
| Documented | Explicitly established by available project documentation. |
| [INFERENCE] | A conclusion drawn from the documented architecture, not independently verified. |
| Unverified | Requires source inspection, execution, or experimental evidence. |
| Proposed | A recommended engineering decision or acceptance criterion. |

### 2.2 Current maturity

These are evidence-based maturity judgments, **not numerical quality scores**. Assigning precise scores without inspecting the repositories would create false confidence.

| Area | Available evidence | Readiness judgment |
|---|---|---|
| Il-Divino product direction | Defined | Clear |
| Data pipeline architecture | Documented | Established design |
| Research-to-data integration | Documented | Established design |
| Dataset quality | No inspected samples or statistics | Unverified |
| Licensing enforcement | Documented gate | Implementation unverified |
| Reproducibility | Documented conventions and ledger | Partially evidenced |
| Training infrastructure | Documented exporters and providers | Execution unverified |
| Model quality | No independently reviewed results | Unverified |
| Benchmark validity | Benchmark documentation referenced | Unverified |
| Il-Conduttore architecture | Separation and intended scope documented | Partially evidenced |
| Harness reliability | No inspected execution traces | Unverified |
| Harness security | No inspected enforcement mechanisms | Unverified |
| Cross-project integration | Routing and migration concepts documented | Unverified |
| Deployment infrastructure | No inspected deployment artifacts | Unverified |
| Production operations | No inspected operational evidence | Unverified |

**Verdict:** Neither project should be considered production-qualified on the available evidence. That does not mean either is necessarily incomplete; it means readiness has not been demonstrated here.

---

# Part I — System architecture

## 3. Intended architecture

{{The architectural separation is appropriate.|The architectural separation is appropriate because it allows model research, dataset construction, application behavior, and agent execution to evolve independently rather than becoming mutually dependent components of one increasingly difficult-to-maintain repository.}}

The following represents the documented responsibilities and the proposed integration boundary, rather than a verified implementation diagram.

```mermaid
flowchart TB
    subgraph D["Il-Divino — Model development"]
        A[Design research] --> B[Signals and rubric]
        C[Licensed HTML sources] --> E[Browser rendering]
        E --> F[Feature extraction]
        B --> F
        F --> G[Annotation]
        G --> H[Versioned datasets]
        H --> I[Remote training]
        I --> J[Model evaluation]
        J --> K[Approved model artifact]
    end

    subgraph C2["Il-Conduttore — Agent runtime"]
        L[Principal manifest] --> M[Task orchestration]
        M --> N[Model adapter]
        M --> O[Permission policy]
        O --> P[Isolated tools]
        P --> Q[Execution evidence]
        Q --> M
    end

    K --> R[Inference endpoint]
    N --> R
    R --> N
    M --> S[Generated web interface]
    S --> T[Independent evaluation]
    T --> U[Release evidence]
```

### 3.1 Recommended ownership boundaries

| Responsibility | Il-Divino | Il-Conduttore |
|---|---|---|
| Design research | Owns | — |
| HTML collection | Owns | — |
| Training data | Owns | — |
| Design signals | Owns | Consumes where relevant |
| Aesthetic rubric | Owns | Consumes where relevant |
| Model training | Owns | — |
| Model evaluation | Owns | Provides execution evidence |
| Model artifact metadata | Owns | Consumes |
| General agent orchestration | — | Owns |
| Principal configuration | Publishes requirements | Owns contract |
| Tool invocation | — | Owns |
| Permission enforcement | — | Owns |
| Execution isolation | — | Owns |
| Session lifecycle | — | Owns |
| Runtime observability | Supplies model metadata | Owns |
| Domain-specific acceptance tests | Owns | Executes through contracts |

### 3.2 What should remain separate

Il-Conduttore should not become a second implementation of Il-Divino.

- {{Keep design-specific logic outside the harness.|Keep design-specific logic outside the harness, including aesthetic thresholds, dataset schemas, research mappings, training recipes, and model-specific quality assumptions.}}
- {{Keep orchestration outside the training repository.|Keep orchestration outside the training repository, including agent state machines, generic permissions, retry policy, tool execution, and context management.}}
- {{Share contracts rather than internals.|Share contracts rather than internals through versioned manifests, serialized artifacts, explicit adapters, and documented compatibility guarantees.}}

:::warning Architectural risk
[INFERENCE] The most likely long-term architectural failure is not insufficient separation, but gradual re-coupling through convenience imports, special cases, and assumptions about the other repository's internal structures.
:::

### 3.3 Open-source boundary

Il-Divino is documented as open-source, whereas Il-Conduttore is a separate private repository.

This introduces an important product constraint.

{{Il-Divino must remain independently usable.|Il-Divino must remain independently usable by someone who has no access to Il-Conduttore. Public users should be able to construct datasets, export training recipes, reproduce published evaluations, load released models, and generate interfaces without obtaining a private harness.}}

Otherwise, the open-source project risks becoming an incomplete dependency of a private product rather than a reproducible model-development project.

**Recommended release test:** From a clean environment with no access to the private repository, reproduce the documented public workflow using only published dependencies and authorized artifacts.

---

# Part II — Il-Divino

## 4. Il-Divino: product and research assessment

### 4.1 Core proposition

The project's underlying hypothesis appears to be:

> A model trained on systematically collected, rendered, annotated, and quality-controlled web-interface examples can produce aesthetically and functionally superior interfaces compared with an equivalent general-purpose baseline.

This is a reasonable research hypothesis.

It is not, by itself, an established result.

The distinction matters because the pipeline can function correctly while the hypothesis fails.

### 4.2 What must be demonstrated

| Hypothesis | Required evidence |
|---|---|
| Better training data improves design | Controlled comparison against an equivalent unfiltered dataset |
| Design signals predict quality | Correlation with independent human judgment |
| The rubric captures design quality | Inter-rater agreement and held-out validation |
| Fine-tuning improves generation | Paired evaluation against the same base model |
| Improvements generalize | Unseen domains, layouts, brands, and prompts |
| Improvements survive deployment | Evaluation of the actual served artifact |
| The harness adds value | Controlled comparison with direct model generation |
| The system is economically useful | Quality relative to latency and cost |

{{The project needs falsifiable success criteria.|The project needs falsifiable success criteria that permit an experiment to conclude that a proposed signal, dataset filter, fine-tuning approach, or model architecture did not improve the product.}}

Without that discipline, it is possible to accumulate increasingly sophisticated infrastructure without establishing meaningful model improvements.

---

## 5. Research and knowledge ingestion

### 5.1 Existing strengths

The available documentation establishes a research-to-training workflow involving:

- {{Primary-source research.|Primary-source research using official documentation, specifications, source code, and first-party APIs, with citations and explicit inference labeling.}}
- {{A research-to-implementation map.|A research-to-implementation map that associates findings with implemented, deferred, or non-statically-checkable outcomes.}}
- {{Research snapshots.|Research snapshots that connect the state of research inputs to generated training datasets.}}
- {{Automated dataset regeneration.|Automated dataset regeneration through a canonical pipeline command rather than relying entirely on individual operators to remember the required stages.}}
- {{Rubric versioning.|Rubric versioning when justified threshold changes modify the meaning of quality annotations.}}

These are appropriate foundations for a research-driven ML project.

### 5.2 Gap: research validity versus research coverage

**Priority: P1 — High**

[INFERENCE] A complete research map can establish that findings have been considered without establishing that the findings improve model quality.

For example, a research note may support a particular approach to typography. Implementing a deterministic typography signal is not evidence that optimizing for that signal produces better interfaces.

Recommended additional research lifecycle:

```mermaid
flowchart LR
    A[Research finding] --> B[Operational definition]
    B --> C[Candidate signal]
    C --> D[Validation dataset]
    D --> E{Predicts human judgment?}
    E -->|Yes| F[Experimental training use]
    E -->|No| G[Revise or defer]
    F --> H{Improves held-out generation?}
    H -->|Yes| I[Promote]
    H -->|No| G
```

Every implemented signal should eventually carry:

| Field | Purpose |
|---|---|
| Research source | Why the signal exists |
| Operational definition | Exactly what it measures |
| Applicable design domains | Where it is expected to work |
| Known exceptions | Where it may be misleading |
| Measurement reliability | Whether repeated evaluations agree |
| Human correlation | Whether it predicts perceived quality |
| Model impact | Whether using it improves generation |
| Version | Whether historical results remain comparable |

### 5.3 Gap: research freshness versus release stability

**Priority: P1 — High**

The documented workflow requires research completion to trigger training-data refinement before subsequent training.

That is a strong freshness guarantee, but it introduces a potential experimental-control problem.

[INFERENCE] If every research update changes training data immediately, successive experiments may become incomparable because more than one variable changed.

The solution is not to bypass the research pipeline.

The solution is to distinguish:

- **{{Research head.|Research head, representing the latest accumulated research and corresponding regenerated dataset.}}**
- **{{Dataset candidate.|Dataset candidate, representing a complete, immutable research-driven build undergoing validation.}}**
- **{{Experiment snapshot.|Experiment snapshot, representing the exact approved inputs and configuration used for a specific run.}}**
- **{{Release baseline.|Release baseline, representing the model and evidence against which subsequent improvements are compared.}}**

All new training should continue to satisfy the documented freshness requirements. Historical artifacts should remain immutable and available for comparison and audit.

---

## 6. Dataset acquisition and provenance

### 6.1 Licensing is a release-critical dependency

**Priority: P0 — Release blocker until verified**

The repository documentation references a licensing gate.

This is necessary, but the actual enforcement and coverage must be audited.

Web interfaces frequently contain several independently licensed components:

| Component | Potential concern |
|---|---|
| HTML | Copyright and permitted reuse |
| CSS | Copyright and framework licensing |
| JavaScript | Copyright and third-party dependencies |
| Images | Stock photography and redistribution |
| Fonts | Embedding, copying, and redistribution |
| Icons | Attribution and commercial-use conditions |
| Logos | Trademark and brand restrictions |
| User content | Personal information and privacy |
| Screenshots | Embedded protected material |
| Templates | Marketplace and contractual restrictions |

{{A page-level license may not cover every embedded asset.|A page-level license may not cover every embedded asset, and permission to view or redistribute a website does not automatically establish permission for every intended training or publication use.}}

Recommended provenance requirements:

- Original source URL or repository identifier.
- Source revision or retrieval timestamp.
- Content hash.
- License identifier and supporting evidence.
- Intended-use approval.
- Embedded-asset inventory.
- Redistribution status.
- Attribution requirements.
- Removal or exclusion status.
- Dataset versions containing the record.

**Acceptance criterion:** Every admitted training record has traceable provenance and a documented decision authorizing its intended use. Unknown or incompatible records are excluded, not silently accepted.

A licensing gate is an engineering control, not a substitute for appropriate legal review.

### 6.2 Dataset deduplication

**Priority: P0 — Release blocker for credible evaluation**

[INFERENCE] Web-design datasets are particularly vulnerable to near-duplicate contamination.

A single template may appear as:

- A public template repository.
- Several forks.
- A commercial demo.
- A deployed website.
- A dark-mode variation.
- A localized version.
- A screenshot at a different viewport.
- A version with different copy and imagery.

Exact content hashing alone cannot establish independence.

Recommended deduplication layers:

| Layer | Detects |
|---|---|
| Raw content hash | Byte-identical pages |
| Normalized HTML hash | Formatting and incidental changes |
| DOM structure similarity | Shared templates and component hierarchies |
| CSS similarity | Repeated design systems |
| Screenshot perceptual similarity | Visually equivalent pages |
| Source-family grouping | Forks and related projects |
| Asset similarity | Reused illustrations and visual kits |

The split must be assigned at the **template or source-family level**, not simply at the individual page level.

### 6.3 Dataset representativeness

**Priority: P1 — High**

A dataset containing many aesthetically attractive marketing pages may still produce a poor general-purpose interface model.

The project should explicitly measure coverage across:

| Dimension | Required examples |
|---|---|
| Interface type | Landing pages, dashboards, forms, tables, applications |
| Device | Mobile, tablet, desktop |
| Style | Minimal, editorial, enterprise, playful, technical |
| Content density | Sparse, moderate, high-density |
| Interaction | Static, navigation, validation, state changes |
| Accessibility | Keyboard use, contrast, labels, responsive layouts |
| Language | Multiple scripts and content lengths |
| Theme | Light, dark, mixed |
| Asset availability | Asset-rich and asset-constrained |
| Design constraints | Existing brand systems and prescribed components |

{{Measure effective diversity, not just record count.|Measure effective diversity, not just record count, because a large collection of minor variations on the same design pattern may contribute less useful information than a smaller collection of genuinely distinct interfaces.}}

### 6.4 Dataset release report

Every training dataset release should have a machine-readable manifest and a human-readable quality report containing:

- {{Acquisition statistics.|Acquisition statistics, including total collected, accepted, rejected, quarantined, and excluded records by reason.}}
- {{Diversity statistics.|Diversity statistics, including source-family distribution, design categories, viewport coverage, and dominant templates.}}
- {{Quality statistics.|Quality statistics, including render failures, missing assets, annotation coverage, and signal distributions.}}
- {{Split integrity.|Split integrity, including exact and near-duplicate overlap and contamination findings.}}
- {{Reproducibility metadata.|Reproducibility metadata, including research snapshot, rubric version, browser revision, build configuration, schema version, and output hashes.}}

---

## 7. Rendering pipeline

### 7.1 Rendering is part of the measurement system

**Priority: P0 — Release blocker until verified**

Il-Divino relies on browser rendering to produce visual evidence and inform quality measurement.

This means the renderer is not merely a utility. It is effectively a scientific instrument.

If rendering conditions are inconsistent, the dataset and its annotations become unreliable.

### 7.2 Determinism requirements

Recommended rendering controls:

| Variable | Required control |
|---|---|
| Browser | Pin engine and revision |
| Viewport | Explicit dimensions |
| Device pixel ratio | Fixed |
| Fonts | Pinned availability and load completion |
| Locale | Explicit |
| Time zone | Explicit |
| Color scheme | Explicit |
| Animation | Controlled or disabled |
| Network | Restricted and reproducible |
| Assets | Content-addressed or archived where permitted |
| Time-dependent content | Controlled |
| Capture readiness | Deterministic policy |
| Failure state | Explicitly classified |

[INFERENCE] Without these controls, differences between screenshots can be caused by environment drift rather than differences in design quality.

### 7.3 Rendering security

**Priority: P0 — Critical**

Collected HTML must be treated as untrusted executable content.

A renderer processing arbitrary web pages potentially exposes the environment to:

- Malicious JavaScript.
- Browser exploitation.
- Server-side request forgery.
- Local network discovery.
- Credential access.
- File-system access.
- Resource exhaustion.
- Unexpected external requests.
- Embedded prompt injection against downstream annotation systems.

Recommended isolation architecture:

```mermaid
flowchart LR
    A[Untrusted HTML] --> B[Controlled intake]
    B --> C[Ephemeral browser worker]
    C --> D[Restricted network policy]
    C --> E[Resource limits]
    C --> F[Isolated filesystem]
    C --> G[Validated artifacts]
    G --> H[Dataset pipeline]
```

The worker should have no ambient access to developer credentials, cloud metadata services, unrelated local services, personal browser profiles, or the model-serving control plane.

Approved dependencies should be fetched through a controlled mechanism.

**Acceptance criterion:** A hostile input cannot read secrets, access unauthorized internal services, escape its sandbox, or prevent subsequent jobs from completing.

### 7.4 Rendering failures must remain visible

A failed render must not silently become a low-quality design example.

These conditions should be distinguishable:

| Condition | Recommended treatment |
|---|---|
| Blank screenshot | Reject or quarantine |
| Asset failure | Flag and classify |
| Browser crash | Infrastructure failure |
| Navigation timeout | Retry only under defined policy |
| Missing fonts | Environment or dependency failure |
| JavaScript exception | Record separately |
| Intentional sparse layout | Evaluate normally |
| Invalid HTML | Classify as generation or source failure |
| Unsupported feature | Record compatibility limitation |

This distinction is especially important when measuring whether generated interfaces have improved.

---

## 8. Design signals and aesthetic rubric

### 8.1 The central methodological risk

**Priority: P0 — Critical to research validity**

{{The system may optimize measurable proxies instead of design quality.|The system may optimize measurable proxies instead of design quality if deterministic signals and automated rubric scores are treated as equivalent to human preference, visual coherence, usability, or successful completion of a design brief.}}

This is the most important research risk in Il-Divino.

Examples:

| Candidate signal | Possible failure mode |
|---|---|
| Whitespace | Rewards empty or underdeveloped interfaces |
| Color count | Penalizes legitimate expressive designs |
| Typography consistency | Penalizes deliberate editorial contrast |
| Grid alignment | Penalizes intentional asymmetry |
| Border-radius consistency | Rewards monotonous components |
| Contrast | Can be optimized without improving hierarchy |
| DOM simplicity | Penalizes necessary accessibility structure |
| Component repetition | Rewards generic template-like output |
| Visual balance | May miss intentional compositional tension |

A design can be mechanically compliant and aesthetically poor.

A design can also violate several conventional heuristics and still be excellent.

### 8.2 Separate quality dimensions

The rubric should avoid collapsing everything into one undifferentiated score.

Recommended evaluation dimensions:

1. {{Visual quality.|Visual quality, including hierarchy, composition, typography, spacing, color, consistency, and originality.}}
2. {{Functional correctness.|Functional correctness, including valid behavior, working controls, forms, navigation, and state changes.}}
3. {{Prompt adherence.|Prompt adherence, including required content, requested style, layout constraints, and prohibited elements.}}
4. {{Accessibility.|Accessibility, including semantic structure, keyboard navigation, contrast, labels, and focus behavior.}}
5. {{Responsive behavior.|Responsive behavior, including content preservation, overflow, readability, and layout adaptation.}}
6. {{Implementation quality.|Implementation quality, including appropriate structure, maintainability, resource use, and dependency discipline.}}
7. {{Robustness.|Robustness, including missing assets, unusual content lengths, browser variation, and error states.}}

A visually attractive page that fails a critical user interaction should not receive a passing overall release result.

### 8.3 Establish independent human calibration

**Priority: P0**

The project needs a human-reviewed calibration dataset that is not generated entirely by the same automated system used to train the model.

Recommended process:

- Select diverse pages across quality levels and design genres.
- Recruit multiple independent reviewers.
- Blind reviewers to source and model identity.
- Randomize presentation order.
- Collect pairwise preferences and dimension-level scores.
- Measure inter-rater agreement.
- Compare human judgments against automated signals.
- Document systematic disagreements.
- Reserve a separate untouched test set.

{{Pairwise preference should be a primary quality metric.|Pairwise preference should be a primary quality metric because reviewers often find it easier to determine which of two designs better satisfies the same brief than to assign an absolute aesthetic score consistently across unrelated examples.}}

Automated evaluation remains useful for scale, but human calibration establishes what its scores actually mean.

### 8.4 Avoid circular evaluation

A particularly dangerous evaluation loop would be:

```mermaid
flowchart LR
    A[Automated rubric] --> B[Select training data]
    B --> C[Fine-tune model]
    C --> D[Generate interfaces]
    D --> A
```

[INFERENCE] A model optimized through this loop could demonstrate significant rubric improvement without improving human preference.

At least one decisive release metric should therefore be independent of the training-selection mechanism.

---

## 9. Annotation and judge infrastructure

### 9.1 Existing positive controls

The documented pipeline distinguishes refreshed annotations from deferred annotations when a judge API is unavailable.

It also provides a fail-closed annotation requirement.

These are valuable controls.

### 9.2 Gap: annotation freshness is not necessarily annotation validity

**Priority: P1 — High**

A completed annotation is not necessarily a correct annotation.

Potential issues include:

- {{Judge bias.|Judge bias toward particular visual styles, color schemes, design frameworks, verbosity, or familiar interface patterns.}}
- {{Position bias.|Position bias when evaluating two candidate outputs in a fixed order.}}
- {{Self-preference.|Self-preference when a judge evaluates output from itself or a closely related model.}}
- {{Prompt injection.|Prompt injection through source HTML, visible page copy, images containing instructions, or malicious embedded content.}}
- {{Version drift.|Version drift when a provider changes a model implementation without changing the identifier used in historical records.}}
- {{Structured-output failures.|Structured-output failures where syntactically valid responses contain contradictory, incomplete, or nonsensical judgments.}}

### 9.3 Annotation evidence

Record the following for every annotation batch:

| Required metadata | Reason |
|---|---|
| Judge identifier and revision | Detect evaluator drift |
| Rubric version | Preserve score meaning |
| Prompt-template hash | Reproduce evaluation conditions |
| Input content hash | Establish evaluated artifact |
| Screenshot hash | Establish visual input |
| Generation settings | Understand variability |
| Response schema version | Interpret historical results |
| Validation outcome | Detect malformed judgments |
| Retry history | Identify unstable cases |
| Cost and usage | Establish operational feasibility |

### 9.4 Recommended release rule

Use annotation deferral for development workflows where explicitly acceptable.

For a quality-dependent release candidate:

- Require completed applicable annotations.
- Reject stale or incompatible annotation versions.
- Publish coverage and failure statistics.
- Require a sample-based human audit.

A dataset should never appear fully annotated when the judge was unavailable.

---

## 10. Training infrastructure

### 10.1 Current documented routes

The available documentation references:

| Route | Intended role | Current policy assessment |
|---|---|---|
| Colab + Unsloth T4/L4 | Model fine-tuning | Explicitly permitted |
| CLIProxyAPI + DeepSeek-V4.1-Flash | Generation baselines, benchmarks, judging | Explicitly permitted for documented uses |
| Fireworks | Training recipe for Inkling 2 Small | Conflicts with stated compute allowlist |
| Local Mac MLX | Historical experiments | Explicitly prohibited |
| Local static processing | Tests, linting, dataset processing, schema and tokenizer measurement | Permitted |

### 10.2 Critical policy inconsistency: Fireworks

**Priority: P0 — Must resolve before execution**

The current project instructions contain a material contradiction.

One section establishes an exclusive compute policy permitting only specified Colab and CLIProxyAPI routes.

Another documents Fireworks training.

{{The Fireworks recipe should not be executed under the current hard policy.|The Fireworks recipe should not be executed under the current hard policy, because documenting a training recipe does not override an explicit exclusive allowlist for permitted compute environments.}}

Recommended resolution:

- Retain the recipe as an inactive or experimental export if useful.
- Designate Colab T4/L4 as the active training route.
- If Fireworks is intended to become an authorized provider, explicitly amend the compute policy and define its evidence requirements before enabling runs.

This is a governance issue that can otherwise create non-compliant experiment evidence.

### 10.3 Dependency compatibility risk

**Priority: P0 — Training reliability**

The project documentation describes a dependency conflict involving:

- Unsloth metadata constraining Transformers.
- Inkling 2 requiring a newer Transformers runtime.
- A generated driver that subsequently upgrades Transformers beyond the declared constraint.

This is a documented compatibility risk, not a hypothetical one.

It creates the possibility that installation succeeds while runtime behavior remains unsupported.

Potential failure points include:

- Model loading.
- Tokenizer behavior.
- Chat templates.
- Training callbacks.
- Gradient checkpointing.
- Quantization integration.
- Adapter serialization.
- Generation interfaces.
- Vision preprocessing.
- Checkpoint reload.

### 10.4 Recommended compatibility strategy

Create a tested environment matrix for each supported training route.

| Component | Required evidence |
|---|---|
| Python | Exact version |
| GPU | Type, memory, driver |
| CUDA | Runtime version |
| PyTorch | Exact installed version |
| Transformers | Exact installed version |
| Unsloth | Exact installed version |
| Unsloth Zoo | Exact installed version |
| PEFT | Exact installed version |
| TRL | Exact installed version |
| Accelerate | Exact installed version |
| bitsandbytes | Exact installed version |
| Model | Immutable revision |
| Tokenizer | Immutable revision and template hash |
| Dataset | Immutable version and content hash |

The acceptance test should go beyond package installation.

It should establish that an authorized remote environment can:

1. Load the intended model and tokenizer.
2. Process representative records.
3. Execute a forward pass.
4. Execute a backward pass.
5. Apply an optimizer update.
6. Save an adapter or checkpoint.
7. Reload it into a clean runtime.
8. Generate a valid representative output.
9. Preserve the required metadata.

Until this lifecycle succeeds, dependency compatibility remains unproven.

### 10.5 Training strategy

{{Start with the smallest credible experiment.|Start with the smallest credible experiment capable of distinguishing a genuine training improvement from random variation, prompt changes, dataset leakage, and evaluation bias.}}

Recommended experiment ladder:

| Experiment | Change | Purpose |
|---|---|---|
| E0 | Untuned base model | Establish baseline |
| E1 | Small representative SFT dataset | Validate training mechanics |
| E2 | Full approved SFT dataset | Measure data-volume benefit |
| E3 | Quality-filtered dataset | Measure curation benefit |
| E4 | Research-driven signal changes | Measure research contribution |
| E5 | Alternative training configuration | Measure optimization benefit |
| E6 | Vision-assisted approach | Measure multimodal contribution |
| E7 | Larger model | Determine whether scale is justified |

Each experiment should change one primary variable wherever possible.

Do not compare a larger model trained on a different dataset with a new rubric and a new prompt template, then attribute the resulting improvement to any one of those changes.

### 10.6 Text versus vision training

The documented exports include text and vision-oriented training workflows.

These should be treated as distinct product capabilities.

| Capability | Input | Output |
|---|---|---|
| Text-to-interface | Design brief | HTML/CSS/appropriate behavior |
| Screenshot-to-interface | Reference screenshot | Interface implementation |
| Design critique | Screenshot and optional source | Structured findings |
| Interface refinement | Existing implementation and feedback | Improved implementation |
| Visual annotation | Screenshot | Quality dimensions |

[INFERENCE] Combining these indiscriminately may introduce competing learning objectives and make regressions difficult to diagnose.

**Recommendation:** Establish text-to-interface generation first, then evaluate multimodal capabilities as separately measurable additions.

---

## 11. Model evaluation and benchmarking

### 11.1 The benchmark is the central decision-making instrument

**Priority: P0**

Without an independently credible benchmark, the project cannot reliably decide:

- Which model to release.
- Whether fine-tuning helped.
- Which research findings matter.
- Whether a larger model is justified.
- Whether the harness improves results.
- Whether quantization preserves quality.
- Whether a regression has occurred.

### 11.2 Recommended benchmark structure

A representative initial benchmark should contain more than attractive landing-page prompts.

Proposed starting composition:

| Task family | Prompts |
|---|---:|
| Marketing and landing pages | 20 |
| Administrative dashboards | 20 |
| Forms and transactional flows | 15 |
| Data-heavy interfaces | 15 |
| Mobile-first applications | 15 |
| Editorial and content layouts | 10 |
| E-commerce interfaces | 15 |
| Existing-brand constraints | 10 |
| Accessibility-sensitive tasks | 10 |
| Design modification tasks | 10 |
| Unusual and adversarial requirements | 10 |
| **Total** | **150** |

This is a proposed initial benchmark size, not a claim about the existing repository.

A larger benchmark may be necessary to distinguish smaller improvements statistically.

### 11.3 Evaluation layers

```mermaid
flowchart TD
    A[Generated implementation] --> B[Parse and validate]
    B --> C[Render across viewports]
    C --> D[Functional tests]
    C --> E[Accessibility checks]
    C --> F[Visual evaluation]
    C --> G[Prompt adherence]
    D --> H[Independent review]
    E --> H
    F --> H
    G --> H
    H --> I[Paired comparison]
    I --> J[Release decision]
```

### 11.4 Baselines

The minimum meaningful comparison should include:

| Baseline | Question answered |
|---|---|
| Original untuned model | Did fine-tuning help? |
| Original model with improved prompting | Was training necessary? |
| Fine-tuned model without harness | What did the model learn? |
| Original model with harness | What does orchestration contribute? |
| Fine-tuned model with harness | What is the combined product quality? |
| Approved external generation baseline | Is the system competitive? |

The same prompts, rendering conditions, scoring protocol, and comparable generation budgets should be used.

### 11.5 Proposed model release gates

These are **initial suggested targets**, not measured results or existing project requirements.

| Metric | Proposed private-beta gate |
|---|---:|
| Valid, renderable output | ≥98% |
| Critical required interactions passing | ≥95% |
| Explicit prompt requirements satisfied | ≥90% |
| Severe responsive-layout failures | ≤5% |
| Critical accessibility violations | 0 on designated critical cases |
| Confirmed training/test leakage | 0 |
| Human preference against untuned baseline | ≥60% |
| Lower confidence bound for preference | >50% |
| Unapproved external dependencies | 0 |
| Unauthorized tool operations | 0 |

The preference calculation should define how ties are handled before evaluation and account for repeated judgments on the same prompt.

{{Report uncertainty, not just averages.|Report uncertainty, not just averages, using paired analysis and confidence intervals grouped appropriately by task or source family so that repeated judgments do not artificially inflate the apparent sample size.}}

### 11.6 Memorization testing

An attractive generated interface is not necessarily evidence of generalization.

The benchmark should include:

- Comparison against training screenshots.
- Structural similarity against training DOMs.
- Distinctive source-text matching.
- Brand and logo leakage.
- Reproduction of unrelated proprietary content.
- Novel combinations of known design constraints.
- Prompts requesting imaginary companies and products.

High-similarity outputs should be reviewed rather than automatically counted as successful generations.

---

# Part III — Il-Conduttore

## 12. Harness architecture assessment

### 12.1 Intended purpose

Il-Conduttore is documented as a principal-independent harness.

That is the right abstraction if the long-term goal is to support multiple agents, models, applications, or domain-specific principals.

Its primary purpose should be to make model-driven work:

- Predictable.
- Observable.
- Recoverable.
- Permission-controlled.
- Independently testable.
- Portable across supported models and principals.

{{The harness should improve execution, not conceal model weaknesses.|The harness should improve execution, not conceal model weaknesses through unlimited retries, escalating tool use, increasingly expensive inference, or undocumented corrective behavior.}}

### 12.2 Definition of principal independence

A principal-independent harness should be able to execute a different domain without changing its core runtime.

A practical acceptance test would be to support:

| Principal | Required capability |
|---|---|
| Web-interface designer | Generate and refine an interface |
| Code-maintenance agent | Inspect and modify an authorized workspace |
| Research assistant | Gather and synthesize approved evidence |
| Read-only reviewer | Analyze artifacts without mutation |

These are proposed validation cases, not confirmed existing principals.

The web-interface principal should be one consumer of the architecture, not the architecture itself.

### 12.3 Recommended harness components

```mermaid
flowchart TB
    A[Principal manifest] --> B[Contract validation]
    B --> C[Session lifecycle]
    C --> D[Planner and execution loop]
    D --> E[Model gateway]
    D --> F[Context management]
    D --> G[Tool authorization]
    G --> H[Isolated execution]
    H --> I[Result validation]
    I --> D
    D --> J[Completion and acceptance]
    C --> K[Event ledger]
    D --> K
    H --> K
    J --> K
```

The decisive requirement is that model output cannot bypass tool authorization or directly grant itself capabilities.

---

## 13. Harness contracts

### 13.1 Principal manifest

**Priority: P0 — Integration blocker until verified**

A principal manifest should describe behavior declaratively.

Recommended minimum contract:

| Field | Purpose |
|---|---|
| Principal identifier | Stable identity |
| Manifest version | Compatibility |
| Supported model capabilities | Runtime selection |
| Input schema | Task validation |
| Output schema | Result validation |
| Tool allowlist | Authority boundary |
| Filesystem scope | Resource boundary |
| Network scope | External communication boundary |
| Time budget | Execution limit |
| Token budget | Inference limit |
| Cost budget | Financial limit |
| Retry policy | Recovery behavior |
| Completion criteria | Definition of success |
| Evidence requirements | Auditability |

These are proposed contract requirements and should be reconciled with the actual manifest schema before implementation.

### 13.2 Contract evolution

**Priority: P1**

The harness requires explicit compatibility policies.

For example:

- {{Reject unsupported major versions.|Reject unsupported major versions before execution rather than attempting best-effort interpretation of incompatible capabilities.}}
- {{Validate optional capabilities.|Validate optional capabilities before starting a task, so an unavailable tool or unsupported modality produces an explicit configuration error.}}
- {{Test migration adapters.|Test migration adapters against representative historical manifests and preserve the semantics of security-sensitive fields.}}
- {{Prevent permission expansion.|Prevent permission expansion during migration by requiring explicit approval for any newly granted authority.}}

A migration adapter that changes an unspecified permission into an allowed permission is a security regression, even if it restores functional compatibility.

---

## 14. Execution lifecycle and reliability

### 14.1 Explicit state management

**Priority: P0**

A reliable harness should expose an explicit task lifecycle.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Validating
    Validating --> Rejected
    Validating --> Ready
    Ready --> Running
    Running --> AwaitingApproval
    AwaitingApproval --> Running
    AwaitingApproval --> Cancelled
    Running --> Verifying
    Verifying --> Running
    Verifying --> Completed
    Running --> Failed
    Running --> Cancelled
    Running --> TimedOut
    Verifying --> Failed
    Rejected --> [*]
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    TimedOut --> [*]
```

The exact implementation can differ, but the following invariants should hold:

- A terminal task cannot silently resume.
- Cancellation stops further authorized execution.
- A failed verification cannot become a successful result without corrective work.
- An approval applies only to its intended operation.
- Completion requires acceptance evidence.
- Every task has a bounded lifetime.
- Budget exhaustion is a first-class outcome.

### 14.2 Retry behavior

**Priority: P0**

Agent harnesses frequently encounter ambiguous failures where a tool carried out an operation but the response was lost.

Blindly retrying can generate duplicate external effects.

| Failure | Appropriate response |
|---|---|
| Read-only request interrupted | Bounded retry where safe |
| Rate limit | Respect provider delay and budget |
| Invalid tool arguments | Return structured validation error |
| Authorization denial | Do not retry unchanged operation |
| External operation with unknown outcome | Reconcile before retry |
| Model context overflow | Apply controlled recovery |
| Browser crash | Restart isolated worker where safe |
| Repeated identical tool call | Detect loop and terminate or redirect |
| Budget exhausted | Stop execution |

{{Retries must be operation-aware.|Retries must be operation-aware, with idempotency keys, recorded outcomes, explicit reconciliation, and bounded attempts where an operation can create persistent effects.}}

### 14.3 Cancellation and recovery

The harness should be tested against:

- Cancellation during model generation.
- Cancellation during tool execution.
- Cancellation while awaiting approval.
- Worker termination.
- Provider disconnection.
- Process restart.
- Lost tool responses.
- Partial artifact creation.
- Interrupted persistence.
- Simultaneous cancellation and completion.

**Acceptance criterion:** A cancelled task cannot continue causing external changes after cancellation has taken effect, and recovery cannot repeat an already committed operation unintentionally.

---

## 15. Harness security

### 15.1 Threat model

**Priority: P0 — Critical**

The harness may receive instructions from several sources:

- The user.
- Principal configuration.
- Model-generated text.
- Retrieved documents.
- Repository contents.
- Websites.
- Tool responses.
- Previous execution traces.

These sources do not have equal authority.

The model must not determine the final authorization outcome.

### 15.2 Security boundaries

Recommended enforcement:

| Boundary | Required behavior |
|---|---|
| Model output | Treated as an untrusted action proposal |
| Tool arguments | Schema-validated before execution |
| Filesystem | Restricted to authorized paths and operations |
| Network | Explicitly scoped destinations and protocols |
| Secrets | Injected without exposing values to model context |
| External effects | Authorized at the relevant point of risk |
| Retrieved content | Treated as data rather than instructions |
| Principal configuration | Trusted only through controlled provisioning |
| Logs | Redacted before persistence |
| Session state | Isolated between users and principals |

### 15.3 Prompt injection

The combined project has an unusually relevant prompt-injection attack surface because Il-Divino handles arbitrary HTML and screenshots.

Example attack paths:

- A collected webpage contains text instructing an annotation agent to award maximum scores.
- A generated page contains instructions intended to influence the browser-inspection agent.
- A project file attempts to convince the harness to reveal secrets.
- A tool response embeds instructions to invoke an unauthorized command.
- An image includes hidden or misleading instructions for a vision model.

The correct defense is not solely a stronger system prompt.

It is an externally enforced capability and authorization model.

### 15.4 Isolation of generated code

Generated HTML and JavaScript should never execute with the same privileges as the orchestration service.

Recommended separation:

```mermaid
flowchart LR
    A[Authenticated user] --> B[Harness control plane]
    B --> C[Model gateway]
    B --> D[Execution policy]
    D --> E[Ephemeral sandbox]
    E --> F[Isolated preview origin]
    F --> G[Browser verification]
    G --> B
```

Generated interface previews should use isolated origins, constrained content policies, limited resource access, and disposable execution environments.

A preview must not be able to access the application's authentication cookies, administrative APIs, or internal network.

---

## 16. Context management and agent performance

### 16.1 Context is an operational resource

**Priority: P1**

A principal-independent harness needs a defined policy for:

- Instructions.
- Task requirements.
- Retrieved documents.
- Tool results.
- Historical conversation.
- Generated artifacts.
- Intermediate state.
- Evidence and final outputs.

[INFERENCE] Without deliberate context management, long-running tasks can become progressively slower, more expensive, and less reliable as relevant instructions compete with accumulated execution history.

### 16.2 Recommended context guarantees

{{Preserve authoritative constraints independently of summaries.|Preserve authoritative constraints independently of summaries, including user objectives, outstanding approvals, security policies, unresolved errors, and completion conditions.}}

Summarization or compression should not:

- Turn rejected actions into approved actions.
- Omit active restrictions.
- Convert previous suggestions into current requirements.
- Drop unresolved user objectives.
- Replace exact errors with vague interpretations.
- Claim evidence that has not been observed.

### 16.3 Harness performance metrics

| Metric | What it reveals |
|---|---|
| Time to first useful action | Startup and planning efficiency |
| End-to-end completion time | User-perceived performance |
| Tool calls per successful task | Orchestration efficiency |
| Model calls per task | Inference overhead |
| Context tokens per task | Context-management efficiency |
| Repeated tool-call rate | Looping and planning quality |
| Recovery success rate | Reliability |
| Verification failure rate | Execution quality |
| Cost per successful task | Economic viability |
| Intervention rate | Autonomy limitations |

The objective is not the smallest possible token count. It is the lowest practical resource consumption consistent with successful, safe task completion.

---

# Part IV — Cross-project integration

## 17. The integration contract

### 17.1 What the model should provide

Il-Divino should publish an explicit artifact contract containing:

- Model identifier.
- Immutable revision.
- Base model revision.
- Tokenizer and chat-template metadata.
- Supported modalities.
- Maximum supported input and output sizes.
- Recommended generation settings.
- Supported output formats.
- Runtime compatibility.
- Evaluation report.
- Licensing information.
- Known limitations.

### 17.2 What the harness should provide

Il-Conduttore should expose:

- Task submission.
- Capability discovery.
- Model selection through approved configuration.
- Structured tool execution.
- Artifact collection.
- Verification.
- Cancellation.
- Resource budgets.
- Execution traces.
- Final result status.

### 17.3 What should cross the boundary

Only stable, validated representations should cross between the systems.

| Artifact | Producer | Consumer |
|---|---|---|
| Model manifest | Il-Divino | Il-Conduttore |
| Design-task schema | Domain integration | Harness |
| Generated implementation | Model/harness | Renderer |
| Render evidence | Renderer | Evaluator |
| Evaluation result | Il-Divino evaluation layer | Release process |
| Execution trace | Il-Conduttore | Integration analysis |
| Release manifest | Release process | Deployment system |

Neither project should depend on private internal Python objects, undocumented directory layouts, or mutable runtime state owned by the other.

---

## 18. First end-to-end product workflow

The first integrated release should target a deliberately clear product outcome:

> Given a natural-language brief, generate a responsive, functional web interface, render it, verify it, and provide the resulting source and evidence.

```mermaid
sequenceDiagram
    participant U as User
    participant H as Il-Conduttore
    participant M as Il-Divino model
    participant S as Sandbox
    participant V as Verifier

    U->>H: Submit design brief
    H->>H: Validate task and budgets
    H->>M: Request implementation
    M-->>H: Generated source
    H->>S: Create isolated preview
    S-->>H: Preview and render artifacts
    H->>V: Check requirements and behavior
    V-->>H: Structured findings
    alt Correctable failure within budget
        H->>M: Request targeted correction
        M-->>H: Revised source
        H->>S: Render new revision
        H->>V: Verify revised result
        V-->>H: Final findings
    end
    H-->>U: Source, preview, evidence and status
```

### 18.1 Required output

A successful task should return:

- The requested source files.
- A preview or screenshot.
- A clear task status.
- Functional verification results.
- Responsive-layout evidence.
- Known limitations.
- Model and artifact identifiers.
- Execution cost and duration where applicable.

A task that produces an attractive screenshot but cannot deliver working source should not be considered successful.

### 18.2 Bound the refinement loop

The harness should have a fixed, configurable limit on refinement attempts.

[INFERENCE] Unlimited visual critique and regeneration can make a weak model appear competitive while hiding excessive cost and latency.

Benchmark both:

- First-pass quality.
- Final quality after a fixed refinement budget.

This establishes how much value comes from the underlying model versus orchestration.

---

# Part V — Consolidated risk register

## 19. Critical and high-priority risks

These are prioritized risk exposures. Except where explicitly documented, they are not claims that a defect has been observed.

| ID | Risk | Priority | Required mitigation |
|---|---|---|---|
| R01 | Training/test contamination | P0 | Source-family split and similarity audit |
| R02 | Unverified training-data rights | P0 | Enforced record-level provenance |
| R03 | Circular aesthetic evaluation | P0 | Independent human evaluation |
| R04 | Hostile HTML execution | P0 | Isolated rendering environment |
| R05 | Unauthorized harness actions | P0 | External capability enforcement |
| R06 | Training-provider policy conflict | P0 | Resolve Fireworks authorization |
| R07 | Unsupported dependency combination | P0 | Remote lifecycle compatibility proof |
| R08 | No evidenced end-to-end release | P0 | Reproducible integration demonstration |
| R09 | Undefined production inference route | P0 | Approve and validate serving infrastructure |
| R10 | Unbounded retries or tool loops | P0 | Enforced execution budgets |
| R11 | Duplicate external effects | P0 | Idempotency and reconciliation |
| R12 | Inconsistent rendering | P1 | Pinned rendering environment |
| R13 | Judge drift and bias | P1 | Calibration and evaluator versioning |
| R14 | Dataset style imbalance | P1 | Coverage analysis and stratification |
| R15 | Research-driven experiment drift | P1 | Immutable experiment snapshots |
| R16 | Model/harness coupling | P1 | Versioned integration contracts |
| R17 | Missing rollback evidence | P1 | Immutable release manifests and drills |
| R18 | Private dependency in public workflow | P1 | Clean public-only reproduction |
| R19 | Data or secret exposure in traces | P1 | Redaction and retention controls |
| R20 | Unmeasured cost per result | P1 | Usage and outcome accounting |

### 19.1 Priority definitions

- **P0:** {{Resolve before the affected release or experiment.|Resolve before the affected release or experiment, because proceeding could invalidate results, violate policy, expose the environment, or prevent reliable operation.}}
- **P1:** {{Resolve before wider adoption.|Resolve before wider adoption, because the issue materially affects reliability, maintainability, reproducibility, or cost.}}
- **P2:** {{Address after the core product is proven.|Address after the core product is proven, when the benefit can be demonstrated against real operational needs.}}

---

# Part VI — Testing strategy

## 20. Test pyramid

The two repositories require complementary test strategies.

```mermaid
flowchart BT
    A[Unit tests] --> B[Schema and contract tests]
    B --> C[Component integration tests]
    C --> D[Cross-project integration tests]
    D --> E[Remote model lifecycle tests]
    E --> F[End-to-end acceptance tests]
    F --> G[Private deployment validation]
```

## 21. Il-Divino test matrix

| Test area | Required cases |
|---|---|
| Collection | Valid, invalid, unavailable, duplicate, unsupported sources |
| Licensing | Approved, denied, unknown, conflicting and revoked licenses |
| Normalization | Equivalent inputs, malformed HTML, character encoding |
| Rendering | Missing fonts, assets, crashes, timeouts, empty pages |
| Isolation | Unauthorized network access, local files, resource exhaustion |
| Signals | Threshold boundaries, missing elements, intentional exceptions |
| Research map | Missing, duplicate, renamed and deferred findings |
| Annotation | Invalid responses, timeout, judge unavailability, stale results |
| Dataset build | Deterministic versioning, invalid rows, partial writes |
| Splits | Template relatives, source-family leakage, near duplicates |
| Exports | Schema validity, tokenization, truncation, chat templates |
| Ledger | Tampering, missing records, interrupted writes |
| Training driver | Remote install, load, train, save, reload |
| Evaluation | Repeated runs, ties, missing results, evaluator drift |

### 21.1 Particularly important regression cases

The following cases deserve explicit acceptance tests:

1. A research note exists but is missing from the training map.
2. A research note appears twice.
3. A rubric threshold changes without a corresponding version update.
4. The judge is unavailable during a release build.
5. The source license changes after collection.
6. A previously accepted record is revoked.
7. Two visually identical templates appear in different data splits.
8. A screenshot renders successfully but is visually blank.
9. An accepted training record exceeds the model context limit.
10. A dataset build fails midway through export.
11. Rebuilding identical inputs produces different output hashes.
12. A historical non-compliant experiment is submitted as release evidence.

---

## 22. Il-Conduttore test matrix

| Test area | Required cases |
|---|---|
| Manifest parsing | Valid, malformed, incompatible and unknown versions |
| Principal isolation | Cross-principal state and permission leakage |
| Tool authorization | Allowed, denied, malformed and escalated operations |
| Filesystem | Traversal, symlink escape, unauthorized mutation |
| Network | Internal services, redirects, unauthorized destinations |
| Secrets | Redaction, logging, model-visible tool responses |
| State machine | Completion, failure, cancellation, timeout |
| Retries | Transient failures, duplicate effects, exhausted attempts |
| Provider integration | Disconnect, invalid response, truncation, rate limits |
| Context management | Long sessions, summaries, retained constraints |
| Persistence | Restart, recovery, incomplete records |
| Concurrency | Simultaneous jobs, cancellation races, resource conflicts |
| Budgets | Token, cost, time and tool-call limits |
| Auditability | Complete execution evidence and integrity |
| Migration | Historical manifests and permission-preserving upgrades |

### 22.1 Security acceptance cases

These are essential before exposing a harness to external users.

- An unauthorized operation is rejected even when requested by model output.
- A malicious tool result cannot grant new privileges.
- One session cannot inspect another session's workspace.
- An approval cannot be reused for a materially different action.
- Cancellation prevents subsequent tool execution.
- Context compression preserves active restrictions.
- An expired authorization cannot be silently refreshed.
- A failed external action with ambiguous status is reconciled before retry.
- Generated code cannot read server-side credentials.
- Execution limits cannot be increased by model-generated arguments.

---

## 23. Cross-project integration tests

The following should become permanent acceptance scenarios.

| Scenario | Expected result |
|---|---|
| Simple landing page | Valid responsive implementation |
| Dense dashboard | Readable and usable layout |
| Form with validation | Working valid and invalid states |
| Mobile navigation | Functional interaction at narrow viewport |
| Existing brand constraints | Required design tokens preserved |
| Missing external assets | Explicit handling without broken preview |
| Invalid model output | Structured rejection or bounded correction |
| Model provider failure | Recoverable failure without corrupted state |
| Malicious generated script | Isolated execution without unauthorized access |
| Verification failure | No false success status |
| Cancellation during refinement | No subsequent model or tool execution |
| Model rollback | Previous artifact remains operational |

---

# Part VII — Practical verification path

## 24. Stage 0 — Establish the repository baseline

Before changing either project, establish:

- Current commit identifiers.
- Working-tree state.
- Dependency lockfiles.
- Supported language and runtime versions.
- Existing test outcomes.
- Existing benchmark artifacts.
- Available training evidence.
- Outstanding migrations.
- CI configuration.
- Deployment configuration.
- Documented release gates.

The following commands are documented project entry points. **They have not been executed as part of this assessment.**

### Il-Divino

From the repository root:

```bash
uv run ruff check src tests
uv run pytest -q
uv run ildivino ledger verify
```

Inspect the available CLI contracts:

```bash
uv run ildivino --help
uv run ildivino pipeline --help
uv run ildivino pipeline research-complete --help
uv run ildivino train --help
uv run ildivino bench --help
```

### Il-Conduttore

From the Il-Divino repository root:

```bash
cd ../Il-Conduttore
uv run pytest -q
```

Additional linting, typing, integration, and packaging commands should be taken from Il-Conduttore's actual manifest rather than assumed.

**Exit criterion:** A recorded baseline showing which checks pass, which fail, which are skipped, and which important behaviors remain untested.

---

## 25. Stage 1 — Validate the data pipeline

The documented canonical command is:

```bash
uv run ildivino pipeline research-complete
```

For a release candidate requiring complete annotations:

```bash
uv run ildivino pipeline research-complete --require-annotations
```

The latter should only be run with the approved judge configuration and authorization for any resulting API usage.

The pipeline is documented to cover:

```mermaid
flowchart LR
    A[Validate research map] --> B[Snapshot research]
    B --> C[Render]
    C --> D[Recompute signals]
    D --> E[Refresh required annotations]
    E --> F[Build dataset]
    F --> G[Export training formats]
    G --> H[Record metadata]
```

### Verify the generated artifacts

Inspect the actual generated dataset version and confirm:

- Required research inputs are represented.
- Dataset provenance is complete.
- Annotation status is explicit.
- Export schemas are valid.
- Training records respect context limits.
- Dataset splits are uncontaminated.
- Generated drivers reference intended artifacts.
- Pipeline metadata maps to the correct dataset.
- Ledger verification passes.

Then verify the ledger:

```bash
uv run ildivino ledger verify
```

**Exit criterion:** An immutable dataset candidate with verified provenance, reproducibility, annotation status, and split integrity.

---

## 26. Stage 2 — Establish model baselines

### 26.1 Approved execution environments

The project explicitly prohibits model benchmarks, model training, and quantization on the local Mac.

Respect that boundary throughout.

| Operation | Environment |
|---|---|
| Unit tests and static checks | Local |
| Dataset processing | Local |
| Tokenizer measurement | Local |
| Schema validation | Local |
| Browser dataset rendering | Local permitted environment, appropriately isolated |
| Approved generation benchmarks | Authorized CLIProxyAPI route |
| Automated annotation | Authorized CLIProxyAPI route |
| Model training | Approved Colab T4/L4 |
| Model quantization | Approved remote environment only |
| Historical local MLX evidence | Excluded from release decisions |

The documented proxy endpoint is:

```text
http://localhost:8317/v1
```

Credentials must remain in environment configuration and must not be printed or committed.

### 26.2 Baseline procedure

1. Freeze the benchmark.
2. Freeze prompts and generation settings.
3. Record the approved model identifier.
4. Generate baseline outputs through the authorized route.
5. Render under fixed conditions.
6. Evaluate independently.
7. Retain raw outputs and evaluation evidence.
8. Produce a signed-off or otherwise approved baseline report.

**Important distinction:** An external DeepSeek baseline provides competitive context, but it cannot replace evaluation of the original untuned Inkling model when the objective is to determine whether Inkling fine-tuning helped.

That original-model comparison requires an authorized route capable of running the relevant model.

---

## 27. Stage 3 — Remote training smoke test

The documented export route is:

```bash
uv run ildivino train --export colab_script
```

Use the actual generated dataset version and generated driver configuration.

The available documentation references:

```text
data/processed/<version>/colab_text_train.sh
data/processed/<version>/colab_vision_train.sh
```

The drivers should be executed only in the approved remote environment.

### Smoke-test objectives

The smoke test should prove:

- Installation is reproducible.
- Dependency conflicts are resolved or explicitly understood.
- The intended model revision loads.
- The tokenizer matches the training template.
- Dataset rows are processed correctly.
- Labels and masking are correct.
- Loss is finite.
- Gradients are valid.
- The optimizer updates the intended parameters.
- Checkpoints can be saved.
- The adapter can be reloaded.
- Representative generation succeeds.

### Evidence to retain

The project documents the following evidence location:

```text
docs/experiments/evidence/
```

Retain hardware, package versions, model revision, dataset version, configuration, training metrics, and checkpoint-reload evidence.

Do not include historical non-compliant local evidence in any current release gate.

**Exit criterion:** A reproducible remote training lifecycle, not merely a notebook that reaches its final cell.

---

## 28. Stage 4 — Controlled training experiment

Once the smoke test has passed:

1. Select one text-generation model.
2. Freeze the approved dataset.
3. Establish the original-model baseline.
4. Choose one training configuration.
5. Record the full experiment configuration.
6. Execute remotely.
7. Export the trained artifact.
8. Reload in a clean approved environment.
9. Evaluate against the frozen benchmark.
10. Compare against the original model.

### Required experiment report

| Category | Required evidence |
|---|---|
| Identity | Experiment ID, source commits |
| Inputs | Dataset, research snapshot, rubric |
| Model | Base revision, tokenizer |
| Training | Hyperparameters, seed, effective batch size |
| Hardware | GPU and environment |
| Results | Training and validation metrics |
| Quality | Paired benchmark results |
| Reliability | Failure and invalid output rates |
| Resources | Runtime, memory, cost |
| Artifacts | Hashes and reload results |
| Decision | Promote, reject, or investigate |

**Exit criterion:** Evidence that the candidate improves the target behavior sufficiently to justify integration.

---

## 29. Stage 5 — Harness qualification

Validate Il-Conduttore with controlled provider responses before introducing expensive, variable model inference.

Test the runtime independently for:

- Manifest interpretation.
- Permissions.
- Structured actions.
- Budget enforcement.
- Cancellation.
- Recovery.
- Approval behavior.
- Artifact persistence.
- Trace integrity.
- Cross-session isolation.

Deterministic test doubles are appropriate for exercising provider failures and state transitions in isolated tests. They must not be treated as proof that a live model integration works.

Then execute equivalent scenarios against the approved real provider.

**Exit criterion:** The harness can complete, reject, fail, cancel, and recover tasks predictably without violating its security or resource boundaries.

---

## 30. Stage 6 — Integrated acceptance test

Use one frozen design task, for example:

> Create a responsive analytics dashboard for a fictional logistics business. Include a navigation area, key metrics, a shipment table, status filters, a mobile layout, and an accessible form for creating a shipment. Do not use external network resources.

The acceptance test should verify:

- Required content exists.
- The layout renders at multiple viewport sizes.
- Filters change visible results.
- Form validation works.
- Form submission performs the intended local behavior.
- Keyboard navigation is possible.
- There is no unauthorized external network activity.
- Source files are returned.
- The execution trace is complete.
- Resource budgets are respected.

Run the same scenario using:

1. The baseline model directly.
2. The trained model directly.
3. The baseline through Il-Conduttore.
4. The trained model through Il-Conduttore.

This isolates the contributions of training and orchestration.

**Exit criterion:** The integrated product demonstrates measurable utility beyond its individual components.

---

# Part VIII — Deployment architecture

## 31. A significant unresolved issue: production inference

**Priority: P0**

The currently documented infrastructure establishes routes for training, annotation, and approved generation benchmarks.

It does not, from the available evidence, establish a production-serving route for the fine-tuned Inkling artifact.

These are different problems.

| Environment | Appropriate role |
|---|---|
| Colab | Development and controlled training experiments |
| Local CLIProxyAPI | Approved development inference and evaluation |
| Production inference service | Authenticated, monitored model serving |
| Isolated browser workers | Safe execution and preview generation |
| Il-Conduttore runtime | Task orchestration and policy enforcement |

{{Colab should not be treated as a production inference service.|Colab should not be treated as a production inference service because notebook availability, session lifetime, compute allocation, and operational guarantees are not an appropriate foundation for a dependable user-facing application.}}

Before deploying the trained model, establish a separately approved serving route that:

- Supports the actual trained architecture.
- Can load the released adapter or merged artifact.
- Preserves tokenizer and template behavior.
- Meets latency and concurrency requirements.
- Provides predictable cost.
- Supports rollback.
- Complies with the repository's compute and evidence policies.

Until that route is authorized and tested, a live harness demonstration using an approved existing provider is possible in principle, but it would not establish production deployment of the trained Il-Divino model.

---

## 32. Recommended initial deployment topology

Avoid a large distributed platform initially.

A practical private-beta architecture is:

```mermaid
flowchart TB
    U[Authenticated user] --> A[API and task submission]
    A --> H[Il-Conduttore runtime]
    H --> Q[Job queue]
    Q --> W[Execution worker]
    W --> M[Approved inference endpoint]
    W --> B[Isolated browser worker]
    W --> S[Artifact storage]
    W --> D[Task and event database]
    B --> S
    A --> P[Isolated preview delivery]
    P --> S
    H --> O[Metrics and audit logs]
    W --> O
```

### 32.1 Minimum infrastructure

| Component | Initial recommendation |
|---|---|
| API | One authenticated service |
| Orchestrator | Il-Conduttore |
| Job execution | Bounded worker pool |
| Job persistence | Durable task store |
| Metadata | Relational database or equivalent durable store |
| Artifacts | Content-addressed object storage |
| Browser execution | Disposable isolated workers |
| Model inference | Separately approved endpoint |
| Authentication | Closed, authenticated access |
| Logging | Structured events with redaction |
| Monitoring | Task, cost, latency, failure and security metrics |

At low volume, the queue and task metadata can share infrastructure if the required concurrency and recovery guarantees are met.

Avoid Kubernetes, multi-region deployment, complex service meshes, and distributed training orchestration until operational measurements justify them.

---

## 33. Deployment environments

| Environment | Purpose | Access |
|---|---|---|
| Development | Static checks, datasets, component development | Developers |
| Experiment | Approved remote training and evaluation | Research operators |
| Staging | Complete integrated release candidate | Internal |
| Private beta | Realistic user workflows | Selected authenticated users |
| Production | Supported public or organizational use | Authorized customers |

### 33.1 Environment separation

Each environment should have its own:

- Credentials.
- Storage.
- Task database.
- Network policy.
- Cost limits.
- Model configuration.
- Retention settings.
- Release identifiers.

Production credentials should never be necessary to run an ordinary local unit test.

---

## 34. Release artifact and deployment process

A release should be defined by an immutable manifest, rather than a branch name or the current contents of a mutable model directory.

### Proposed release manifest

```yaml
release:
  id: <immutable-release-id>

source:
  il_divino_revision: <commit>
  il_conduttore_revision: <commit>

model:
  artifact: <immutable-model-reference>
  revision: <revision>
  checksum: <sha256>
  tokenizer_revision: <revision>
  chat_template_checksum: <sha256>

dataset:
  version: <dataset-version>
  checksum: <sha256>
  research_snapshot: <snapshot-hash>
  rubric_version: <version>

runtime:
  principal_manifest_version: <version>
  model_adapter_version: <version>
  browser_revision: <revision>
  execution_policy_version: <version>

evaluation:
  benchmark_version: <version>
  report: <artifact-reference>
  approval: <decision-reference>
```

This is a proposed artifact format, not a claim that either repository currently implements it.

### Release sequence

```mermaid
flowchart LR
    A[Immutable candidate] --> B[Static and contract checks]
    B --> C[Remote model qualification]
    C --> D[Staging integration]
    D --> E[Security acceptance]
    E --> F[Private canary]
    F --> G{Release gates pass?}
    G -->|Yes| H[Promote]
    G -->|No| I[Rollback]
```

The release manifest should make it possible to identify exactly which combination of model, harness, browser, policy, and dataset produced a specific user-facing result.

---

## 35. Observability

### 35.1 Operational metrics

At minimum, instrument:

| Metric | Operational purpose |
|---|---|
| Request count | Demand |
| Queued tasks | Capacity pressure |
| Successful completion rate | Reliability |
| Failed completion rate | Service health |
| Cancellation rate | User friction or latency |
| Time to first result | Responsiveness |
| End-to-end latency | User experience |
| Inference tokens | Cost and usage |
| Browser execution time | Rendering overhead |
| Refinement attempts | Model and verification quality |
| Budget exhaustion | Inefficient tasks |
| Permission denials | Policy effectiveness and abuse |
| Cost per successful task | Economic viability |

### 35.2 Quality metrics

Model quality needs separate monitoring:

- First-pass acceptance.
- Final acceptance after refinement.
- Human preference.
- Functional correctness.
- Prompt adherence.
- Accessibility regressions.
- Layout failure rates.
- Repeated visual patterns.
- Model refusal or malformed output rates.
- Suspected memorization.

### 35.3 Logging and privacy

Do not automatically retain every prompt, screenshot, source file, or tool response indefinitely.

The application may process confidential product designs, unreleased brand information, customer data, or private business logic.

Recommended controls:

- Explicit retention policy.
- Redaction before logging.
- User and workspace separation.
- Encryption appropriate to the storage environment.
- Access logging.
- Deletion mechanisms.
- Explicit permission before reusing user-generated material for training.

---

## 36. Rollback and incident handling

Rollback must cover more than the model.

| Failure | Rollback or containment |
|---|---|
| Quality regression | Restore previous approved model |
| Harness regression | Restore previous runtime |
| Principal incompatibility | Restore previous manifest |
| Browser regression | Restore pinned browser |
| Security incident | Disable affected capability |
| Provider outage | Pause affected queue or use an approved compatible route |
| Cost spike | Enforce circuit breaker |
| Dataset contamination | Withdraw affected release and trace descendants |
| Credential exposure | Revoke and rotate affected credentials |
| Corrupted release metadata | Reject deployment |

A rollback test should be performed before private beta.

**Acceptance criterion:** A known-good release can be restored without rebuilding the dataset, retraining the model, or reconstructing historical configuration manually.

---

# Part IX — CI/CD recommendations

## 37. Il-Divino CI

Recommended CI responsibilities:

| Trigger | Checks |
|---|---|
| Pull request | Lint, unit tests, schema validation |
| Signal change | Signal boundary tests and affected consumers |
| Rubric change | Version and annotation compatibility |
| Research change | Research-map validation and required refinement workflow |
| Renderer change | Deterministic rendering and isolation fixtures |
| Dataset schema change | Export and compatibility tests |
| Training-driver change | Static validation and authorized remote compatibility qualification |
| Release candidate | Dataset, ledger, model and benchmark evidence |

The CI system must not accidentally violate the project's compute restrictions.

In particular, a training-driver test should not download or execute a model on a prohibited machine merely because it runs under a test command.

## 38. Il-Conduttore CI

Recommended CI responsibilities:

| Trigger | Checks |
|---|---|
| Pull request | Static and unit checks |
| Manifest change | Schema and migration compatibility |
| Tool change | Authorization and argument validation |
| State-machine change | Transition, cancellation and recovery |
| Persistence change | Restart and migration behavior |
| Context-policy change | Constraint retention |
| Network-policy change | Unauthorized access tests |
| Release candidate | Live authorized provider integration and security acceptance |

## 39. Cross-repository CI

A small compatibility test should establish that supported releases work together.

Recommended combinations:

- Current stable Il-Divino contract against current stable Il-Conduttore.
- Candidate Il-Divino contract against stable Il-Conduttore.
- Stable Il-Divino contract against candidate Il-Conduttore.
- Both candidates together before coordinated release.

This prevents a change in one repository from silently invalidating the other.

The compatibility process should not require granting the public Il-Divino repository access to private harness internals.

---

# Part X — Delivery roadmap

## 40. Recommended implementation sequence

The following is a proposed delivery plan organized by dependency, not a verified estimate of remaining engineering effort.

```mermaid
flowchart TD
    A[Baseline audit and policy resolution] --> B[Dataset integrity]
    A --> C[Harness qualification]
    A --> D[Benchmark design]
    B --> E[Dataset candidate]
    D --> F[Approved model baselines]
    E --> G[Remote training smoke test]
    F --> H[Controlled training experiment]
    G --> H
    C --> I[Integration contract]
    H --> J[Candidate model]
    I --> K[End-to-end workflow]
    J --> K
    K --> L[Staging]
    L --> M[Private beta]
    M --> N[Production decision]
```

### Phase 1 — Establish engineering truth

**Objective:** Determine what actually works today.

- {{Audit both repositories.|Audit both repositories for implementation completeness, test coverage, active branches, dependency compatibility, open issues, and undocumented operational assumptions.}}
- {{Establish baseline checks.|Establish baseline checks for both repositories, recording exact failures and skipped checks rather than relying on historical impressions.}}
- {{Review experimental evidence.|Review experimental evidence and separate compliant, reproducible runs from historical or incomplete results.}}
- {{Resolve compute policy.|Resolve compute policy inconsistencies, especially Fireworks and the intended production-serving route.}}
- {{Freeze an initial benchmark.|Freeze an initial benchmark before further model optimization changes the target being measured.}}

**Deliverable:** A verified engineering baseline and release-blocker register.

### Phase 2 — Prove data integrity

**Objective:** Establish that the training corpus deserves to be trusted.

- Validate source permissions.
- Audit dataset samples.
- Implement or verify near-duplicate detection.
- Verify split integrity.
- Establish rendering reproducibility.
- Confirm annotation quality and freshness.
- Produce a dataset quality report.

**Deliverable:** An approved, versioned training dataset.

### Phase 3 — Prove training viability

**Objective:** Establish a supported, repeatable model lifecycle.

- Resolve dependency compatibility.
- Complete remote smoke training.
- Save and reload the artifact.
- Establish original-model baseline.
- Execute controlled fine-tuning.
- Compare independently.

**Deliverable:** A candidate model with reproducible evidence.

### Phase 4 — Qualify the harness

**Objective:** Establish predictable and safe agent execution.

- Validate principal independence.
- Verify manifest compatibility.
- Verify permissions and isolation.
- Exercise failure and recovery.
- Validate resource budgets.
- Establish execution tracing.
- Qualify the real provider adapter.

**Deliverable:** A harness release candidate with documented operational guarantees.

This phase can progress independently of most model training work.

### Phase 5 — Integrate and deploy privately

**Objective:** Deliver one complete user-facing workflow.

- Connect the approved model endpoint.
- Implement the domain integration contract.
- Execute generated code in isolation.
- Render and verify results.
- Return source and evidence.
- Instrument quality, latency, and cost.
- Exercise rollback.

**Deliverable:** A private, authenticated end-to-end deployment.

### Phase 6 — Establish production viability

**Objective:** Determine whether the system warrants wider deployment.

- Collect real user outcomes.
- Compare against existing alternatives.
- Measure cost per successful task.
- Investigate systematic quality failures.
- Validate security boundaries.
- Confirm capacity and recovery.
- Approve or reject wider release.

**Deliverable:** A data-supported production decision.

---

## 41. Suggested first 30-day plan

This is an illustrative sequencing plan. Actual duration depends on the implementation state, available reviewers, and approved compute capacity.

| Period | Primary work | Exit condition |
|---|---|---|
| Days 1–3 | Repository and evidence audit | Verified baseline |
| Days 4–7 | Dataset, licensing and leakage audit | Trustworthy dataset candidate |
| Days 5–10 | Benchmark preparation | Frozen evaluation protocol |
| Days 5–12 | Harness security and lifecycle qualification | Reliable bounded runtime |
| Days 8–12 | Remote training compatibility | Successful checkpoint reload |
| Days 13–17 | Controlled fine-tuning | Candidate artifact |
| Days 18–21 | Independent model evaluation | Promote or reject decision |
| Days 20–25 | Cross-project integration |