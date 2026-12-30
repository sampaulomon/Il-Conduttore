# R13 — Cross-workstream synthesis and proposed revisions to the shared harness plan

Issue: #155 · Parent: #109 · Evidence snapshot: 2026-12-30 · Repo commit: `dfd4595`

**Scope:** Integrate the research programme into a coherent architecture, decision framework, implementation sequence and acceptance strategy for the shared research, model-development and training harness. Identify disagreements, distinguish settled architectural recommendations from unresolved empirical questions, and specify changes to consuming work packages.

**Evidence status:** Secondary synthesis. R07–R12 were available in full for this synthesis; R01–R06 are represented only through their explicit cross-workstream references in those notes. Repository observations and external evidence below are attributed to the originating notes, not independently re-retrieved. The complete R01–R06 texts and #155 issue body require reconciliation before claiming exhaustive research or acceptance coverage. No implementation, experiment, benchmark, human study or independent replication was performed.

## Verdict

**Proceed with a principal-independent harness built by extracting and strengthening Il-Divino’s existing contracts. Do not proceed with a wholesale rewrite, a framework-owned domain model, a universal training pipeline, or a shared pool of unrestricted research assets.** [INFERENCE]

The research supports a narrower and more defensible central proposition than “one platform that performs machine-learning research for every domain”:

> The harness should provide a common way to describe, authorize, execute, measure, reproduce and challenge research decisions. Each principal retains responsibility for what constitutes relevant evidence, permissible data use, a meaningful capability gap, an acceptable result and a justified release.

Five decisions follow.

1. **Build the scientific and governance contracts; adapt commodity infrastructure.** Preserve portable records, immutable identities, correction history and independent export. Require no particular tracker, database, trainer or orchestration service to reconstruct research history.
2. **Treat authority, identity and evidence as different properties.** A content hash identifies bytes; it does not authorize their use. A reproducible run establishes execution evidence; it does not establish scientific validity. A successful study does not authorize a shared default.
3. **Make research decisions intervention-neutral.** Retrieval, better instructions, deterministic tools, existing models, conventional estimators, adaptation and hybrids must be eligible alternatives. A decision not to train is a successful harness outcome.
4. **Require measured, decision-specific qualification.** Host placement, model capability, evaluator authority, adaptation value and cross-principal transfer each need their own evidence. None follows automatically from another.
5. **Deliver the smallest end-to-end, reversible research workflow before broadening infrastructure.** Prove preservation of the first principal, then onboard a materially different second principal before generalizing empirical conclusions.

Confidence is **high** in the separation of these responsibilities, **moderate** in the proposed implementation sequencing and specific infrastructure selections, and **insufficient** to select a winning model, intervention, evaluator, compute host, representation or transferable research finding.

The current evidence does **not** justify authorizing additional compute, model training, benchmark execution, human recruitment, publication of protected material, production judge authority, or promotion of a research finding to a harness default.

## Findings

### 1. The research programme implies a decision system, not merely a training system

The most consequential alignment across the workstreams is that the harness must preserve the distinction between producing an artifact and justifying a decision about it.

| Workstream | Contribution to the shared decision system | What it cannot establish alone |
|---|---|---|
| R01 — existing implementation and extraction boundary | Identify contracts, implementation seams and existing principal-specific safeguards that must survive extraction. | That current implementations already satisfy shared ownership, recovery or isolation requirements. |
| R02 — model and runtime feasibility | Screen candidates against the role, available resources and effective runtime capabilities. | Actual task quality, runtime fit, cost superiority or training suitability. |
| R03 — representations | Make the supplied information, transformation and resulting representation explicit. | That the representation preserves the signal needed for a particular downstream decision. |
| R04 — generated and synthetic evidence | Distinguish generated supervision from independent evidence and qualify its use. | That synthetic scale, plausible output or model agreement produces valid supervision. |
| R05 — duplication and leakage | Identify related records and keep dependent evidence together across data boundaries. | Independence of claims, absence of all contamination or authorization to compare private corpora. |
| R06 — identity and provenance | Establish attributable artifact, dependency and execution identity. | Permission, scientific independence, correct execution or semantic equivalence. |
| R07 — compute economics | Compare authorized workloads using total attributable cost per accepted result. | A cheapest host without matched, metered evidence. |
| R08 — adaptation decisions | Diagnose the capability gap and compare training with relevant non-training interventions. | That adaptation, retrieval or a hybrid wins for Il-Divino. |
| R09 — transfer and replication | Separate controlled reproduction, target-local replication and reviewed recommendation. | General validity from repeated runs or a second principal identifier. |
| R10 — framework selection | Preserve authoritative domain records while adapting replaceable infrastructure. | Framework compatibility, distribution clearance, recovery or workload performance without validation. |
| R11 — evaluator calibration | Restrict judge authority to qualified decisions, populations and instrument revisions. | Independent human agreement or release authorization from model–model agreement. |
| R12 — principal isolation | Separate control, data and execution authority and require falsifiable negative tests. | Hostile-code containment, secure worker reuse or absence of side channels without deployment evidence. |

The R01–R06 rows above are **[INFERENCE]** summaries of the interfaces required by R07–R12, not independent verdicts on those six research notes.

**[INFERENCE]** The common abstraction is a **versioned decision with attributable evidence and bounded authority**. The model, dataset, study, workflow and evaluator are inputs to that decision rather than universal organizing units.

This distinction prevents five otherwise plausible but invalid inferences:

- A schema-valid dataset is fit for its proposed learning objective.
- A model that loads is qualified for a programme role.
- A training job that completes is a worthwhile intervention.
- A calibrated evaluator for one population is trustworthy for another.
- A successful engineering implementation establishes the generality of a scientific finding.

### 2. Existing Il-Divino contracts are assets worth retaining

R10 and R12 independently identify useful existing implementation boundaries and the limitations of their current single-principal assumptions.

| Existing foundation at `dfd4595` | Preserve | Change before shared use [INFERENCE] |
|---|---|---|
| `src/ildivino/schemas.py`; `docs/CONVENTIONS.md:116–122` | Versioned, independently readable validated records | Explicit principal ownership, compatibility policy and cross-record validation |
| `src/ildivino/ledger.py`; `docs/schemas/ledger_event.json` | Append-only correction and projection semantics | Authenticated context, scoped streams, committed-artifact semantics and recoverable publication |
| `src/ildivino/hashing.py:21–43` | Full SHA-256 provenance | Distinguish byte identity, derivation identity, execution identity and eligible reuse |
| `src/ildivino/licensing.py`; `docs/CONVENTIONS.md:31–47` | Source eligibility and data-use restrictions | Apply current permissions to resolution, derivation, retrieval, execution, export and recovery |
| `src/ildivino/model_profiles.py` | Explicit model capability declarations | Separate declaration, effective runtime configuration and measured role qualification |
| `src/ildivino/train.py` | Deterministic downstream exports | Preserve supervision, masking and ancestry through replaceable execution adapters |
| `src/ildivino/holdout.py` | Digest and re-encoding exclusion mechanisms | Distinguish intentionally unfrozen programmes from a missing mandatory freeze |
| `src/ildivino/{annotate,annotation_quality,pilot}.py` | Prompt identity, audit selection and calibration primitives | Revocable evaluator authority and independent qualification evidence |
| `src/ildivino/paths.py`; `src/ildivino/pipeline.py` | Existing first-principal behavior and reproducibility requirements | Replace implicit global ownership and ambient execution state |

Sources: R10, “What the existing implementation already establishes”; R11, “Existing implementation is a substantial starting point”; R12, “The existing implementation has a single implicit owner.”

**[INFERENCE]** Extraction should preserve the observable contracts, not preserve every implementation mechanism. For example, keeping the existing append-only evidence semantics does not require retaining an informational lock marker as the concurrency strategy.

Conversely, introducing a new shared abstraction is not justification for changing existing scientific behavior. Any intentional difference in eligibility, sampling, labels, dataset construction, evaluation or release decisions requires a separately recorded decision.

### 3. The strongest architectural recommendation is a three-plane separation

R10 recommends harness-owned authoritative records and replaceable adapters. R12 recommends separate control, principal data and execution planes. These recommendations are compatible and should be adopted together.

| Plane | Shared responsibility | Boundary |
|---|---|---|
| Control | Contracts, registration, policy evaluation, scheduling, experiment definitions, generic evidence rules and authorized catalogue operations | No ambient ability to inspect every principal’s protected data or credentials |
| Principal data | Research records, evidence, inputs, labels, evaluation material, policies, detailed telemetry, model artifacts and private indexes | Private unless a specific resource version and purpose are explicitly authorized |
| Execution | Authorized job inputs, approved software, resource controls, provider access, temporary state and artifact production | No general broker authority, unrestricted host access or implicit access to sibling jobs |

**[INFERENCE]** This is a logical architecture, not a requirement for three network services. A trusted single-principal deployment may implement several responsibilities within one process. Such a deployment must not claim protection against malicious in-process code.

A principal requiring stronger separation must be able to use the same records and contracts with independently enforced workers, isolated credentials or separate control infrastructure.

The architecture should therefore support at least two declared trust profiles:

- **Trusted implementation profile:** authenticated scope and logically isolated data access for approved programme code.
- **Independently enforced execution profile:** constrained access and execution boundaries for untrusted loaders, programme extensions or other hostile workloads.

Unsupported profiles must reject before work begins. No package import mechanism, tracking namespace, ordinary directory convention or model-serving interface establishes the second profile.

### 4. Intervention selection, evaluator authority and compute economics are mutually dependent

R07, R08 and R11 expose a dependency that a conventional model-development pipeline can easily miss.

R07 requires an accepted-result denominator. R08 requires a qualified comparator and a meaningful decision threshold. R11 establishes that the current judge cannot independently determine whether an output satisfies that threshold.

Consequently:

> Without a qualified acceptance predicate, the harness can measure throughput and resource use, but it cannot establish cost per scientifically accepted result. [INFERENCE]

This does not prevent all performance research. It requires separate measurement claims:

| Measurement | Evidence required | Permitted conclusion |
|---|---|---|
| Technical throughput | Registered workload, valid runtime telemetry and reproducible work accounting | Processing efficiency under specified conditions |
| Valid-output throughput | Deterministic validity checks and declared denominator | Efficiency of producing structurally valid outputs |
| Quality-qualified throughput | Authorized and applicable quality assessment | Efficiency of producing outputs meeting that predicate |
| Economic placement | Comparable accepted outputs, reconciled charges, failures and uncertainty | Bounded cost comparison for that workload |
| Intervention value | Matched comparator, held-out outcomes, protected-behavior checks and lifecycle cost | Whether the intervention justified its incremental burden |

A claim at one level must not be promoted to a stronger level solely because the same run produced data for both.

R07 also establishes that direct DeepSeek tariffs are not verified ProxyCLIAPI charges, Workspace subscription figures are not observed personal-account compute-unit charges, and manufacturer specifications do not determine Colab workload economics. R08 establishes that contextual SFT is not a frozen retrieval baseline.

**[INFERENCE]** H39 and H40 should share a workload and result-accounting contract, while H41 supplies the applicable evaluator qualification records. Their responsibilities must remain distinct.

### 5. The historical evaluation evidence requires conservative authority

R11 records a historical audit of 41 paired candidates with 316/410 exact axis agreements (77.1%) and 410/410 within-one agreements. The overall exact-agreement criterion failed despite perfect within-one agreement.

The separate historical W04 review recorded all 802 annotations in `ds_webui_20261228_10` as stale and untrusted, no scores of four or five among 8,020 axis ratings and 502 accessibility rationales citing obsolete evidence.

Those observations concern the named historical material, not the current `ds_webui_20261229_14` fixture. They nevertheless demonstrate why an apparently favorable aggregate agreement number cannot substitute for independent calibration, class coverage and decision-error analysis.

R11 identifies three specific reconciliation requirements:

1. W19’s prose and machine-readable preregistration disagree about the identity of supervision for ds14.
2. Inflation statistics use different reference directions and conditional denominators.
3. The W10 pooled-pair description and item-cluster uncertainty procedure require reconciliation before execution.

**[INFERENCE]** Resolve these before using the affected protocols to establish evaluator independence or authority. Preserve the existing human release requirement. Do not import Il-Divino’s numeric qualification thresholds into the common harness as universal rules.

### 6. Cross-principal learning is a controlled research activity

R09 and R12 jointly reject two opposite mistakes:

- Prohibiting all sharing until an empirical finding has already generalized.
- Automatically exposing private research assets or treating local success as a shared recommendation.

R09 distinguishes permission to test a generalized proposal from permission to publish a supported finding. R12 requires explicit authorization for the transferred object and its purpose.

**[INFERENCE]** Permit the following directional sequence:

1. A principal discovers a potentially reusable engineering or research improvement.
2. Its owner identifies the smallest transferable specification or implementation.
3. A disclosure review removes protected programme-specific content and verifies applicable permissions.
4. A materially different principal independently evaluates the proposition against its own qualified baseline.
5. The result is retained whether favorable, unfavorable, inconclusive or invalid.
6. A separate accountable review determines whether a scoped recommendation or default is justified.

A shared implementation may be available as an optional capability without an empirical-benefit claim. An approved empirical recommendation may remain disabled for an incompatible principal.

This model supports knowledge transfer without making cross-principal data access the mechanism of learning.

## Decision / recommendation

### 1. Adopt a minimal authoritative contract set

The following contract boundaries are **[INFERENCE]** recommendations. They describe responsibilities, not a requirement to introduce one persistent object, service or database table for every row.

| Contract | Minimum accountable information | Governing question |
|---|---|---|
| Principal and programme | Owner, objectives, policy versions, approved roles, trust profile, permitted interfaces | Whose research is this? |
| Authorization | Actor, principal, workload, action, resource/version, purpose, destination and current grant state | May this operation happen now? |
| Artifact and derivation | Full digest, owner, representation, parents, transformation, effective restrictions and immutable manifest | What was produced and from what? |
| Corpus and partition | Eligible sources, grouping and exclusion policy, split identity, protected populations and exposure history | Which observations may be used together or kept apart? |
| Model and role | Revision, tokenizer, modality, limits, effective precision, objective support, runtime and qualification evidence | Can this model perform this role under these conditions? |
| Study and intervention | Gap, hypothesis, comparator, intervention variables, sampling unit, thresholds, controls, stopping rules and authorization | What decision could this experiment change? |
| Execution and attempt | Requested and effective environment, scoped inputs, timings, failures, resource use, output commitments and recovery lineage | What work actually occurred? |
| Evaluator qualification | Instrument, population, representation, rubric, decision, human reference, uncertainty, validity and expiry | What may this measurement decide? |
| Finding and replication | Versioned claim, scope, supporting and contrary evidence, independence, maturity, outcomes and limitations | What proposition is supported, where and how strongly? |
| Recommendation and adoption | Approved applicability, owner, publication scope, evidence references, safeguards, rollback and withdrawal | What may another programme adopt? |

Three requirements apply across all contracts:

- **Immutable historical identity:** corrections create attributable new records rather than rewriting the original evidence.
- **Current eligibility:** access, reuse, recommendations and adoption are evaluated against current permissions and evidence.
- **Independent reconstruction:** the authoritative history remains readable without any optional external framework.

Do not put programme-specific field names, thresholds or scientific objectives into the common contract merely because the first principal requires them. Express those through versioned programme extensions and policies.

### 2. Keep scientific, operational and governance states separate

**[INFERENCE]** No single status field should represent all dimensions of research validity.

| Dimension | Illustrative states |
|---|---|
| Execution | Planned, attempted, interrupted, failed, completed, reused |
| Artifact eligibility | Pending, eligible, restricted, quarantined, withdrawn |
| Measurement authority | Diagnostic, qualified for a named use, suspended, expired |
| Study validity | Valid, invalid, insufficient evidence |
| Study outcome | Beneficial, detrimental, non-inferior, inconclusive |
| Claim maturity | R09 E0–E5 |
| Disclosure | Private, explicitly granted, approved publication, withdrawn |
| Adoption | Proposed, optional, enabled, suspended, rolled back |

These states must support combinations such as:

- A completed run with an invalid study design.
- A valid study that rejects the proposed intervention.
- A reproducible result that remains private.
- A qualified evaluator that loses authority after a renderer change.
- An E4-supported finding without publication approval.
- An E5 recommendation that is incompatible with a particular principal.
- A historically complete artifact that is no longer eligible for reuse.

The ledger should preserve what happened. Current projections should establish what is presently authorized and supported.

### 3. Define explicit gates through the research lifecycle

The following gates are **[INFERENCE]** recommendations for the parent plan. They should be composable: a non-training intervention must not be forced through irrelevant training gates, and a deterministic engineering comparison must not require aesthetic evaluation.

| Gate | Required evidence | Failure or missing evidence |
|---|---|---|
| G0 — Authority | Authenticated context, permitted purpose, applicable grant, approved route and resource limits | Reject the operation before protected work |
| G1 — Evidence eligibility | Versioned sources, rights, ancestry, representation, grouping and required freeze | Exclude or quarantine affected inputs; block dependent claims |
| G2 — Role feasibility | Effective model/runtime capability and applicable baseline qualification | Reject unsupported configurations; keep unqualified results diagnostic |
| G3 — Decision design | Named problem, relevant comparator, registered measures, practical margins, safeguards and stopping rule | Do not authorize significant adaptation or confirmatory expenditure |
| G4 — Execution integrity | Attempt history, effective environment, complete artifacts, required metering and validated completion | Record failure or interruption; do not publish false completion |
| G5 — Measurement validity | Applicable evaluator authority, independent evidence, uncertainty and protected-behavior results | Restrict interpretation or return inconclusive |
| G6 — Principal decision | Comparative result, lifecycle cost, limitations, reviewed eligibility and rollback | Retain baseline, select an alternative, or decline promotion |
| G7 — Shared recommendation | Authorized transfer object, independent target evidence, contradictions assessed and recorded approval | Retain principal scope or optional implementation status |

The gate structure must allow investigations to produce useful negative outcomes. A rejected training proposal, invalidated hypothesis, unqualified evaluator or unsupported placement is not a failed research programme merely because it prevents deployment.

### 4. Adopt an explicit intervention decision procedure

R08 supplies the detailed gap-routing framework. Integrate it into H40 without replacing the existing W18 training comparisons.

**[INFERENCE]** Require the programme to answer these questions in order:

1. Is the observed failure attributable to missing information, an ambiguous instruction, an inadequate representation, an unreliable measurement, a deterministic constraint or a persistent learned behavior?
2. Is the supposed failure observable under trustworthy independent assessment?
3. What is the strongest relevant non-training intervention available under the programme’s constraints?
4. Does a qualified model already meet the requirement?
5. If adaptation is proposed, what residual behavior is it intended to change?
6. What protected behaviors, resources and uncertainty bounds constrain that change?
7. If the adaptation succeeds, does it justify its incremental lifecycle cost?

Allow the resulting decision to be `retain_baseline`, `use_non_training`, `adapt`, `hybrid`, or `inconclusive`.

For Il-Divino, distinguish the following failure types before prescribing an adaptation:

- Missing or ambiguous design requirements.
- Missing visual information in the representation.
- Failure to implement a known layout or constraint.
- Inability to use relevant contextual evidence.
- Disagreement about valid aesthetic alternatives.
- Unreliable labels or evaluator behavior.

E00–E07 remain useful for their preregistered supervision comparisons. They should be complemented, not reinterpreted, by relevant prompting, few-shot, retrieval, deterministic-assistance and hybrid comparisons.

### 5. Measure placement only within comparable, authorized workloads

Adopt R07’s accepted-result accounting:

\[
K_w =
\frac{
\sum_r
(C_{\mathrm{compute},r}+C_{\mathrm{transfer},r}
+C_{\mathrm{storage},r}+C_{\mathrm{recovery},r})
}{
\sum_r A_r
}.
\]

Here \(A_r\) is the number of accepted results under the registered workload predicate, and costs include attributable unsuccessful attempts without double-charging recovery.

**[INFERENCE]** Integrate this with R08’s lifecycle accounting:

\[
C_j=F_j+Nq_j+\sum_u M_{j,u}.
\]

The first expression evaluates observed placement for comparable work. The second evaluates alternative research interventions over a declared operating workload. They answer different questions and must not be substituted for one another.

H39 should report:

- Authorized and ineligible candidates separately.
- Native resource quantities, marginal charges and allocated charges separately.
- Cold, warm, failed and resumed attempts.
- Queue time, execution time and operator effort without silently assigning monetary values.
- Validity and quality denominators.
- Missing charges and unresolved accounting assumptions.
- Paired uncertainty where a monetary ranking is proposed.
- Applicability limits and invalidation conditions.

Zero accepted results establish no viable placement for that configuration. Unknown charges preclude a monetary ranking. Different underlying model identities permit a controlled system comparison, not an isolated runtime-speed claim.

### 6. Adopt the R09 maturity ladder with separate authority decisions

**[INFERENCE]** Use the proposed R09 states without conflating them with existing evidence grades.

| Level | Meaning |
|---|---|
| E0 | Falsifiable hypothesis |
| E1 | Attributable observation |
| E2 | Repeated under original conditions |
| E3 | Independently reproduced within original scope |
| E4 | Supported by independent, materially different target evidence |
| E5 | Reviewed, qualified recommendation with explicit applicability and approval |

Require separate records for the direction and validity of the outcome, disclosure permissions and actual adoption.

A negative target result remains part of the claim’s history. A credible contradiction within the scope of a recommendation should suspend automatic adoption pending review. Narrowing the recommendation after observing failures must be recorded as a revision, not represented as the originally confirmed scope.

Use H30 to demonstrate controlled transfer of an appropriately generalized improvement. Use H43 to establish the independent replication and recommendation machinery. Use H32 for the separate onboarding claim.

### 7. Adopt replaceable infrastructure conditionally

R10’s framework comparison is sufficient to recommend architectural boundaries, not to establish all deployment decisions.

| Decision | Components | Conditions |
|---|---|---|
| Retain | JSON Schema, portable JSON/JSONL records, deterministic manifests, append-only correction semantics and full provenance digests | Strengthen ownership, recovery, authorization and cross-record integrity |
| Adopt selectively | Parquet for bulk interchange; SQLite for replaceable local indexes | Demonstrate round-trip correctness; no canonical dependency on an index |
| Adapt where justified | Arrow, DuckDB, fsspec, HF Datasets, Transformers, PEFT, TRL and approved evaluation adapters | Explicit capability checks, effective versions, independent exports and measured need |
| Optional projections | MLflow, DVC and PROV interchange | Reconstruct authoritative state independently of these integrations |
| Reject as mandatory initial infrastructure | Hosted orchestration services, mandatory tracking servers, universal model-serving platforms | Reconsider only against demonstrated requirements and operating costs |
| Reject for currently prohibited execution | Development-Mac model workloads, including MLX; unauthorized hosted alternatives | Existing compute policy controls eligibility |
| Conditional distribution clearance | PyTorch and other incompletely verified upstream terms | Retrieve release-specific terms and audit applicable distribution obligations |

**[INFERENCE]** Avoid creating an adapter catalogue merely because integrations are technically possible. Add adapters when a consuming work package identifies a specific requirement and defines the evidence needed to retain them.

## Cross-workstream conflicts and resolutions

The following decisions are **[INFERENCE]**. They resolve architectural ambiguity where the research permits a decision and expressly defer empirical questions where it does not.

| Conflict | Resolution | Owner and evidence needed |
|---|---|---|
| Shared infrastructure versus principal confidentiality | Share contracts and authorized mechanisms, not implicit access to protected assets. | H04/H06/H42: positive and negative access matrix across all supported interfaces. |
| Content-addressed storage versus private membership | Keep private lookup and deduplication principal-scoped. A shared digest does not authorize lookup or disclose another principal’s membership. | H06/H07/H42: indistinguishable unauthorized lookup outcomes and scoped reuse evidence. |
| Cross-principal contamination checks versus isolation | Permit only separately authorized comparison protocols with constrained disclosures. Do not build a publicly queryable private fingerprint registry. | H06/H16/H42: disclosure review, permitted result semantics and denial tests. |
| Immutable history versus withdrawal | Preserve attributable audit history while revoking future eligibility, quarantining descendants and applying lawful retention or removal policy. | H06/H07/H34: withdrawal impact and recovery-path tests. |
| Selective reuse versus changing permissions | Match applicable scientific and execution identities, then reauthorize against current policy before reuse or resume. | H07/H08/H42: revoked warm-cache and restored-checkpoint tests. |
| Portable storage interface versus backend durability | Define publication, consistency, interruption and recovery guarantees per backend. | H07/H08: interruption and replay evidence, not a filesystem API compatibility claim. |
| Existing domain safeguards versus generic architecture | Keep common lifecycle mechanisms in the harness; preserve scientific and release policies in the principal. | H01/H04/H28/H32: migration parity and second-principal onboarding. |
| Broad model support versus verifiable capability | Record declared, effective and measured capability separately. Unsupported combinations fail before execution. | H18/H20/H21: role qualification and effective environment evidence. |
| Faster research versus independent evaluation | Separate development, calibration, selection and confirmatory evidence. Do not recycle evaluation exposure as independent evidence. | H16/H23/H24/H25/H41: grouped exclusion and ancestry evidence. |
| Synthetic scale versus scientific independence | Label generated content and its ancestry; do not treat it as independent confirmation of the generator or judge that produced it. | R04 consumers/H16/H41: provenance and independent reference checks. |
| Automated quality assessment versus missing human evidence | Permit explicit diagnostic output; deny unsupported screening, ranking, annotation authority and release decisions. | H41/#99: prospective, independently authorized calibration. |
| Training programme versus intervention neutrality | Preserve W18 while adding relevant non-training controls and a valid no-training outcome. | H23/H40: registered decision record and comparator evidence. |
| Cheapest nominal host versus cheapest accepted outcome | Compare complete authorized workloads, including failures and recovery, using reconciled charges. | H20/H21/H39: matched remote measurements. |
| Efficient execution versus reproducible comparison | Record hardware-dependent precision and effective settings as treatment differences; do not imply identical work where it differs. | H18/H20/H21/H23/H39: environment and comparison manifests. |
| Transferable code versus transferable benefit | Permit reviewed optional engineering capabilities while requiring independent evidence for benefit claims and shared recommendations. | H30/H32/H43: separate demonstration and replication records. |
| Shared control plane versus hostile extensions | No untrusted imports into privileged processes. Require independent containment or reject the workload. | H04/H06/H42: execution-profile qualification. |
| Universal harness defaults versus local scientific validity | Make numerical thresholds and domain objectives programme-owned. Share the mechanism for registering and enforcing them. | H04/H25/H41/H43: two-principal contract evidence. |
| Existing research completion convention versus independent harness research | Establish a dedicated harness research record path and explicit applicability review. Do not automatically incorporate harness methodology into Il-Divino training material. | H01/H02/H04: documented convention and exclusion behavior. |

### Decisions that remain genuinely unresolved

The following questions require further evidence rather than architectural compromise.

| Open decision | Why the synthesis cannot settle it | Required resolution |
|---|---|---|
| Complete design-review bibliography | R10 found no external bibliography in the retrieved #109 body or comments. | Recover the original bibliography or amend the reference explicitly; perform claim-level verification. |
| Full R01–R06 findings and acceptance | Their complete texts were not available to this synthesis. | Reconcile their exact verdicts, limitations, research requirements and consuming-package changes before final integration. |
| Model/runtime compatibility | Upstream support and existing recipes contain version and effective-capability uncertainty. | Authorized, bounded Colab compatibility study with resolved environment and artifact reload. |
| Best representation | A representation’s adequacy depends on the downstream signal and decision. | Controlled representation comparison under the actual task and evaluation protocol. |
| Permissible synthetic mixture and duplicate thresholds | The appropriate tradeoffs depend on population, provenance, error costs and measured leakage. | Principal-specific, independently evaluated controls and registered thresholds. |
| Cheapest eligible host | Actual compute-unit consumption, proxy charges and matched workload results are missing. | R07 protocols A–C and owner-authorized billing reconciliation. |
| Best Il-Divino intervention | W18 is preregistered but not executed; relevant non-training controls remain unmeasured. | R08 comparison and applicable W18 experiments after authorization. |
| Human-calibrated judge performance | Independent designer evidence is blocked by #99. | Resolve protocol discrepancies, obtain authorization and run frozen calibration. |
| Real backend isolation | Logical controls do not prove hostile-code containment or residue removal. | R12 C01–C14 and separate deployment-specific residue and side-channel studies. |
| Cross-principal benefit | No independent target experiment has been performed. | H30/H43 controlled target-local comparison. |
| Need for mandatory orchestration or accelerated storage | No measured operational or performance requirement establishes it. | H03/H08 baseline and bounded adapter studies. |

## Plan changes

The following are proposed changes to #109 and the named consuming work packages. They are **[INFERENCE]** recommendations, not claims that the corresponding issue bodies have already been amended.

### Parent epic — #109

Add to the architectural objective:

> The shared harness owns principal-independent contracts for authorization, attributable research evidence, experiment definition, execution, evaluation, replication and reversible adoption. Programme-specific scientific objectives, domain representations, source eligibility, evaluation semantics and release criteria remain principal-owned. The harness must support valid decisions to retain an existing system, use a non-training intervention, adapt a model, combine interventions or conclude that evidence is insufficient.

Add to the acceptance conditions:

> Demonstrate preservation of the existing principal’s observable research and data-use contracts; onboarding of a materially different principal without shared-core edits; authorized end-to-end execution with attributable artifacts and recovery; qualified evaluation or explicit diagnostic-only status; a documented intervention decision; and controlled transfer of an approved generic improvement without disclosure of protected principal material. Distinguish onboarding, infrastructure reuse, independent replication and adoption as separate claims.

Add to the evidence policy:

> Every research and work-package acceptance claim identifies its evidence, scope, limitations and disposition. Missing authorization, missing measurements, failed studies and inconclusive comparisons remain visible. A research recommendation, external benchmark, successful smoke run or implemented interface cannot substitute for the required operating evidence.

Retain existing hard compute restrictions and explicit owner-authorization requirements. Do not silently expand permitted routes through new adapters.

### H01 — Existing implementation and extraction

Add:

> Inventory observable contracts separately from implementation mechanisms. Identify implicit principal assumptions, domain rules, recovery assumptions and externally consumed artifacts. Establish migration fixtures and expected decisions for source eligibility, representation, splits, export, evaluation and release. Record every intentional semantic change separately from the extraction.

Acceptance evidence should include preserved first-principal behavior and an explicit disposition for each extracted or retained responsibility. Do not infer portability merely from renaming existing modules.

### H02 — Framework selection and research basis (#111)

Adopt R10’s capability register and add:

> Recover or explicitly correct the missing design-review bibliography reference. Maintain a claim-to-source ledger with evidence limits and contrary findings. Resolve applicable distribution terms before bundling incompletely verified components. Require demonstrated need, replacement conditions, independent export and failure semantics for any new mandatory infrastructure.

H02 remains open for bibliography and distribution/documentation closure. Framework selection is not runtime qualification.

### H03 — Baseline and validation

Add:

> Establish the existing portable-record baseline before claiming improvements from storage, indexing or orchestration changes. Use bounded, representative fixtures and preserve correctness, retrieval, correction and recovery semantics. Record the distinction between structural checks, resource measurements and principal-specific scientific outcomes.

R10’s adapter round-trip and interruption study is an appropriate starting comparison. No proposed storage improvement should be represented as measured before that work.

### H04 — Architecture and contract ownership (#113)

Add:

> Define control, principal data and execution planes, supported trust profiles, authoritative record ownership and the interfaces in the R13 contract table. Specify extension boundaries, compatibility rules and which policies remain programme-owned. An unavailable tracker, workflow service or derived database must not prevent reconstruction of authoritative history.

Require a documented mapping of existing Il-Divino behavior and a second-principal example for each proposed common abstraction.

### H05 — Principal registration (#114)

Add:

> Distinguish programme identity from authenticated actor and execution authority. Register approved capabilities, trust requirements, policy versions and disclosure constraints. Reject unknown or contradictory execution scope. A supplied principal identifier must never establish permission by itself.

### H06 — Authorization and isolation (#115)

Adopt R12 C01–C14 and add:

> Enforce deny-by-default authority for resolution, derivation, training, retrieval, evaluation, publication, withdrawal, reuse and recovery. Privileged services must not load untrusted programme or model code. Version grants and define revocation effects on active jobs, caches, replicas, derived artifacts, exports and restored state.

Require authenticated, protected denial evidence and paired positive controls. Distinguish logical isolation from independently enforced hostile-code assurance.

### H07 — Artifact identity and provenance (#116)

Add:

> Separate byte identity, derivation identity, execution identity, semantic-equivalence evidence and authorization. Preserve full digests, versioned manifests, dependency ancestry, representation identity and correction history. Keep fingerprint lookup and deduplication outcomes scoped. Define atomic publication and recovery requirements per supported storage backend.

A matching digest is neither sufficient nor necessary evidence of scientific equivalence. A matching remote pointer is not an immutable provenance record.

### H08 — Pipeline and experiment foundations (#117)

Add:

> Persist the study and execution specification before work. Record attempts, interruptions, failures, reuse, partial outputs, mandatory metering and accepted completion separately. Commit completion only after required artifacts and evidence validate. Reauthorize retries and reuse. External tracking and analytical projections are rebuildable and non-authoritative.

Require interruption tests before publication, after artifact publication and before completion recording. Reject false completions and duplicate committed operations.

### H12 — Research findings and evidence (#121)

Add:

> Represent versioned claims with originating conditions, supporting and conflicting evidence, study validity, limitations, permitted scope and explicit links to replication records. Keep existing evidence grades, implementation disposition, claim maturity, publication permission and adoption separate.

Do not convert an existing research grade into an E0–E5 transition without the specific evidence required by R09.

### H16 — Evidence independence and contamination (#124)

Add:

> Apply grouping and exposure controls across source material, generated derivatives, demonstrations, retrieval indexes, training partitions, calibration samples, reserves and confirmatory evaluation. Record the grouping method and its limitations. An explicitly required but missing exclusion source blocks dependent use. Cross-principal comparisons require separately authorized disclosure semantics.

The exact representation and similarity methods must remain subject to R03–R06 reconciliation and measured validation.

### H18 — Candidate and role qualification (#158)

Add:

> Separate declared capability, effective runtime support and measured suitability for a registered role. Record revision, tokenizer, presentation, prompt or template, environment, effective precision and qualification evidence. Small descriptive baselines and historical smoke runs cannot establish model selection or role authority.

Require the role definition to identify the relevant downstream decision and protected behaviors.

### H20/H21 — Execution and metering (#127/#128)

Add a common contract:

> Share stable study, run, attempt and workload identities. Capture allocation outcome, requested and actual hardware, resolved environment, effective configuration, queue/install/load/execute/checkpoint/export/recovery timings, native usage, resource peaks, failure classification, output disposition and billing evidence. Missing measurements are unavailable, not zero. Preserve failed and interrupted attempts.

Define which measurements are mandatory for execution completion, which are required for economic claims and which are unavailable on a particular provider. Avoid blocking otherwise valid technical observations merely because an unrelated monetary claim cannot be supported.

### H22 — Adaptation recipes (#129)

Add:

> Record the effective objective, model and tokenizer revisions, trainable targets, masking, supervision accounting, adapter and checkpoint ancestry, environment and held-out safeguards. Verify reload and continuation behavior. Recipe availability does not authorize training or establish the value of adaptation.

### H23 — Controlled experimentation (#130)

Add:

> Support non-training baselines, intervention combinations, matched training controls, independent sampling units, grouped partitions, stopping rules, uncertainty and protected-behavior comparisons. Preserve the existing W18 programme while registering complementary prompting, retrieval, deterministic and hybrid comparisons. Distinguish exploratory investigation from locked confirmatory evaluation.

Require a demonstrable negative or inconclusive study disposition as well as a successful one.

### H24/H25/H26 — Evaluation and regression (#131/#132/#133)

Add:

> Record the evaluated construct, representation, eligible population, evaluator revisions, comparison units, decision authority and uncertainty procedure. Keep calibration, model selection and confirmatory evaluation distinct. Maintain mandatory behavioral and functional safeguards independently of the primary improvement metric. A material protected-behavior regression must not disappear into an aggregate score.

Preserve principal-specific criteria, including Il-Divino’s accessibility semantics and blinded-human release rules.

### H28 — First-principal migration (#135)

Add:

> Demonstrate preservation of Il-Divino’s source eligibility, domain representation, annotation and evidence semantics, protected evaluation boundaries, deterministic exports and release behavior. Compare migration outputs with identified baseline fixtures and explain every intentional difference. Do not require the first principal to weaken its safeguards to fit a shared abstraction.

Use `ds_webui_20261229_14` where authorized and appropriate; do not infer that the historical ds10 audit describes the current fixture.

### H30 — Controlled cross-principal learning (#159)

Adopt R09’s proposal-versus-recommendation distinction and add:

> Classify each discovery as engineering, methodological, algorithmic, operational or domain-specific. Identify the smallest transferable object, approve its disclosure and evaluate it against a target-owned baseline. Show that no originating protected research, examples, learned behavior or private telemetry were needed by the receiving principal.

Require a target-local result, safeguards, isolation evidence and rollback. Mere successful execution does not establish benefit.

### H31/H44 — Adoption and reversal (#137/#165)

Add:

> Require attributable approval, applicable principal and environment conditions, evidence references, effective deployment identity, monitoring and rollback for adopted recommendations. Recompute eligibility after evidence withdrawal, contradiction or dependency changes. Preserve the prior decision and the reason for reversal.

Do not make centrally recommended settings irreversible or mandatory for incompatible principals.

### H32 — Second-principal onboarding (#138)

Add:

> Onboard a programme materially different from web-UI aesthetics using supported contracts and programme-owned extensions, without shared-core edits. Demonstrate its own source eligibility, objective, representation, evaluation predicate, intervention decision and protected evidence boundary. Record any abstraction that requires a domain-specific exception in the core.

Onboarding establishes extensibility, not empirical transfer. A synthetic principal can exercise structural and denial tests but cannot substitute for a materially different research programme when making a generalization claim.

### H34 — Evidence lifecycle and withdrawal (#140)

Add:

> Maintain dependency-aware impact assessment across sources, representations, generated derivatives, datasets, checkpoints, calibration records, findings, recommendations and releases. Preserve contradictory evidence and superseded decisions. Distinguish revocation of future authority from guarantees of deletion or unlearning.

### H39 — Compute economics (#142)

Adopt R07’s workload and attempt ledger, including:

> Compare authorized, equivalent workload profiles using total attributable cost per accepted result; report unsuccessful attempts, native units, billing assumptions, cost uncertainty and recovery. Require actual account-specific reconciliation for monetary rankings. Do not derive Colab GPU-hour costs from public cloud attachment prices or treat upstream API tariffs as observed proxy charges.

Retain H20/H21 prerequisites. A single feasible candidate is not evidence of price superiority.

### H40 — Adaptation decision framework (#163)

Adopt R08’s routing framework and add:

> Before significant adaptation expenditure, require a named and observable gap, qualified non-training comparator, explanation of excluded alternatives, supervision source, practical effect thresholds, protected behaviors, lifecycle workload and authorization. Record the resulting decision, uncertainty and reconsideration conditions.

Retain H18/H22/H23 prerequisites. Permit a fully satisfactory non-training-only outcome.

### H41 — Evaluator calibration (#143)

Adopt R11’s authority model and add:

> Version qualification by principal, population, representation, instrument, rubric and intended decision. Require independent references, coverage, agreement, decision-error estimates, uncertainty and prospective bias and drift probes. Permit explicitly unqualified diagnostic observations but deny unsupported automated decisions. Suspend authority following material changes or failed qualification.

Resolve the ds14 supervision identity, inflation denominator and uncertainty-procedure discrepancies before relying on the affected study. Retain #99 as the independent-human-evidence blocker.

### H42 — Isolation assurance (#144)

Adopt R12’s C01–C14 verification specification and add:

> Exercise every supported interface, resource, action, purpose and executor profile in both authorized and unauthorized contexts. Include interrupted jobs, credential substitution, cache reuse following revocation, digest membership, malicious loaders, evaluation leakage, wrong-purpose access, withdrawal and denial-audit completeness. Record unsupported profiles and separate backend-specific residue and side-channel claims.

Require zero unauthorized successes, mutations, disclosures, misdirected requests, unapproved reuse or missing denial audits in the covered matrix. Skipped applicable tests do not pass.

### H43 — Independent replication (#164)

Adopt R09’s E0–E5 scheme and add:

> Require independent reproduction within the original scope before controlled extension, and a materially different principal’s target-local evidence for E4. Require review of applicability, contrary outcomes, permissions, costs, safeguards and reversal before E5. Preserve negative, inconclusive, invalid and superseded studies. A duplicated source, renamed principal, repeated run or unapproved E4 result cannot independently create a shared default.

## Recommended implementation sequence

The following is a **[INFERENCE]** dependency and risk-reduction sequence, not a replacement for the complete issue dependency graph. Existing explicit blockers remain in force. Work packages not individually amended above retain their original scope pending the complete R01–R06 reconciliation.

| Phase | Principal work | Exit evidence |
|---|---|---|
| 0 — Establish the baseline | H01–H03; research-source reconciliation | Existing contracts, migration fixtures, known evidence gaps, conditional framework decisions and corrected bibliography disposition |
| 1 — Establish authority and identity | H04–H08 | Scoped principal operations, immutable manifests, correction history, attempted versus completed work, recovery and negative authorization evidence |
| 2 — Establish scientific evidence boundaries | Applicable research, representation, generation and dataset packages; H12/H16 | Attributable inputs, group-aware partitions, governed derivatives, exclusion and withdrawal semantics |
| 3 — Establish role and execution evidence | H18/H20/H21; applicable model/runtime packages | Authorized role-qualified candidate records, effective environments, attempt telemetry, recoverable artifacts and explicit unsupported configurations |
| 4 — Establish valid research decisions | H22–H26/H39–H41 | Registered alternative interventions, matched comparisons, calibrated or explicitly diagnostic evaluation, resource accounting and decision records |
| 5 — Preserve and generalize | H28/H32/H42 | First-principal migration parity, independent second-principal onboarding, applicable isolation qualification and regression evidence |
| 6 — Establish controlled learning and adoption | H30/H31/H34/H43/H44 | Approved transfer object, target-local evidence, contradiction handling, qualified adoption and demonstrated reversal |

Isolation, evidence integrity and authorization requirements apply from Phase 1 onward. H42’s independent assurance must not be interpreted as permission to defer basic security until Phase 5.

Similarly, H39 and H41 should help define the required telemetry and measurement boundaries early. Their empirical conclusions remain dependent on the requisite authorized observations.

### Minimum end-to-end proof

**[INFERENCE]** Before expanding the infrastructure portfolio, demonstrate one bounded workflow containing:

1. Registration of an existing principal and an authorized research objective.
2. Resolution of eligible, versioned source evidence and an appropriate partition.
3. A named capability gap with a relevant baseline and decision rule.
4. A permitted execution or deterministic non-model intervention with attributable inputs and outputs.
5. An interrupted attempt, successful recovery and rejection of an invalid reuse attempt.
6. An evaluator whose authority is explicit and appropriate to the decision.
7. A result that can legitimately be unfavorable or inconclusive.
8. Reconstruction of the evidence history without an external tracker.
9. Withdrawal of an input or permission and the resulting dependent eligibility changes.
10. A second principal attempting prohibited access and independently completing its own authorized workflow.

A deterministic fixture may establish the structural and recovery behavior of this proof. It must not be described as evidence of model quality, human evaluation, accelerator economics, hostile-code containment or successful scientific transfer.

## Acceptance and verification strategy

### Research-to-implementation separation

**[INFERENCE]** Record the following five types of evidence independently.

| Evidence type | Sufficient for | Not sufficient for |
|---|---|---|
| Primary-source review | Architectural comparison, published constraints and hypothesis formation | Workload-specific implementation success |
| Static repository inspection | Existing behavior, contracts, missing fields and identifiable seams | Runtime isolation, actual resource use or effectiveness |
| Deterministic contract tests | Schema behavior, authorization decisions, grouping, recovery and reproducible projections within the tested scope | Human validity or representative performance |
| Authorized remote execution | Effective runtime behavior, resource use, compatibility and registered measured outcomes | Independent human judgment or cross-domain generality by itself |
| Independent human or cross-principal study | The registered calibration or transfer claim under its actual conditions | Universal validity or permission to publish protected evidence |

### Integrated challenge scenarios

These are proposed verification cases, **not executed results**.

| Scenario | Required behavior | Work packages |
|---|---|---|
| The same byte sequence belongs to two principals with different permissions | No foreign membership disclosure, annotation reuse or implicit shared authority | H06/H07/H42 |
| An exercise uses a required but absent holdout freeze | The dependent export or study fails closed | H16/H28/H42 |
| A checkpoint exists after authorization is withdrawn | Resume and export are rejected; related artifacts receive eligibility review | H06/H08/H34/H42 |
| An external tracker is unavailable after a valid authoritative commit | Committed work remains reconstructible; projection recovery is distinct | H07/H08 |
| A storage operation is interrupted between artifact publication and completion | No false completion or duplicate committed operation | H07/H08/H21 |
| A model nominally supports a required objective but the resolved runtime does not | The configuration remains unsupported or fails qualification before substantive use | H18/H21/H22 |
| A training request has no named gap or relevant comparator | Significant adaptation expenditure is rejected | H23/H40 |
| A deterministic solution meets the registered target | The programme may select it without executing training | H23/H40 |
| A structurally valid model output has only unqualified aesthetic judgment | It may count toward structural validity, not independently accepted aesthetic quality | H25/H39/H41 |
| Failed attempts are omitted from an apparent low-cost placement | The economic comparison cannot pass reconciliation | H20/H21/H39 |
| A model alias or renderer changes after calibration | Affected evaluator authority is suspended pending equivalence evidence | H24/H41 |
| A calibration example appears as a derivative inside a retrieval index | The protected evidence boundary blocks affected use | H16/H41/H42 |
| A generic improvement runs on a second programme but has no comparative evidence | Onboarding or compatibility may pass; empirical transfer does not | H30/H32/H43 |
| A target-local replication demonstrates material harm | No pooled positive average overrides the regression; recommendation is reassessed | H26/H31/H43/H44 |
| A proposed solver requires untrusted code on an unsupported executor | Reject before import or execution, with a protected audit event | H06/H42 |
| A permitted research result contains protected source references | Publication requires a separately approved disclosure record | H06/H30/H43 |

These cases intentionally span multiple packages. Independent work-package completion should not be sufficient to close the epic if the relevant cross-package behavior has not been demonstrated.

## Limitations and replication status

### Evidence limitations

- R07–R12 were available as research notes rather than independently retrieved source records in this synthesis.
- R01–R06 were not available in full. Their exact evidence, contrary findings, conclusions and proposed package changes require a separate reconciliation pass.
- The #155 issue body and complete #109 dependency graph were not independently available for exact checkbox and dependency verification.
- R10’s original design-review bibliography remains missing. Its substitute claim audit is valuable but not equivalent to auditing the missing references.
- Some external literature in R08, R09 and R11 was reviewed at abstract level. No external effect sizes were independently reproduced.
- No implementation, integration, benchmark, model execution, human study or independent transfer experiment was performed.
- Existing implementation evidence concerns `dfd4595`; newer working-tree behavior is outside this synthesis.
- No work-package or issue closure is implied.

### Named follow-ups

**R13-A — Complete research reconciliation.** Obtain the complete R01–R06 notes and #155 issue requirements. Reconcile each exact recommendation and limitation against the contract, conflict, package-change and acceptance tables above. Record disagreements rather than resolving them through omission.

**R13-B — Research-basis closure.** Recover or formally correct the absent design-review bibliography and complete the outstanding framework distribution checks identified by R10.

**R13-C — Contract and recovery study.** Perform R10’s bounded adapter round-trip and interruption comparison, preserving first-principal and second-principal fixtures, corrected history and negative authorization evidence.

**R13-D — Qualified execution study.** After authorization and execution prerequisites, establish model/runtime compatibility and perform the applicable R07 matched workload comparisons. Keep monetary rankings blocked until actual billing evidence is available.

**R13-E — Intervention and evaluation study.** Resolve W10/W19 discrepancies, obtain the applicable human-study authorization, preserve independent evaluation evidence and perform R08’s complementary intervention comparison. Permit a non-training, negative or inconclusive result.

**R13-F — Isolation and transfer demonstration.** Exercise R12’s assurance matrix on actual supported deployments, then perform R09’s controlled engineering transfer and independent target-local replication. Do not combine these into a single onboarding pass.

**R13-G — Adversarial review.** Subject the proposed contract count, execution model, security assumptions, workload denominators, scientific decision rules and adoption process to R14’s independent challenge. Preserve accepted objections, rejected objections and the reasons for both.

### Replication status

**Not replicated.** This synthesis integrates existing published and repository evidence into a proposal. It reports no newly demonstrated capability, cost saving, quality improvement, successful intervention, calibration result or cross-principal transfer.

## Acceptance criteria

The exact #155 checkbox wording was not independently available. The following is a synthesis coverage assessment, not a claim of verified issue closure.

| Synthesis requirement | Status | Evidence or outstanding condition |
|---|---|---|
| Integrate research findings into a coherent architectural recommendation | **Partially met** | Three-plane architecture, authoritative contracts, decision gates and lifecycle separation specified; complete R01–R06 reconciliation remains outstanding. |
| Identify disagreements, contradictions and unresolved decisions | **Met for reviewed material** | Conflict resolutions and explicit empirical decision register provided. |
| Translate research into concrete changes to consuming work packages | **Met for reviewed material** | Proposed parent and package-level amendments, sequence and integrated challenge cases supplied. |
| Distinguish supported design decisions from unmeasured implementation claims | **Met** | Evidence types, confidence limits, authorization boundaries and replication status explicitly separated. |
| Preserve negative and inconclusive research outcomes | **Met in the recommendation** | Separate execution, validity, outcome, maturity, disclosure and adoption states; fail-closed promotion gates. |
| Verify the complete research corpus and exact issue acceptance criteria | **Not met** | R01–R06 and #155 issue-body reconciliation required. |
| Demonstrate implementation, operating assurance, economic placement or cross-principal benefit | **Not met; outside this synthesis** | Assigned to the named implementation and empirical follow-ups. |

**Research disposition:** Qualified architectural synthesis; retain the outstanding corpus-reconciliation requirement. The proposed design can guide review and dependency planning, but the evidence does not justify representing the complete research programme, #155, the consuming work packages or #109 as closed.

## Sources

The primary evidence for this note consists of the supplied research notes. Links below identify their issue or upstream evidence locations. They were not independently fetched during this synthesis.

### Research notes

| Source | Contribution | Retrieval status |
|---|---|---|
| R01–R06 | Extraction, model feasibility, representation, generated evidence, duplication and provenance interfaces | **[UNVERIFIED]** Full texts unavailable; interface requirements inferred only through R07–R12 cross-references |
| R07 — #150 | Authorized workloads, compute economics, accepted-result accounting, metering requirements and missing measurements | Full research note supplied |
| R08 — #151 | Capability-gap routing, non-training alternatives, controlled intervention comparisons, uncertainty and lifecycle cost | Full research note supplied |
| R09 — #152 | Reproduction, transfer, E0–E5, approval, contradictions and reversal | Full research note supplied |
| R10 — #111 | Existing implementation, framework selection, authoritative records, bibliography gap and conditional distribution decisions | Full research note supplied |
| R11 — #153 | Historical evaluation defects, calibration protocol, evaluator authority and independent-human blocker | Full research note supplied |
| R12 — #154 | Threat model, three-plane separation, C01–C14, withdrawal and assurance requirements | Full research note supplied |

### Repository and programme evidence

The following sources are cited through the originating notes, whose inspections refer to commit `dfd4595`:

- #109 — parent scope, first-principal identity, programme invariants and authorization boundaries.
- W18 #107, `docs/audits/training_experiments.md`, `docs/experiments/training_experiment_status.json` — preregistered training comparisons and unexecuted status, via R08.
- W10 #99, `docs/aesthetic_calibration_protocol.md`, `docs/independent_evaluation_protocol.md`, `bench/preregistration/{designer_calibration_v1,independent_evaluation_v1}.json` — human-study requirements, protocol discrepancies and release boundaries, via R11.
- `bench/artifacts/annotation_audit/20261228/RESULTS.md`, `docs/audits/annotation_reliability.md` — historical agreement and supervision defects, via R11.
- `AGENTS.md:64–95`, `training/colab_unsloth_sft.py`, `docs/training.md:219–235` — compute restrictions, existing recipe and compatibility uncertainty, via R07/R10.
- `src/ildivino/{schemas,ledger,hashing,licensing,model_profiles,train,paths,pipeline,collect,holdout,annotate,annotation_quality,pilot}.py`, `docs/schemas/ledger_event.json` — existing contracts, evidence mechanisms and single-principal assumptions, via R10–R12.
- `docs/STANDARDS.md:174–194`, `docs/CONVENTIONS.md`, `docs/schemas/finding_registry.json`, `src/ildivino/research_registry.py` — research completion convention, record portability and existing evidence distinctions, via R09/R10.

### Relevant external primary sources

The following were retrieved and assessed by the originating research workstreams, not independently rechecked for this synthesis.

| Source | Use |
|---|---|
| [Google Colab FAQ](https://research.google.com/colaboratory/faq.html), [Workspace add-ons](https://knowledge.workspace.google.com/admin/getting-started/editions/google-workspace-add-ons), [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing), [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) | R07: resource availability, pricing boundaries and unresolved actual proxy charges |
| [RAG](https://arxiv.org/abs/2005.11401), [RAFT](https://arxiv.org/abs/2403.10131), [PAL](https://arxiv.org/abs/2211.10435), [LoRA](https://arxiv.org/abs/2106.09685), [QLoRA](https://arxiv.org/abs/2305.14314), [Design2Code](https://arxiv.org/abs/2403.03163) | R08: alternative intervention mechanisms and limits of transfer to the aesthetic task |
| [What is replication?](https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.3000691), [WILDS](https://proceedings.mlr.press/v139/koh21a.html), [DomainBed](https://arxiv.org/abs/2007.01434), [Registered Reports](https://www.cos.io/initiatives/registered-reports) | R09: replication, domain shift, selection sensitivity and outcome-independent review |
| [SQLite deployment guidance](https://www.sqlite.org/whentouse.html), [Arrow](https://arrow.apache.org/overview/), [Parquet](https://parquet.apache.org/docs/overview/), [fsspec](https://filesystem-spec.readthedocs.io/en/latest/), [PROV-DM](https://www.w3.org/TR/prov-dm/), [MLflow](https://mlflow.org/docs/latest/index.html) | R10: infrastructure boundaries, replacement opportunities and unsupported operational assumptions |
| [MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685), [MLLM as a UI Judge](https://arxiv.org/abs/2510.08783), [Judging the Judges](https://arxiv.org/abs/2406.07791), [Reporting judge evaluations](https://arxiv.org/abs/2511.21140) | R11: conditional validity, domain specificity, bias and uncertainty |
| [NIST SP 800-207](https://doi.org/10.6028/NIST.SP.800-207), [OWASP authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP multi-tenancy](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html), [Kubernetes multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/), [PEP 578](https://peps.python.org/pep-0578/) | R12: access mediation, tenant boundaries, worker isolation and limits of in-process enforcement |

The complete source qualifications, retrieval failures, abstract-only limitations and contradictory evidence remain in the originating research notes. Their inclusion here does not strengthen their original evidence status.

## Implications for Il-Divino

| Finding | Consumer | Status at `dfd4595` |
|---|---|---|
| Portable schemas, digest provenance, correction history and deterministic exports are useful extraction foundations | H01/H04/H07 | **Implemented** for the existing principal; shared semantics deferred |
| Existing ownership and execution state are implicit and single-principal | H04–H08 | **Deferred** — authenticated scope, isolation and recovery required |
| Existing evaluation and calibration primitives should be retained | H24/H25/H41 | **Implemented** in the principal; independent qualification deferred |
| Historical model audit failed the exact-agreement criterion | H41 | **Recorded historical evidence**; current human validity not statically checkable |
| Blinded human preference remains the applicable release authority | H26/H41 | **Preregistered policy**; independent evidence deferred |
| W18 provides useful controlled training comparisons but not a complete intervention-selection framework | H23/H40 | **Implemented in preregistration only**; execution and additional controls deferred |
| Colab and proxy placement require actual comparable metering | H20/H21/H39 | **Not statically checkable** |
| Existing training recipe compatibility requires effective-environment validation | H18/H21/H22 | **Not statically checkable** |
| Principal-isolated storage, execution, evaluation and recovery require independent assurance | H06/H42 | **Deferred**; runtime assurance not statically checkable |
| A second programme must be onboarded without changing the common core | H32 | **Deferred** |
| A generic improvement requires target-local evidence before a shared-benefit claim | H30/H43 | **Deferred**; actual benefit not statically checkable |
| Adoption and reversal require evidence-aware, current eligibility | H31/H34/H44 | **Deferred** |
| Complete synthesis and source verification require remaining research reconciliation | H01/H02/R13 | **Deferred** |

## Deliberate non-claims

- No replacement of Il-Divino’s domain-specific scientific objectives, source policies, aesthetic rubric or human release requirements is recommended.
- No claim that the current repository already provides multi-principal isolation, recoverable distributed execution or independently verified exposure controls.
- No claim that every proposed contract needs its own service, database table, framework or deployment.
- No claim that an optional framework improves performance or satisfies full recovery and security requirements.
- No claim that public tariffs establish actual Colab or ProxyCLIAPI charges.
- No claim that a particular model, runtime, representation, adaptation technique or host is preferable for Il-Divino.
- No claim that generated examples, fingerprints, matching digests or agreement between models establish scientific independence.
- No claim that existing judges are independently calibrated or authorized to determine release.
- No claim that a second principal’s successful onboarding demonstrates transferable research benefit.
- No claim that a reviewed generic implementation grants permission to transfer private examples, prompts, datasets, adapters or learned behavior.
- No claim that withdrawal can erase information already exported or learned by a model.
- No claim that E5 is universal scientific truth or independent permission to publish.
- No claim that complete R01–R06 findings, the missing design-review bibliography or the exact #155 acceptance conditions have been verified.
- No authorization for external expenditure, human recruitment, restricted data sharing, model execution, implementation closure or release.

## Retrieval requests

1. Complete R01–R06 research notes, including issue links, acceptance criteria, source limitations, plan amendments and exact consumer mappings.
2. #155 — exact synthesis requirements, acceptance criteria and expected deliverable.
3. #109 — complete current invariants, work-package dependencies and original design-review bibliography or corrected source reference.
4. #111 — disposition of bibliography and unresolved release-specific distribution terms.
5. #127 and #128 — exact execution and metering responsibilities for the shared attempt contract.
6. #131, #132 and #133 — exact evaluator, analysis and regression boundaries.
7. #156 — adversarial findings and required amendments before treating this synthesis as the settled design basis.
