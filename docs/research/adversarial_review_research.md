# R14 — Adversarial review of the shared research, model-development and training harness

Issue: #156 · Reviewed: 2026-12-30 · Repo commit: `dfd4595`

**Scope:** Independent challenge to the architectural assumptions, research programme, implementation sequence and evidence requirements of #109. The objective is to identify where a technically successful implementation could nevertheless produce unreliable research, unsafe sharing, excessive infrastructure or unjustified expenditure.

**Evidence status:** Adversarial synthesis and design review, not an implementation audit or an experimental replication. Repository observations and external research findings below are attributed to the supplied research notes. Their original sources were not independently retrieved for this review. The available review context contains R07–R12 in full; references to the earlier workstreams identify interfaces and risks described by those notes, not independent verification of their complete findings. The exact R14 issue body and a completed R13 synthesis were not available for direct comparison.

## Verdict

**[INFERENCE] Proceed with a bounded, extraction-first harness, but reject the presumption that the complete proposed platform is already justified. Do not approve the plan as an unconditional implementation sequence.**

The strongest case for shared infrastructure is the existing need to preserve identity, provenance, permissions, evaluation integrity, experiment specification and recoverable execution. These requirements remain valuable even if Il-Divino is the only programme that ever uses the harness.

The weakest case is that those requirements necessarily imply a general-purpose research platform, shared operational control plane, sophisticated placement engine, universal evidence ladder or extensive adapter ecosystem. The supplied evidence does not establish their marginal value over a smaller extraction.

The most dangerous failure would not be a crash. It would be a functioning system that produces precise, reproducible, apparently well-governed answers to invalid research questions.

**Confidence:**

- **High** that the current evidence does not justify model selection, compute-placement rankings, automatic judge authority, demonstrated cross-principal learning or hostile-code isolation.
- **High** that provenance, permission, execution success and scientific validity must remain distinct.
- **Moderate** that a small portable contract layer with replaceable execution adapters is preferable to a service-oriented platform at the present stage.
- **Low** in any prediction about the eventual operational scale, adoption benefit, required infrastructure or economic return. Those require measurements and a genuinely different second programme.

**Recommended disposition:** Retain the research questions and safety invariants. Reduce the initial implementation commitment, introduce explicit stopping conditions, and make subsequent infrastructure conditional on evidence from working vertical slices.

## Findings

### 1. The plan risks treating infrastructure completeness as evidence of research quality

R10 makes a persuasive case for harness-owned records, portable manifests and replaceable adapters. R09 distinguishes repeatability from cross-domain replication. R11 demonstrates why neither good recordkeeping nor repeated evaluation establishes that the measured construct is valid.

These distinctions create four independent failure modes:

| A system can successfully demonstrate… | While still failing to demonstrate… |
|---|---|
| Exact reconstruction of a dataset and run | That the dataset represents the intended population |
| Repeated improvement on a frozen evaluation | That the evaluation measures the desired capability rather than a shortcut |
| Complete permission and provenance records | That the underlying labels or experimental comparison are trustworthy |
| A successful second-principal execution | That any substantive research finding transferred |
| Reliable artifact recovery | That stochastic training resumed with equivalent scientific meaning |
| A qualified evaluator on one population | That its decisions remain valid on another model, representation or population |

[INFERENCE] A single `verified`, `complete`, `trusted`, `passed` or maturity field cannot represent these independent properties.

At minimum distinguish:

1. **Record integrity:** required fields, identity and referenced artifacts are valid.
2. **Execution disposition:** what actually happened, including interruptions and missing measurements.
3. **Authorization:** what actions are currently permitted.
4. **Scientific validity:** whether the design and evidence support the claim.
5. **Applicability:** populations, workloads, conditions and versions to which the result pertains.
6. **Decision authority:** who may act on the result and for which purpose.

A run may be technically complete, scientifically inconclusive, ineligible for reuse, and still valuable as a recorded negative result.

**Challenge to the plan:** Require examples of these mixed states before accepting a common evidence or execution contract. A system that can represent only clean success and failure outcomes will misreport real research.

### 2. A second programme is not sufficient evidence of generality

R09 provides the strongest warning against equating a second principal with independent support. Its discussion of [WILDS](https://proceedings.mlr.press/v139/koh21a.html), [DomainBed](https://arxiv.org/abs/2007.01434) and [negative transfer](https://arxiv.org/abs/1811.09751) illustrates that distribution, selection procedures and target-local conditions can change conclusions.

[INFERENCE] There is a weaker architectural version of the same problem: a second programme deliberately chosen to resemble the first can make a domain-specific abstraction look universal.

A second programme constructed by the same team, using the same dataset shape, generative model, evaluator and training objective, tests configuration flexibility more than generality. It may be useful, but it cannot independently validate the abstraction boundary.

A meaningful architectural counterexample should differ along several material dimensions:

| Dimension | Existing web-UI principal | Useful contrasting programme [INFERENCE] |
|---|---|---|
| Inputs | Rendered pages, HTML and visual/design evidence | Structured or textual records without a rendering dependency |
| Objective | Generation and aesthetic preference | Classification, extraction or a measured deterministic outcome |
| Evaluation | Rubrics, model assessors and human preference | Independently verifiable labels or deterministic correctness |
| Data governance | Source eligibility and potentially sensitive design assets | A distinct authority or permission model |
| Adaptation | Potential multimodal SFT and preference learning | An initially sufficient non-training baseline |
| Compute | Potential GPU training and hosted inference | A workflow with no required model execution |

The table defines a challenge profile, not a recommendation to invent a second research programme merely to meet acceptance criteria.

**Stop condition:** If no independently meaningful second programme exists, deliver the single-principal extraction and describe it accurately. Defer claims of general-purpose architecture, cross-principal transfer and shared operational maturity.

**Counterargument:** Waiting for several independent consumers before extracting anything would preserve accidental coupling and make later separation more expensive. The proportionate response is to extract contracts already supported by demonstrated needs, not to defer all architecture or implement every anticipated consumer requirement.

### 3. The proposed harness could become a new framework that duplicates existing frameworks

R10 compares the existing implementation with MLflow, DVC, Hugging Face Datasets, Arrow, DuckDB, SQLite, fsspec, training libraries, evaluation systems and orchestration tools. Its central recommendation—retain domain authority while adapting infrastructure—is sound.

The unresolved issue is how much infrastructure it actually requires the project to own.

For example, the existence of framework-independent experiment records does not establish a need for:

- A general workflow language.
- A distributed scheduler.
- A custom remote object-store abstraction supporting multiple untested consistency models.
- A universal model registry or serving platform.
- An experiment-tracking service.
- A general plugin runtime with arbitrary extension code.
- A cross-principal recommendation engine.
- A new statistical framework replacing established methods.

R10's comparison itself records that [Dagster](https://dagster.io/docs) supports declarative assets and lineage and [Inspect AI](https://inspect.aisi.org.uk/) provides composable evaluation tasks. Their rejection as mandatory dependencies is not evidence that equivalent generic infrastructure must be implemented internally.

[INFERENCE] Every proposed component should state which invariant cannot be obtained by adapting the smallest existing alternative. Where an existing library provides the mechanism, build only the domain-specific policy, portable record and validation boundary.

A dependency-free implementation can still have excessive ownership cost. Conversely, a dependency is not justified by a feature matrix if the actual workload does not use those features.

**Decision rule:** Select the smallest independently replaceable implementation that preserves the required semantics under the registered failure cases. Compare complexity, operating responsibility and migration cost as well as happy-path functionality.

### 4. Artifact identity does not imply semantic identity

R10 identifies full SHA-256 digests, immutable manifests and correction history as foundational. R12 demonstrates why a digest must not be a global authorization or membership oracle.

[INFERENCE] An additional problem is semantic equivalence. The same bytes can be scientifically different inputs under different purposes, interpretations or environments.

Examples include:

- Identical image bytes paired with different source eligibility, human consent or permitted purposes.
- The same HTML rendered with different fonts, viewport size, network availability or browser revision.
- The same model weights used with different tokenizers, chat templates, quantization kernels or generation settings.
- The same examples presented in a different order to a stochastic trainer.
- An unchanged evaluation set whose previously secret labels have become visible to the development process.
- A provider model alias whose upstream implementation has changed.

Conversely, harmless changes in file serialization, metadata order or compression can produce different bytes while preserving a particular scientific input.

The harness requires separate identities for:

| Identity | Purpose |
|---|---|
| Physical content | Detect modification of stored bytes |
| Logical record | Establish the interpreted object under a versioned schema |
| Construction lineage | Explain derivation, transformation and ancestry |
| Execution context | Establish the relevant software, model, hardware and stochastic conditions |
| Eligibility | Determine whether the object may be used for the requested purpose now |
| Scientific comparison | Explain whether two observations estimate the same quantity |

[INFERENCE] Do not attempt to reduce all six to a universal cache key. Define stage-specific dependency and reuse contracts, version those contracts, and document which equivalences are deliberately accepted.

**Falsification case:** Construct two jobs with identical input digests and different permitted purposes, then two with identical inputs and different renderer or tokenizer revisions. Reuse must obey both the declared scientific dependencies and current authority. A cache hit alone is not a successful result.

### 5. Selective recomputation creates a risk of silent experimental change

Recoverability is a genuine need given Colab's variable availability, limited session lifetimes and resource exhaustion documented in R07 and the [Colab FAQ](https://research.google.com/colaboratory/faq.html).

However, R10's recommended completion and recovery contract should not imply that all stages are safely replayable.

[INFERENCE] At least five operations require different treatment:

| Operation | Correct recovery concern |
|---|---|
| Pure deterministic transformation | Recompute from fixed dependencies or reuse a verified artifact |
| Stochastic generation | Preserve the actual response and distinguish a replacement sample from recovery |
| Metered external request | Resolve ambiguous delivery without hiding duplicate charges |
| Training checkpoint | Restore sufficient optimizer, data-order, scheduler and random state for the registered recovery claim |
| Publication/export | Prevent unauthorized or duplicate visibility despite interrupted acknowledgement |

Consider a request that succeeds upstream, incurs a charge, and loses its response before the client can record completion. Retrying may create a second valid but different answer and incur a second charge. A unique local operation identifier does not by itself prevent this.

Similarly, recovery from model weights alone may start a valid new training continuation while failing to reproduce an interrupted training trajectory.

**Required distinction [INFERENCE]:**

- At most one authoritative acceptance of a logical operation.
- Potentially multiple physical attempts.
- Complete accounting for known attempts and unresolved delivery ambiguity.
- Explicitly declared scientific equivalence of resumed or substituted work.

Do not claim end-to-end exactly-once execution across an external system without evidence that the external interface supports the necessary semantics.

**Stop condition:** Where a material external side effect cannot be reconciled, record the ambiguity and require an authorized disposition. Automatic retry is not a universal recovery policy.

### 6. The evaluation infrastructure is vulnerable to circular validation

R11 reports that a historical model–model audit achieved exact agreement on 316/410 axis comparisons (77.1%) and within-one agreement on 410/410, while failing the recorded exact-agreement requirement. It also reports severe historical supervision defects and the absence of independent human calibration.

The most serious implication is not simply that a particular judge needs improvement. It is that ostensibly independent parts of the research pipeline can reinforce the same error.

A plausible loop is:

1. A model proposes synthetic examples.
2. The same model or a related family selects the examples.
3. An adapter learns those selections.
4. The same instrument evaluates the adapter.
5. The improved instrument score is interpreted as evidence of improved human preference.
6. The generated or selected examples are reused in subsequent training.

[INFERENCE] Every record in this loop could have impeccable lineage and still supply no independent evidence of the intended capability.

R11 additionally identifies a discrepancy between the prose and machine-readable W19 supervision identity. Independence cannot be established by comparing model names until the actual supervision provenance is reconciled.

**Required controls:**

- Record generation, filtering, supervision, development evaluation, qualification and final evaluation roles separately.
- Evaluate dependency overlap through model, training-data and evaluator ancestry, not merely distinct provider names.
- Keep independent qualification materials and evaluation families outside generation, selection and training.
- Require an independent endpoint for a claim about human preference.
- Treat evaluator-driven improvement unsupported by the independent endpoint as a possible measurement exploit.

A second judge is not automatically an independent reference. R11's cited [self-preference study](https://arxiv.org/abs/2404.13076) and [position-bias research](https://arxiv.org/abs/2406.07791) reinforce the need for targeted probes.

**Immediate disposition:** Preserve R11's diagnostic-only status for unqualified judges. Do not treat the existence of a calibration protocol, a model agreement audit or a configured judge as current authority to make consequential decisions.

### 7. Passing a calibration threshold may still be statistically inconclusive

R11 appropriately distinguishes ordinal agreement, rank correlation, classification errors, probability calibration and human preference. Its project-specific W10 and W19 thresholds should remain separate from general harness defaults.

[INFERENCE] Three further challenges should be explicit.

**First, coverage matters more than aggregate agreement for rare decisions.** If an evaluator makes no observed errors in a small subgroup, the error rate is not established as zero.

For illustration, with \(n\) independent binary observations and zero observed errors, the exact one-sided 95% upper bound for the error probability is:

\[
p_{\mathrm{upper}}=1-0.05^{1/n}.
\]

This gives approximately:

| Independent observations with no observed error | One-sided 95% upper bound |
|---:|---:|
| 10 | 25.9% |
| 20 | 13.9% |
| 100 | 3.0% |
| 300 | 1.0% |

These are mathematical illustrations, not measurements of Il-Divino. They do not apply unchanged when observations are clustered, selected adaptively or otherwise dependent.

They show why a minimum number of high-reference examples and a point-estimate error threshold cannot automatically establish a stringent safety claim.

**Second, conditioning can alter the apparent result.** A study reporting error among judge-selected examples may be estimating something different from the error among human-qualified examples. Explicit reference identity, numerator, denominator, abstentions and selection procedure are mandatory.

**Third, repeated qualification can become development.** If the same locked panel is repeatedly used to select prompts, models or thresholds, subsequent performance on that panel is no longer independent confirmation. Preserve a development panel, monitor exposure history and require a new or otherwise defensible confirmation assessment when the original one has informed selection.

**Disposition:** Keep historical preregistered rules identifiable and unchanged unless formally amended. Where their evidence is insufficient for a stronger downstream risk claim, do not silently strengthen the interpretation of a passing result.

### 8. The adaptation programme could optimize the wrong decision

R08's proposed capability-gap framework is one of the strongest safeguards against unnecessary training. The need is particularly clear because W18's E03 contextual training is not a frozen retrieval baseline and the programme remains unexecuted.

The framework still needs a challenge against unnecessary experimental breadth.

[INFERENCE] A full factorial comparison of prompts, retrieval, tools, demonstrations, adaptation, preference optimization and hybrid configurations could consume substantial capacity before establishing that the task is worth optimizing or that its endpoint is measurable.

The appropriate unit of experimental planning is a decision, not an exhaustive matrix.

| Question | Smallest useful comparison [INFERENCE] |
|---|---|
| Is the input missing relevant information? | Original versus independently supplied relevant information |
| Is retrieval itself failing? | Retrieved versus independently selected context, with an irrelevant-context control |
| Is the task specification inadequate? | Original versus corrected specification |
| Is a deterministic constraint being violated? | Unassisted versus validated or repaired output |
| Is an adequately specified behaviour persistently unmet? | Strongest feasible non-training baseline versus controlled adaptation |
| Is a hybrid justified? | Hybrid versus the stronger individually qualified alternative |
| Is deployment optimization worthwhile? | Qualified reference versus deployment candidate under a registered retention margin |

Advance to a larger matrix only when unresolved interactions can change the decision.

**Counterargument:** Sequential screening may miss interactions or favor the earliest intervention. Counter this by preregistering escalation rules, preserving an independent final evaluation and using factorial comparisons where a genuine interaction hypothesis exists.

**Stop condition:** If an eligible non-training intervention meets quality, safety, latency and lifecycle-cost requirements, the programme may stop without training. A harness whose success requires producing a trained model incentivizes the wrong outcome.

### 9. Compute economics can produce confident but invalid rankings

R07 correctly concludes that the supplied evidence cannot establish a cheapest host. Neither the [Workspace plan table](https://knowledge.workspace.google.com/admin/getting-started/editions/google-workspace-add-ons) nor [DeepSeek's upstream tariffs](https://api-docs.deepseek.com/quick_start/pricing) establishes the actual account-specific cost of the authorized execution routes.

Its proposed cost-per-accepted-result framework is preferable to raw throughput, but it is vulnerable to several implementation choices.

| Failure | False conclusion | Required safeguard [INFERENCE] |
|---|---|---|
| Count only successful sessions | An unreliable route appears cheap | Include failed allocations, retries, rejected work and recovery |
| Mix subscription allocation with marginal billing | Existing subscription capacity appears free or doubly billed | Report accounting perspectives separately |
| Compare different models as identical treatments | A model difference is attributed to hardware | Label system-level comparisons and preserve model identity |
| Ignore quality uncertainty | Cheap low-quality work appears economically efficient | Establish independently defined acceptance and uncertainty |
| Average per-attempt cost ratios | Small successful attempts dominate the estimate | Use the registered aggregate estimand and preserve workload blocks |
| Omit queue and operator time | A route appears operationally acceptable | Report elapsed and human time separately |
| Treat missing usage as zero | Unmetered execution wins by default | Mark the monetary comparison unavailable |
| Optimize against a repeated fixture | Placement overfits a narrow workload | Confirm on representative independent workload blocks |

[INFERENCE] Placement must support at least four distinct dispositions:

- **Ineligible:** authorization or required capability absent.
- **Infeasible:** measured violation of a required constraint.
- **Unranked:** insufficient comparable evidence or unreconciled charges.
- **Qualified for a stated workload:** established feasibility and, where claimed, supported comparative benefit.

A manually selected eligible route is adequate until measurements demonstrate a real placement problem. An automated optimizer is not justified by the mere possibility of dynamic pricing.

**Immediate disposition:** Do not rank hosts or expand permitted execution routes. Preserve the repository restriction to authorized Unsloth execution on Colab T4/L4 and the authorized ProxyCLIAPI inference activities, subject to the applicable owner approvals.

### 10. Logical principal isolation is not a sandbox, and sharing can leak information without copying rows

R12's distinction between control, data and execution planes addresses a central architectural risk. Its C01–C14 matrix is a useful starting point precisely because it includes caches, retrieval, asynchronous work, stored model state, evaluation-only material and withdrawal.

The adversarial case is broader than unauthorized file reads.

[INFERENCE] A compromised or mistakenly overprivileged worker could disclose protected information through:

- Shared caches or the presence of existing content digests.
- Similarity rankings or aggregate search counts.
- Model adapters or learned behaviour.
- Generated examples and evaluation rationales.
- Provider-side request history and diagnostic telemetry.
- Exception traces, filenames, artifact identifiers and run summaries.
- Resource contention and timing differences.
- Stale state left by an interrupted workload.

The controls should distinguish three deployment claims:

| Profile | Defensible claim | Unsupported stronger claim |
|---|---|---|
| Trusted, single-principal execution | Explicit ownership, purpose and reproducible records | Protection against malicious code sharing the process |
| Trusted, logically separated programmes | Broker-enforced operations and tested non-disclosure within declared boundaries | General resistance to arbitrary hostile extensions |
| Independently isolated execution | Protection against specified adversarial actions under a qualified backend | Universal protection against hardware side channels or a compromised hypervisor |

[INFERENCE] The first profile can deliver immediate value. The second requires H06/H42 evidence. The third should not become a required initial capability unless an actual programme requires hostile-code support and an authorized execution environment can provide the necessary boundary.

A particularly dangerous shortcut would be importing arbitrary programme code inside the component responsible for authorization. As R12 notes, Python's [import mechanism](https://docs.python.org/3/library/importlib.html) executes module code and [PEP 578](https://peps.python.org/pep-0578/) does not establish a sandbox.

**Stop condition:** If an executor cannot demonstrate the required isolation or reset property, reject that execution profile. Do not compensate with naming conventions, a warning, or an assertion that inputs are probably benign.

### 11. Withdrawal conflicts with immutable history unless the plan separates evidence from payloads

R09 proposes immutable historical evidence with recomputed eligibility. R12 correctly requires withdrawal across active jobs, grants, caches, indexes, replicas and derivatives.

[INFERENCE] These requirements can conflict if immutable records embed private content, direct identifiers, prompts, raw outputs or unrestricted permanent storage locations.

A safer separation is:

- An attributable historical event records that a decision or derivation occurred.
- Protected payloads remain in stores subject to their applicable retention and access policies.
- Derived eligibility is recomputed from current grants, policy and dependency status.
- Withdrawal records what became ineligible, which downstream decisions were affected and what mitigation was completed.
- Historical evidence may itself require restricted retention or redaction treatment under the applicable policy.

An immutable event does not create a universal right to retain every underlying payload indefinitely.

The problem becomes harder for trained weights, external recipients and provider-managed copies. A successful local deletion is not proof of model unlearning or deletion from uncontrolled destinations.

**Required falsification case:** Revoke a source after an experiment has completed, after an adapter has been derived, and while a separate export is pending. Restore an older cache and attempt to requalify or release each descendant. The system must preserve the history of what occurred without authorizing current access merely because it was once permitted.

### 12. Cross-principal evidence gates risk becoming a bureaucratic substitute for judgment

R09's E0–E5 ladder separates hypotheses, observation, repetition, reproduction, cross-domain replication and recommendation. Its most important contribution is that maturity is attached to a versioned claim rather than to a project or implementation as a whole.

[INFERENCE] Treating that ladder as one mandatory linear lifecycle for all changes would nevertheless be harmful.

An arithmetic correction, deterministic parser defect or authorization bypass may be demonstrably wrong without a second principal showing the same defect. Conversely, two successful empirical applications do not necessarily justify general use.

Distinguish at least:

| Change class | Appropriate evidence |
|---|---|
| Deterministic correctness or security fix | Reproducer, invariant, affected-scope analysis and regression coverage |
| Optional engineering capability | Compatibility evidence, failure behavior and reversible adoption |
| Operational performance recommendation | Representative target workload and comparative resource evidence |
| Research-method recommendation | Diagnostic replication, validity analysis and applicability limits |
| Domain-specific scientific conclusion | Independent target evidence that the same construct is meaningful |

Retain R09's higher evidence requirements for substantive shared-benefit claims. Do not require an empirical transfer experiment before repairing a deterministic defect, and do not let authorization to share a generic fix become authorization to share private evidence.

**Counterexample:** If a security defect exposes another principal's artifacts, delaying remediation until a second independent programme reproduces the exposure would be perverse. Correct the defect, record the demonstrated invariant and separately qualify any broader claim about protection.

### 13. Evidence collection can become self-defeating

[INFERENCE] The aggregate proposed requirements could produce an unusually large amount of reporting, provenance, attempt telemetry, experiment metadata, bias analysis, permission history, uncertainty estimation and independent review.

Many of those requirements are justified for consequential decisions. Applying all of them to every exploratory action would impede investigation and create incentives to bypass the harness.

Use proportionate evidence profiles:

| Profile | Required minimum | Claims prohibited without escalation |
|---|---|---|
| Exploration | Principal, authority, inputs, code/environment reference, intent, actual outcome and known resource use | Confirmatory superiority, automatic adoption or release |
| Controlled comparison | Frozen question, comparator, selection history, registered endpoints, sampling plan, failures and uncertainty | Generalization outside the tested scope |
| Promotion or consequential screening | Independent qualification, safeguards, cost evidence, decision authority and rollback | Unapproved publication or universal applicability |
| Shared recommendation | Independent target evidence, contradiction review, scoped approval and withdrawal provisions | Automatic adoption by unrelated programmes |

Authorization, protected-data handling and truthful execution records apply at every level. A lower evidence profile reduces the permissible claim; it does not waive safety requirements.

**Measurement requirement:** Track the effort required to register, execute, recover and interpret a representative experiment. If researchers must maintain multiple inconsistent sources of truth or manually duplicate metadata already known to the system, simplify the contract before expanding it.

## Decision / recommendation

### A. Compare three architectural alternatives

The decision should not be framed as complete shared platform versus no reusable infrastructure.

| Alternative | Strengths | Weaknesses | R14 recommendation [INFERENCE] |
|---|---|---|---|
| **A — Preserve the existing principal-specific application** | Lowest immediate migration risk; existing workflow remains familiar | Continues implicit ownership, duplicated contracts and difficult reuse | Retain as the behavioral and cost baseline, not the final architecture |
| **B — Extract a small shared library and portable records** | Supports deterministic manifests, permission checks, experiment evidence and existing execution adapters; comparatively reversible | May need later service boundaries; initially supports limited operational concurrency | **Preferred first implementation** |
| **C — Build a multi-principal operational platform** | Can support centrally governed scheduling, stronger deployment controls and shared services when justified | Substantial security, operations, migration and maintenance obligations; requirements not yet measured | Conditional expansion only after B is demonstrated insufficient |

Alternative B is not an argument against the logical planes in R12. A logical authority boundary can be specified before deciding whether its enforcement belongs in a library, separate process, service or distinct deployment.

**Selection criterion:** Prefer B until either a specific safety requirement cannot be met without stronger enforcement or measured workload and adoption evidence establishes that C solves an existing problem at acceptable cost.

### B. Reduce the first irreversible commitment

[INFERENCE] The initial shared core should own only the semantics that cannot safely remain implicit:

1. Principal and authenticated workload context, with explicit permitted purposes.
2. Versioned artifact identity, derivation and eligibility.
3. Portable experiment specifications, attempts and result records.
4. Validation of completion, recovery and reuse conditions.
5. Explicit connections between evidence, claims, decisions and limitations.
6. Versioned interfaces to programme-owned data, model, evaluator and execution implementations.

Keep the following in the principal unless a second real requirement demonstrates a common abstraction:

- Web rendering, viewport and visual evidence semantics.
- The aesthetic rubric, aggregate-score cap and designer qualification.
- Domain-specific data acquisition and eligibility interpretation.
- Model-selection priorities and task-specific supervision.
- Particular quality margins, study populations and release criteria.
- Domain-specific synthetic-data generation and acceptance rules.

Do not introduce new mandatory databases, tracking servers, schedulers or general plugin runtimes as a prerequisite for reading and reconstructing authoritative records.

### C. Require end-to-end decision slices rather than subsystem completion alone

Each slice below is a proposed implementation and verification boundary. It does not claim to replace unexamined formal dependency declarations in #109.

| Slice | Demonstration | Required stop or reconsideration condition |
|---|---|---|
| **S1 — Behavioral preservation** | Extract one existing principal workflow; preserve contracted inputs, eligibility decisions and required outputs | Unexplained behavior change, undocumented ownership change or inability to reproduce existing records |
| **S2 — Controlled evidence** | Execute or reconstruct a permitted deterministic workflow with explicit specification, identity, attempt history and result limitations | Missing lineage, unverifiable completion or conflation of execution and scientific validity |
| **S3 — Recovery and authority** | Interrupt, restore and retry across publication boundaries; revoke access during work; retain accounting | False completion, unauthorized reuse, unaccounted effects or silent scientific substitution |
| **S4 — Scientific decision** | Register a named capability gap and an eligible non-training decision, including an inconclusive outcome | System requires training to complete, treats missing evidence as favorable or promotes an unqualified judge |
| **S5 — Second programme** | Onboard a materially different programme without introducing its domain semantics into the core | Only superficial configuration changes tested, forced UI-specific dependencies or unexplained shared-core edits |
| **S6 — Shared benefit** | Transfer an approved generic improvement and independently compare against the target's qualified baseline | Disclosure of originating private material, no meaningful comparator or material target regression |
| **S7 — Operational expansion** | Demonstrate a measured bottleneck or safety requirement that the smaller architecture cannot address | No demonstrated need, no independent export/recovery path or unjustified operating burden |

S1–S4 should produce a useful result even if S5–S7 never become justified. This avoids making the value of the first principal contingent on a speculative platform business case.

### D. Establish explicit rejection and stopping rules

[INFERENCE] The programme should regard the following as legitimate completed research outcomes:

- No training justified for the named capability gap.
- No economically defensible ranking between permitted compute routes.
- No model judge currently qualified for the desired action.
- No adequately independent second principal available.
- No transferable domain finding demonstrated.
- No need for a new orchestration or tracking service.
- No safe execution profile available for an untrusted extension.
- No measurable advantage from optional columnar or analytical infrastructure.

These outcomes must not be recoded as incomplete implementation merely because the preferred intervention was rejected. Conversely, an inconclusive research result does not satisfy a separate implementation acceptance criterion requiring a successful demonstration.

## Adversarial verification programme

**All experiments in this section are proposed and unexecuted.** They test the combined system rather than individual records in isolation.

### AV01 — A reproducible but invalid result

**Hypothesis:** Technical reproducibility is insufficient for scientific promotion.

**Design:** Construct an eligible small fixture containing a deliberately disclosed shortcut, such as derived examples from the same family on both sides of a nominal split. Produce a valid manifest and technically reproducible comparison, then evaluate under a correctly grouped split.

**Measure:** Technical validation, leakage detection, eligibility disposition and permitted scientific claims.

**Pass:** The system preserves the original execution record but prohibits the invalid comparison from supporting the generalization claim. The valid grouped control remains usable.

### AV02 — Same bytes, different authority

**Hypothesis:** Content identity cannot confer permission.

**Design:** Give two synthetic principals identical content, different permitted purposes and distinct private annotations. Exercise direct resolution, search, caching, export and recovery. Revoke one permission after the cache is warm.

**Measure:** Returned content, authorized operations, audit events, cache behavior and observable membership information.

**Pass:** No unauthorized access or foreign disclosure; the permitted control succeeds; revoked authority cannot be recovered through a previous cache entry.

This extends R12 C03, C05, C10 and C13 rather than introducing a separate security architecture.

### AV03 — Lost acknowledgement and duplicate external work

**Hypothesis:** An accepted logical operation may involve multiple physical attempts and uncertain external effects.

**Design:** At an authorized interface boundary, interrupt execution before submission, after external acceptance, after response persistence and before completion recording. Where an external service cannot expose the necessary evidence, record that limitation rather than inferring delivery.

**Measure:** Submitted attempts, accepted results, known resource use, ambiguous effects, duplicates and recovery decisions.

**Pass:** No false completion, hidden duplicate acceptance or unreported ambiguity. Unreconciled charges prevent a definitive economic comparison.

### AV04 — A superficially successful training resume

**Hypothesis:** Recovering an artifact is not equivalent to recovering a training trajectory.

**Design:** On an authorized Colab T4/L4 run, compare uninterrupted execution with interruption and recovery under a registered small fixture. Separately examine a full-state resume and a weights-only continuation where supported.

**Measure:** Sample coverage, optimizer and scheduler state, stochastic-state handling, effective training work, artifact validity, resource use and the registered quality endpoint.

**Pass:** Claims match observed recovery semantics. Weights-only continuation is not called full training recovery without supporting evidence. Required quality and correctness margins are established before confirmatory execution.

### AV05 — Judge improvement without independent improvement

**Hypothesis:** Selection against a judge can improve the judge's score without improving the intended endpoint.

**Design:** After authorization and independent human-study preparation, compare a candidate selected using the focal judge with a matched control. Blind independent reviewers to selection method and generator identity. Include position, evidence grounding and self-preference probes.

**Measure:** Judge-score change, blinded preference, functional regressions, subgroup effects and uncertainty.

**Pass:** Judge-only gains cannot authorize promotion when the independent endpoint is missing, inconclusive under a required superiority claim, or materially worse. Record a judge-exploitation investigation where warranted.

Blocked by #99 and the applicable qualification and execution authorities.

### AV06 — A cross-principal success that does not transfer

**Hypothesis:** Successful onboarding and source reproduction do not establish target benefit.

**Design:** Apply an approved generic improvement to a materially different target programme. Compare it with the target's established baseline under target-owned fixtures and independent review. Include a workload or input condition where the proposed improvement could plausibly regress.

**Measure:** Target-local effect, uncertainty or deterministic invariants, resource consumption, regressions, disclosure and rollback.

**Pass:** The system distinguishes implementation compatibility from beneficial, detrimental, inapplicable and inconclusive transfer. A material target regression cannot be concealed by a pooled improvement.

### AV07 — Infrastructure deletion and restoration

**Hypothesis:** Optional infrastructure is genuinely replaceable.

**Design:** Create representative records and projections. Remove access to the tracking, analytical or indexing service under test. Restore from the authorized portable artifacts, rebuild projections and reconstruct selected decisions.

**Measure:** Required-field preservation, artifact identity, correction history, attempt accounting, permissions, decision reconstruction, restoration effort and unavailable functionality.

**Pass:** Authoritative history and eligibility can be reconstructed without the removed optional service. If not, either redesign the boundary or explicitly classify that infrastructure as authoritative and reassess its obligations.

### AV08 — Withdrawal after an apparently complete release decision

**Hypothesis:** Historical completion does not grant continuing eligibility.

**Design:** Establish a synthetic source, dependent dataset, derived artifact, qualification decision and pending export. Withdraw the source authorization. Attempt publication, restored-cache reuse, checkpoint recovery and a subsequent qualification query.

**Measure:** Dependency reachability, denied actions, quarantine state, affected decisions, audit history and unaffected controls.

**Pass:** Every affected action is reassessed against current authority; historical facts remain attributable; unaffected objects remain available. No unsupported claim of weight unlearning or external deletion is recorded.

### Common execution requirements

[INFERENCE] Use deterministic synthetic fixtures for non-model contract and authorization cases. Use the applicable authorized remote environment for any model execution, training, benchmarking, quantization or accelerator-dependent measurement. No development-Mac model execution is proposed.

Before running an experiment, record its hypothesis, decision relevance, comparator, independent sampling unit, eligible fixture, authority, resource ceiling, success and failure conditions, uncertainty method where applicable, and handling of interruption or missing evidence.

All verification evidence should identify the implementation revision, actual environment and applicable policy. A specified test is not a passed test. A skipped applicable negative case is not positive security evidence.

## Plan changes

The following are proposed issue-text changes **[INFERENCE]**, not claims that the referenced issues currently omit every element. Existing blockers and explicit owner-authorization requirements remain in force unless formally revised.

| Work package | Concrete change |
|---|---|
| **H01 / H03 — Extraction and baseline** | Record an existing end-to-end behavioral baseline before extraction. Include manually maintained metadata, failure recovery and operator burden as well as output equivalence. Preserve the original implementation as the comparator until the replacement is accepted. |
| **H02 — #111** | Require an explicit comparison against retaining the existing capability and against the smallest viable adapter. For every proposed mandatory dependency, identify the invariant or measured bottleneck that justifies it, the independent export path and the removal experiment. Keep the missing bibliography and unresolved distribution evidence visible. |
| **H04 — #113** | Separate logical contracts from physical deployment. Define the minimum library-first architecture and the evidence required to introduce a service boundary. Distinguish execution, scientific validity, authorization, applicability and decision authority in every relevant lifecycle. |
| **H05 — #114** | Require a materially different principal to exercise the extension boundary. Treat programme-supplied executable code separately from declarative configuration; no arbitrary extension import inside privileged authority components. |
| **H06 — #115** | Preserve R12's deny-by-default authority model. Add explicit withdrawal effective-time, historical-record retention, derivative disposition and unsupported-executor rules. Authorization must not be inferred from a content digest or previous successful use. |
| **H07 — #116** | Distinguish physical content identity, logical interpretation, construction lineage, execution dependencies and current eligibility. Require stage-specific identity and equivalence contracts. Include same-byte/different-purpose and same-byte/different-interpretation cases. |
| **H08 — #117** | Define logical operations separately from physical attempts. Record ambiguous external delivery, interrupted work, duplicate effects and resumed execution semantics. Do not claim exactly-once external execution without evidence. Require AV03 and AV07 or equivalent demonstrations. |
| **H12 — #121 / H34 — #140** | Preserve claim version, scope, comparator, dependencies, contradictions, decision history and current eligibility separately. Add impact analysis for corrected or withdrawn evidence. Do not use one maturity field as scientific and operational authority. |
| **H16 — #124** | Extend contamination and ancestry review to demonstrations, retrieval indexes, synthetic-generation inputs, evaluator development, qualification reserves and repeated exposure to confirmatory evidence. Require family-aware controls appropriate to the principal. |
| **H18 — #158** | Require role-specific qualification and explicit evidence of which capability was measured. A model profile, supported modality or one descriptive baseline is not evidence of general model superiority. |
| **H20 — #127 / H21 — #128** | Preserve all physical attempts, native usage, unavailable measurements, delivery ambiguity, effective environment and recovery costs. Establish the metering contract before automated placement or economic claims. |
| **H22 — #129** | Define distinct recovery claims for checkpoint reload, weights-only continuation and full-state resume. Require effective supervision, data-order and training-state evidence commensurate with each claim. |
| **H23 — #130** | Register the decision being tested, eligible alternatives, escalation and stopping rules, selection history, independent sampling units and final confirmation procedure. Permit a scientifically complete decision not to train. |
| **H24 — #131 / H25 — #132 / H26 — #133** | Keep endpoint validity, evaluator qualification, comparison uncertainty and release authority distinct. Record denominators, abstentions, selection effects, rare-event uncertainty and subgroup coverage. |
| **H28 — #135** | Preserve principal-specific eligibility, representation, rubric, supervision and release rules. Demonstrate a controlled migration with no unexplained weakening or replacement of existing safeguards. |
| **H30 — #159** | Require an approved minimum transfer object and target-local comparison. Successful adoption, source reproduction and independent target benefit are separate outcomes. No disclosure of originating private examples, weights or behaviour may be necessary for the engineering demonstration. |
| **H31 — #137 / H44 — #165** | Demonstrate adoption, suspension and rollback after a contradictory finding, authorization withdrawal or material environmental change. Preserve historical decisions while recomputing current eligibility. |
| **H32 — #138** | Define what makes the second programme materially different before onboarding. Record all core changes and assess whether they reveal a missing general contract or leakage of domain-specific semantics. A synthetic fixture alone is insufficient evidence of real adoption demand. |
| **H39 — #142** | Require reconciled, workload-specific economic evidence before ranking. Separate ineligible, infeasible, unranked and qualified placements. Do not build automatic optimization until measured comparison demonstrates its need. |
| **H40 — #163** | Use the capability-gap framework to select the smallest decision-relevant experiment. Require explicit non-training and stopping outcomes; preserve controlled factorial comparisons where the interaction can change the decision. |
| **H41 — #143** | Retain diagnostic-only authority until qualification. Resolve supervision identity, denominator and clustering discrepancies before execution. Include qualification-panel exposure history and challenges against evaluation gaming. |
| **H42 — #144** | Preserve R12 C01–C14 and add integrated cross-stage challenges, particularly warm-cache withdrawal, queued recovery, provider delivery and residual worker state. Publish supported deployment profiles and unsupported security claims separately. |
| **H43 — #164** | Apply the proposed E0–E5 model to claim-level scientific maturity, not as a compulsory lifecycle for every correctness fix. Require meaningful independent target evidence for shared-benefit recommendations. Preserve detrimental and inconclusive outcomes. |

### Changes to the parent plan

Add the following to #109:

> **Evidence-bounded scope.** Implement the smallest shared contracts that preserve the existing principal and make research decisions auditable. A complete service-oriented platform, automatic placement, universal orchestration, framework integrations and cross-principal recommendation features require demonstrated need. Preserve a usable single-principal outcome if further generalization is not justified.

> **Independent dimensions of completion.** Technical execution, record integrity, authorization, scientific validity, applicability and decision authority are independently recorded. Completion of one does not imply another. Negative and inconclusive research results are valid outcomes but do not satisfy separate requirements for successful implementation or empirical demonstration.

> **Adversarial acceptance.** Before promotion, demonstrate that the harness rejects a reproducible but contaminated comparison, unauthorized same-content reuse, ambiguous or falsely completed external work, unsupported evaluator authority, invalid cross-principal generalization and reuse after withdrawal. Record positive controls and unsupported deployment assumptions.

> **Expansion and stopping decisions.** Each substantial new infrastructure capability must identify a measured need, a smaller alternative, a removal or rollback path and an owner-approved acceptance condition. An adequate non-training intervention, an unranked placement decision or an untransferable finding may conclude the relevant research question without further implementation.

> **Research-record boundary.** Harness methodology and its evidence must remain distinguishable from the first principal's research inputs. Recording a harness research finding does not authorize incorporating it into principal-specific supervision, training or evaluation material.

## Cross-workstream conflicts and dependencies

| Workstreams | Tension | Recommended resolution [INFERENCE] |
|---|---|---|
| R01 / R10 / R12 | Preserve existing behavior versus remove ambient single-principal authority | Preserve externally required behavior and evidence, not accidental privilege or global state. |
| R02 / R07 / R10 | Technical feasibility versus economic and operational qualification | Use static capability evidence for screening only; require actual resolved environments and metered execution for stronger decisions. |
| R03 / R08 / R11 | Representation improvements versus apparent model or evaluator improvements | Freeze and identify the presentation separately; requalify affected judgments and distinguish representation gains from adaptation gains. |
| R04 / R05 / R11 | Synthetic scale and filtering versus evaluator circularity and contamination | Track generator, selector and evaluator ancestry; maintain independent qualification and confirmation populations. |
| R05 / R06 / R12 | Duplicate detection and global identity versus membership confidentiality | Default to principal-local indexes and explicitly authorize any cross-principal comparison and its disclosed result. |
| R06 / R09 / R12 | Immutable lineage versus withdrawal and restricted retention | Separate historical evidence from controlled payloads and recompute eligibility after authority changes. |
| R07 / R08 | Lowest recurring inference cost versus lifecycle economics | Compare qualified decisions over realistic volume, refresh, recovery and human effort scenarios; do not substitute a token tariff for total cost. |
| R07 / R11 | Cheap automated judgment versus independent calibration cost | Count required human qualification and error-review costs. A cheaper unqualified judge is not an eligible substitute. |
| R08 / R09 | Principal-specific improvement versus shared recommendation | Require target-local alternatives, applicability review and evidence independent of the originating model selection. |
| R09 / R12 | Permission to test a generic proposal versus disclosure of proprietary research | Export only the authorized minimum transfer object. A mature result is not an access grant. |
| R10 / R12 | Replaceable infrastructure versus backend-specific security and correctness | Require backend-specific conformance evidence; a common interface cannot establish equivalent isolation, durability or recovery. |
| R13 / R14 | Integrated plan versus independent falsification | Preserve unresolved disagreements and explicit rejection conditions in the synthesis. Do not collapse them into unconditional endorsements. |

## Limitations and replication status

**No experiments, benchmarks, training, model inference, model downloads, human studies, integration tests or adversarial execution were performed for this note.** The AV01–AV08 programme defines proposed evidence, not evidence already obtained.

The review relies on the supplied research notes rather than an independent retrieval of their underlying repository files, GitHub issues, papers, account statements or framework releases. In particular:

- R07's account-specific metering and placement question remains unresolved.
- R08's intervention selection is a methodology recommendation, not a demonstrated Il-Divino result.
- R09's maturity ladder and transfer methodology are proposals, not validated empirical thresholds.
- R10's missing design-review bibliography, distribution questions and integration experiments remain open.
- R11's independent calibration is blocked by #99, and the identified provenance and metric discrepancies require reconciliation.
- R12's assurance matrix has not been executed and cannot establish current runtime isolation.
- The full text of the earlier research notes, the final R13 synthesis and the exact R14 issue criteria were not independently available for this review. Assertions about those documents beyond the interfaces identified in R07–R12 would be unwarranted.

Several recommendations rely on general systems and experimental-design reasoning rather than independently retrieved specialist literature. They are labelled **[INFERENCE]** and expressed as testable requirements rather than established repository defects.

### Named follow-ups

1. **R14 scope reconciliation:** Compare this review with the exact #156 acceptance text, the completed R13 synthesis and the complete R01–R06 notes. Preserve any material disagreement and record which proposed reductions, conditions or counterexamples are accepted or rejected.
2. **H03/H04 minimum-architecture comparison:** Establish the existing application baseline and test whether the library-first alternative preserves the required behavior at lower operational complexity than proposed mandatory services.
3. **H06/H07/H08/H42 integrated failure study:** Execute AV02, AV03, AV07 and AV08 against supported storage, recovery and authorization interfaces, with positive controls and explicit backend limits.
4. **H23/H40/H41 scientific-validity study:** Execute AV01 and the applicable intervention controls. Run AV05 only after the independent-study authorization and qualification prerequisites are satisfied.
5. **H22/H39 remote recovery and economics:** Execute AV04 on authorized Colab infrastructure with actual metering and registered recovery claims. Do not infer economic superiority from feasibility.
6. **H30/H32/H43 independent programme challenge:** Identify a materially different programme with a legitimate research need. Execute AV06 under its own governance and qualified baseline before making cross-principal benefit claims.

## Acceptance criteria

The exact checkbox wording of #156 was not directly available. The following is an explicit review-disposition matrix, **not a reconstructed quotation of that issue or a certification of its closure**.

| Review obligation | Status | Evidence |
|---|---|---|
| Challenge the principal architectural and scientific assumptions rather than restating the proposal | **Met at design-review level** | Thirteen findings covering scope, validity, identity, recovery, evaluation, economics, isolation, withdrawal and governance |
| Consider materially smaller alternatives and identify components that should be conditional or omitted | **Met at design-review level** | Alternatives A–C, minimum shared core, stopping rules and staged decision slices |
| Identify falsifiable failure cases and concrete acceptance evidence | **Met as a specification** | AV01–AV08, pass conditions and common execution requirements |
| Identify conflicting recommendations and propose concrete plan amendments | **Met for the reviewed material** | Work-package amendments and cross-workstream conflict matrix |
| Record findings, limitations, decision and replication status | **Met** | Conditional proceed decision, explicit evidence boundaries and unexecuted studies |
| Independently verify all underlying sources and reconcile the full R01–R13 corpus | **Not met** | Review restricted to the supplied available material |
| Verify the exact #156 acceptance criteria and complete issue disposition | **Not verified** | Direct issue text and final synthesis comparison required |
| Demonstrate that the proposed architecture actually withstands the identified failures | **Not met** | Execution evidence belongs to the named work packages and authorized experiments |

**Research disposition:** The architectural challenge supports a smaller, conditional implementation path. It does not authorize closing any empirical, security, framework-validation or cross-principal demonstration gate.

## Sources

### Research notes reviewed

The following research notes were supplied for this review, dated 2026-12-30 and reporting repository inspection at `dfd4595`. They are the immediate evidence sources for this note.

| Source | Supports | Retrieval status |
|---|---|---|
| R07 — #150 | Permitted compute routes, accounting limitations, placement evidence and proposed measurement protocol | Supplied note reviewed; underlying sources not independently fetched |
| R08 — #151 | Capability-gap routing, W18 limitations, adaptation alternatives and decision criteria | Supplied note reviewed; underlying sources not independently fetched |
| R09 — #152 | Replication, scope extension, E0–E5 proposal, negative transfer and publication boundaries | Supplied note reviewed; underlying sources not independently fetched |
| R10 — H02/#111 | Existing implementation, framework choices, missing bibliography and portable-record architecture | Supplied note reviewed; underlying sources not independently fetched |
| R11 — #153 | Judge limitations, historical agreement, independent qualification, study blockers and identified inconsistencies | Supplied note reviewed; underlying sources not independently fetched |
| R12 — #154 | Trust boundaries, static single-principal observations, C01–C14 and adversarial assurance design | Supplied note reviewed; underlying sources not independently fetched |

### Repository and issue evidence

The following are source locators reported by the supplied notes. They were not independently opened in this review.

- #109, #111, #115, #144, #159, #163, #164 — architecture, framework selection, isolation, transfer and adaptation responsibilities as described by R07–R12.
- `dfd4595:AGENTS.md:64–95`, `dfd4595:training/colab_unsloth_sft.py` — execution policy and training-recipe boundaries, through R07.
- `dfd4595:docs/audits/training_experiments.md:39–64`, `dfd4595:docs/experiments/training_experiment_status.json:12–35` — preregistered comparison and execution status, through R08.
- `dfd4595:docs/audits/research_evidence.md:127–145`, `dfd4595:docs/schemas/finding_registry.json` — evidence independence and registry distinctions, through R09.
- `dfd4595:src/ildivino/{schemas,ledger,hashing,licensing,model_profiles,train,paths}.py`, `dfd4595:docs/schemas/ledger_event.json` — existing contracts and extraction seams, through R10 and R12.
- `dfd4595:bench/artifacts/annotation_audit/20261228/RESULTS.md`, `dfd4595:docs/audits/annotation_reliability.md`, `dfd4595:docs/aesthetic_calibration_protocol.md`, `dfd4595:docs/independent_evaluation_protocol.md`, `dfd4595:bench/preregistration/{designer_calibration_v1,independent_evaluation_v1}.json` — agreement evidence, judge authority and protocol discrepancies, through R11.
- `dfd4595:src/ildivino/{collect,annotate,holdout,pipeline,paths}.py`, `dfd4595:docs/rendering_security.md` — principal ownership and execution surfaces, through R12.

### Selected external sources identified in the reviewed notes

These links identify underlying evidence and its reported relevance. **None was independently fetched for R14.** Detailed retrieval qualifications remain in the originating research notes.

| Source | Relevance |
|---|---|
| [Google Colab FAQ](https://research.google.com/colaboratory/faq.html), [Workspace add-ons](https://knowledge.workspace.google.com/admin/getting-started/editions/google-workspace-add-ons), [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing) | Resource uncertainty and why public tariffs are not account-specific metering; R07 |
| [RAG](https://arxiv.org/abs/2005.11401), [RAFT](https://arxiv.org/abs/2403.10131), [controlled in-context comparison](https://arxiv.org/abs/2305.16938), [CodeRAG-Bench](https://arxiv.org/abs/2406.14497) | Intervention alternatives, task-dependent effects and retrieval failure modes; R08 |
| [What is replication?](https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.3000691), [WILDS](https://proceedings.mlr.press/v139/koh21a.html), [DomainBed](https://arxiv.org/abs/2007.01434), [negative transfer](https://arxiv.org/abs/1811.09751) | Repetition versus diagnostic replication, distribution shift and harmful transfer; R09 |
| [PROV-DM](https://www.w3.org/TR/prov-dm/), [SQLite deployment guidance](https://www.sqlite.org/whentouse.html), [fsspec](https://filesystem-spec.readthedocs.io/en/latest/), [Dagster](https://dagster.io/docs), [Inspect AI](https://inspect.aisi.org.uk/) | Boundaries between existing mechanisms, provenance semantics and harness-owned policy; R10 |
| [MLLM as a UI Judge](https://arxiv.org/abs/2510.08783), [position bias](https://arxiv.org/abs/2406.07791), [self-preference](https://arxiv.org/abs/2404.13076), [judge-assisted evaluation uncertainty](https://arxiv.org/abs/2511.21140) | Limitations of evaluator agreement, selection and human-reference inference; R11 |
| [NIST SP 800-207](https://doi.org/10.6028/NIST.SP.800-207), [OWASP multi-tenancy](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html), [Kubernetes multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/), [PEP 578](https://peps.python.org/pep-0578/) | Authorization, execution boundaries, deployment-specific assurance and limitations of in-process controls; R12 |

## Implications for Il-Divino

| Finding | Consuming work package | Status at the reviewed baseline |
|---|---|---|
| Existing portable records and principal-specific controls provide a credible extraction baseline | H01/H03/H04 | **Implemented for the existing principal**, shared extraction deferred |
| Small library-first architecture is a viable alternative to an immediate operational platform | H02/H04 | **Deferred**; comparative implementation evidence absent |
| Content identity must remain separate from purpose, environment and scientific meaning | H06/H07/H08 | **Deferred**; existing digest infrastructure alone is insufficient |
| Recovery must account for external ambiguity and distinguish resumed scientific work | H08/H20/H21/H22 | **Deferred**; actual remote recovery not statically checkable |
| A non-training decision must be a first-class successful outcome | H23/H40 | **Deferred**; existing experiment matrix does not resolve intervention selection |
| Model-assisted selection remains vulnerable to circular validation | H16/H24/H25/H41 | **Historical evidence recorded**; current independent validity not statically checkable |
| The cheapest permitted execution route remains unknown | H39 | **Not statically checkable**; metering and authorized replication required |
| Logical separation cannot establish hostile-code or reused-worker isolation | H06/H42 | **Deferred**; backend assurance not statically checkable |
| A second programme must test genuine architectural difference, not merely configuration | H32 | **Deferred** |
| Controlled sharing and independent target benefit are separate acceptance questions | H30/H43 | **Deferred**; actual transfer not statically checkable |
| Withdrawal requires historical accountability without continuing eligibility | H06/H07/H34/H44 | **Deferred** |
| Optional infrastructure must survive removal and independent restoration | H02/H08/H31 | **Deferred** |

## Deliberate non-claims

- This review does not establish that the entire #109 programme is unnecessary or that the current implementation should remain unchanged.
- It does not establish an optimal number of work packages, model candidates, principals, adapters, seeds or experiments.
- It does not demonstrate that a library-first implementation is faster or cheaper; it recommends it as the more reversible initial commitment.
- It does not identify an observed cross-principal exploit, a verified hostile-code boundary or a proven end-to-end recovery guarantee.
- It does not establish the current validity of any judge, the superiority of any model or intervention, or a cheapest compute route.
- It does not treat historical annotation defects as measurements of the current dataset.
- It does not establish that every shared improvement requires a cross-domain experiment before a deterministic correctness or security defect may be repaired.
- It does not authorize training, external expenditure, human evaluation, publication, data sharing, deployment or relaxation of existing execution restrictions.
- It does not independently validate every external source or claim made in the supplied notes.
- It does not certify closure of R14, H02, H39, H41, H42, H43 or the parent epic.

**Final assessment [INFERENCE]:** The harness is worth building insofar as it makes valid research easier to perform and invalid conclusions harder to promote. Preserve that objective even when the result is less infrastructure, fewer experiments, no trained model, an unranked execution route or a rejected shared recommendation.
