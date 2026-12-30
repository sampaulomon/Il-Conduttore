# R09 — When findings generalise across research principals

Issue: #152 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** Research methodology for transferring findings, independently replicating them and publishing qualified shared recommendations. Primary research, first-party publication guidance and repository evidence reviewed. No cross-principal experiment has been executed. All proposed harness rules and thresholds below are `[INFERENCE]`, not established empirical results.

## Verdict

**Accept the hypothesis with one important distinction: a finding remains principal-scoped until independently replicated, but an authorised, generalised proposal may leave the originating principal earlier for the purpose of testing it.** Confidence is **high** in the need to separate reproducibility, transfer and generalisation; **moderate** in the proposed E0–E5 operational gates.

A shared recommendation requires independent evidence from a materially different principal, explicit applicability conditions, consideration of contradictory results and recorded approval. It must not become a harness default merely because its originating study succeeded.

The evidence cannot establish that any existing Il-Divino finding transfers, that two principals constitute a representative population, or that a particular numerical replication threshold is appropriate. Those are empirical questions for H30 and H43, not results of this review.

## Findings

### Repeating a result is not demonstrating transfer

Nosek and Errington define replication through its diagnostic relationship to an earlier claim: the study should be capable of changing confidence in that claim whatever its outcome. They explicitly distinguish replication from generalisation testing: every replication introduces some changed conditions, but not every generalisation test meaningfully tests the original claim. [What is replication?](https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.3000691)

Desai et al. distinguish same-team repeatability, external reproduction with original materials, independent reimplementation, and replication involving deliberate changes to experimental conditions. Their framework is a proposed terminology rather than a binding standard, but it provides useful distinctions for the harness. [Desai et al., §§3.1, 3.4](https://arxiv.org/html/2407.10239v1)

Pineau et al. describe a reproducibility programme combining code submission, an external reproducibility challenge and a checklist. Reproduction using the original code and data is valuable reliability evidence; it does not itself establish performance on a different research problem. [NeurIPS reproducibility programme report](https://www.jmlr.org/papers/v22/20-303.html)

**[INFERENCE]** Record three independent properties:

1. **Execution reproducibility:** can the original result be obtained under controlled conditions?
2. **Claim replication:** does new evidence support the same substantive proposition?
3. **Scope extension:** which materially different populations and conditions have actually been tested?

A second principal replaying the original examples through the same implementation provides little scope-extension evidence. Conversely, a principal using an entirely different metric and intervention may demonstrate infrastructure reuse without testing the original claim.

### Cross-domain performance can reverse the apparent conclusion

WILDS examined ten datasets incorporating naturally occurring distribution shifts, including hospital, geographic, temporal and camera-location changes. Standard training produced substantially lower out-of-distribution performance on each dataset, and existing shift-handling methods did not eliminate the gap. [Koh et al., ICML 2021](https://proceedings.mlr.press/v139/koh21a.html)

Gulrajani and Lopez-Paz found that experimental conditions and model-selection strategies substantially affect domain-generalisation comparisons. Carefully implemented empirical risk minimisation achieved state-of-the-art performance across the datasets they examined, challenging assumed gains from specialised methods. [In Search of Lost Domain Generalization](https://arxiv.org/abs/2007.01434)

Wang et al. explicitly study negative transfer: knowledge from a less-related source can harm target performance. [Characterizing and Avoiding Negative Transfer](https://arxiv.org/abs/1811.09751)

There is also positive evidence against an excessively restrictive rule: Locatello et al. demonstrated learned representations useful across several different evaluation tasks, including covariate shift, fairness and abstract reasoning. That establishes transfer under their tested conditions, not a general guarantee. [Weakly-Supervised Disentanglement Without Compromises](https://proceedings.mlr.press/v119/locatello20a.html)

**[INFERENCE]** The harness should permit successful transfer claims, but require a target-local comparison. Success means improvement over an appropriate target baseline, not merely that an imported intervention runs or reaches an acceptable absolute score.

### Replication outcomes are multidimensional

The Open Science Collaboration’s replication of 100 psychology studies obtained substantially different replication rates depending on the criterion: 36% of replication results were statistically significant, 47% of original effect sizes fell within the replication confidence interval, and 39% were judged subjectively to have replicated. These measures answer different questions. [Open Science Collaboration, 2015, retrieved paper](https://langcog.stanford.edu/papers_new/osc-2015-science.pdf)

Many Labs 2 preregistered replications of 28 findings across 125 samples. Twenty-one replication effects were smaller than their originals, nine had the opposite direction, and eleven showed statistically significant heterogeneity across settings. Importantly, the authors attributed more observed variation to the effect being studied than to the sample or setting. [Klein et al., retrieved manuscript](https://research.vu.nl/ws/files/101283934/Many_Labs_2_Investigating_Variation_in_Replicability_Across_Samples_and_Settings.pdf)

These psychology results are not estimates of ML replication rates. Their methodological relevance is the observed disagreement between replication criteria and the need to examine both common effects and variation.

Yarkoni argues that statistical analysis must reflect the actual populations over which a verbal claim intends to generalise, including stimuli, tasks and research sites rather than participants alone. [The generalizability crisis, abstract](https://www.cambridge.org/core/journals/behavioral-and-brain-sciences/article/abs/generalizability-crisis/AD386115BA539A759ACB3093760F4824)

**[INFERENCE]** Thousands of observations from two principals do not constitute thousands of independent principal-level replications. Two deliberately selected principals can establish a bounded transfer result, not general validity across arbitrary programmes.

### Repository evidence supports the distinction but not the maturity model

The existing evidence audit explicitly warns against counting repeated citations of the same study or derivative repositories as independent corroboration (`docs/audits/research_evidence.md:127-133`). It also records examples where perceptual judgements must not be interpreted as actual usability improvements (`docs/audits/research_evidence.md:142-145`).

The finding registry already separates evidence grade from implementation disposition (`docs/schemas/finding_registry.json:31-55,124-172`). Its generated records preserve unmapped evidence rather than inventing grades (`research/findings.json:38868`). The registry validator is concerned with integrity, cross-checks and utilisation coverage (`src/ildivino/research_registry.py:1-6,100-109`).

The existing independent evaluation protocol offers a useful precedent: frozen preregistration, explicit execution blockers, retained protocol versions and release that fails closed on missing, unknown or synthetic-only evidence (`docs/independent_evaluation_protocol.md:3-8,351-355`; `bench/preregistration/independent_evaluation_v1.json:3,6-7`).

**[INFERENCE]** Extend those practices, but do not reinterpret an existing evidence grade, implementation status, successful execution or preregistration as a cross-principal maturity level. The pinned inspection found no existing E0–E5 protocol.

## Decision / recommendation

### 1. Adopt a claim-scoped E0–E5 evidence ladder

**[INFERENCE]** Maturity belongs to a versioned claim with a specified scope, not to a paper, repository, implementation or principal as a whole.

| Level | Required evidence | Permitted interpretation |
|---|---|---|
| **E0 — Hypothesis** | Falsifiable proposition, originating context, intended benefit, plausible failure conditions and proposed test | Candidate for investigation only |
| **E1 — Observed** | Attributable observation with inputs, conditions, comparator where applicable, outcome and known limitations | Observed in the originating principal |
| **E2 — Repeated** | Separate executions or observations under the original design, with variation and all attempts recorded | Repeatable under the specified original conditions |
| **E3 — Controlled reproduction** | Independent reviewer or operator reproduces the result under a frozen protocol; records reused materials, controls, uncertainty and deviations | Reproduced within the original scope; eligible for controlled transfer testing |
| **E4 — Independent cross-domain** | A materially different principal independently tests the same substantive claim using its own authorised evidence and target baseline; registered success criteria satisfied | Supported across the named source and target conditions only |
| **E5 — Qualified recommendation** | E4 evidence reviewed alongside contradictions, applicability limits, costs, permissions, regression coverage, adoption and rollback provisions; accountable approval recorded | Eligible for a scoped shared recommendation, not automatic universal adoption |

An independently validated conceptual variant must identify which components changed and why its outcome remains diagnostic of the original claim. If the proposition itself changes, create a linked new claim rather than silently promoting the old one.

Keep **maturity**, **outcome**, **publication permission** and **adoption status** separate. A high-maturity investigation can yield a negative result. An E4-supported finding can remain private. An E5 recommendation can remain disabled for incompatible principals.

### 2. Classify the transferable object before authorising it

**[INFERENCE]** Apply the discovery categories required by H30.

| Category | Candidate transferable object | Required target evidence |
|---|---|---|
| Engineering | Generic implementation, invariant or defect correction | Compatibility, functional regression and relevant resource measurements |
| Methodological | Study design, evaluation procedure or sampling strategy | Independent comparison demonstrating the claimed improvement in validity, precision or cost |
| Algorithmic | Domain-neutral algorithm or recipe | Target-local matched baseline, behavioural safeguards and uncertainty |
| Operational | Scheduling, execution or recovery policy | Representative target workload under stated environment and resource constraints |
| Domain | Substantive finding about a particular population or activity | Independent evidence that the same construct and conditions exist in the target; otherwise retain locally |

An improvement to checkpoint recovery does not require demonstrating that an aesthetic preference generalises. A better UI preference predictor does not justify imposing UI-specific evaluation criteria on a different programme.

Generic engineering compatibility evidence may justify making an **optional** implementation available under #109, INV18. It does not justify a general empirical-benefit claim or adoption as a shared default on one principal’s success.

### 3. Use a controlled, directional replication protocol

**[INFERENCE]** Register each source-to-target comparison separately.

1. **Freeze the claim.** Specify intervention, comparator, expected direction, target population, independent sampling unit, outcome, practical improvement threshold, protected capabilities and disconfirming results.
2. **Establish independence.** Record principal identity, operators, data ancestry, implementation lineage, evaluators, shared infrastructure and prior target exposure. A different principal identifier alone is insufficient. Require independent execution and review; disclose common dependencies rather than representing them as independent evidence.
3. **Authorise the transfer object.** Export only an approved generic specification or implementation and neutral test materials. Keep originating examples, research records, prompts, learned weights, behavioural fingerprints and private telemetry within their original boundary unless separately authorised under a different study. H30’s demonstration must not depend on exporting them.
4. **Select the target before examining results.** Document why its objective, population, data-generating process or operating environment is materially different, while the claim remains meaningful. If the target cannot test the claim, mark it inapplicable, not failed or passed.
5. **Freeze the comparison.** Compare the candidate with the target’s current qualified baseline on the same eligible target units. Match or disclose data, selection, adaptation and compute budgets. Record unsuccessful attempts, exclusions, stopping rules and protocol deviations.
6. **Evaluate independently.** Keep confirmatory target evidence unavailable to development and selection. Record target-informed adaptation as such; do not call it unseen-domain generalisation.
7. **Publish the disposition.** Retain supporting, conflicting, inconclusive and invalid outcomes, with reasons and scope. A failed or skipped execution is not evidence of no effect.

Preregistration distinguishes planned tests from analyses generated after observing outcomes; it does not invalidate exploratory research. [Nosek et al., The preregistration revolution](https://pmc.ncbi.nlm.nih.gov/articles/PMC5856500/); [Center for Open Science guidance](https://www.cos.io/initiatives/prereg).

### 4. Decide transfer using target-local effects and uncertainty

**[INFERENCE]** For target \(t\), orient utility so higher is better and estimate:

\[
\Delta_t=U_t(\text{candidate})-U_t(\text{target baseline}).
\]

Before unblinding, specify the smallest worthwhile gain \(\delta_t\), maximum tolerated harm \(h_t\), uncertainty method and confidence level. Let \([L_t,H_t]\) be the resulting interval.

| Outcome | Decision rule |
|---|---|
| Beneficial transfer | \(L_t>\delta_t\), all mandatory safeguards satisfied |
| Detrimental transfer | \(H_t<-h_t\), or a confirmed mandatory regression |
| Inconclusive | Neither claim established, including insufficient precision |
| Non-inferior | \(L_t>-h_t\) when non-inferiority was the registered objective; not evidence of superiority |

An invalid comparison receives a separate validity disposition and cannot promote a claim.

Use paired analysis for matched target units, preserve dependence groups during resampling, and distinguish training-run variability from sampling uncertainty. Report raw per-principal effects, costs and regressions before any aggregation. Specify multiplicity handling for confirmatory comparisons.

Agarwal et al. demonstrated how aggregate point estimates can mislead in few-run RL evaluation and advocate interval estimates and performance profiles. [NeurIPS 2021](https://proceedings.neurips.cc/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html). Hwang et al. found limitations in average-domain performance as a generalisation measure. [Towards a Better Evaluation of Out-of-Domain Generalization](https://arxiv.org/abs/2405.19703).

**[INFERENCE]** Neither a pooled average nor a majority vote may override a material target regression. With sufficiently many comparable independent datasets, methods such as those evaluated by [Demšar](https://www.jmlr.org/papers/v7/demsar06a.html) may apply. They are not a reason to perform principal-population significance tests on two purposively selected programmes.

### 5. Publish through an explicit review boundary

**[INFERENCE]** Use a two-stage review model inspired by [Registered Reports](https://www.cos.io/initiatives/registered-reports):

- **Before outcomes:** approve the research question, replication design, independence assessment, resource limits, permissions and publication scope.
- **After outcomes:** review protocol adherence, alternative explanations, uncertainty, negative evidence, limitations and the precise claim supported. Do not make availability of the result depend on its direction.

Maintain a private evidence record and a separately authorised publication record. The latter contains the claim and version, category, permitted scope, maturity, conditions, comparator, approved outcome summary, known counterevidence, limitations, permitted uses, review decision and withdrawal mechanism. Keep protected provenance resolvable by authorised reviewers without exposing private paths, identifiers or content to recipients.

The [NeurIPS Paper Checklist](https://neurips.cc/public/guides/PaperChecklist) asks authors to match generalisation claims to evidence, discuss limited datasets and runs, and identify reproducibility materials. It permits justified limitations on disclosure; a checklist is not permission to redistribute restricted materials.

External publication, sharing datasets, paid compute and human evaluation require explicit owner authorisation under #109. An internal maturity transition does not grant any of those permissions.

### 6. Treat contradiction and withdrawal as normal lifecycle events

**[INFERENCE]** Preserve every replication attempt under the claim version. A credible contradictory result triggers reassessment of applicability, not deletion of either observation.

- A valid negative result within the recommended scope suspends automatic adoption pending review.
- A narrower supported recommendation requires an explicit scope revision and justification; post-hoc exclusions remain exploratory until independently tested.
- Source withdrawal triggers an impact assessment across dependent findings, recommendations and releases.
- Record rejected alternatives and the decision to retain, narrow, suspend or withdraw the recommendation. Maintain rollback to the last qualified implementation.

Historical evidence remains immutable; current eligibility is recomputed from admissible evidence and approvals.

## Plan changes (per affected work package H##: concrete text to add or alter)

### H30 — Establish controlled cross-principal learning (#159)

**[INFERENCE] Add to scope:**

> Distinguish permission to test a generalised proposal from permission to publish a supported finding. Classify the discovery, define the smallest transferable object and review its permissions and disclosure risks. Preserve private evidence locally. Require a target-owned baseline, independent execution, explicit applicability conditions and a complete result record. Successful transfer of an engineering improvement establishes the measured target benefit, not a universal research conclusion.

**Add acceptance evidence:**

> Record source and target claim versions, authorised transfer contents, negative isolation checks, target comparison, uncertainty or deterministic invariant evidence, regression coverage and rollback. Demonstrate that the receiving principal obtained no originating research, examples or behaviour. A generic implementation merely executing does not establish benefit.

### H43 — Replicate findings across principals (#164)

**[INFERENCE] Add to scope:**

> Implement E0–E5 as versioned claim-level evidence states with separate outcome, publication, recommendation and adoption decisions. Require diagnostic independent replication on a materially different principal for E4, and explicit reviewed conditions and approval for E5. Preserve contradictory findings, dependency disclosures, failed attempts and superseded decisions.

**Add acceptance evidence:**

> Show that repeated runs, source-only reproduction, duplicated evidence, target-informed selection, missing permissions, unresolved material contradictions and unapproved E4 findings cannot independently create a harness default. Demonstrate scope-limited approval, subsequent suspension after contradictory evidence, impact assessment and rollback. Record the evidence for every transition.

## Cross-workstream (conflicts, dependencies)

- H12 and H34: claim versions, supporting and contradicting evidence, rejected alternatives and withdrawal impact.
- H06, H07, H16 and H42: enforce disclosure boundaries and establish evidence ancestry without copying private assets between principals. R05/R06 similarity evidence cannot by itself prove independence.
- H23, H25, H26 and H41: comparison outcomes, uncertainty, mandatory regressions and calibrated evaluation. R08 adaptation gains require matched target-only controls.
- H32 proves onboarding without shared-core edits, not transfer. H31 and H44 must preserve qualified adoption and reversal.
- #109 proposes separate harness research notes. At `dfd4595`, `docs/STANDARDS.md:174-194` still ties completion to the principal’s `research/` pipeline. **[INFERENCE]** Amend that rule for harness research rather than automatically incorporating this methodology into Il-Divino training inputs.

## Limitations and replication status

No experiment, training run, benchmark or independent replication was performed. Both affected work packages report a single principal and remain blocked on their stated dependencies. The literature does not calibrate the proposed E-level transitions or establish universal practical-effect thresholds.

**Named follow-up — H30 controlled engineering transfer, not run.** `[INFERENCE]` After H32, test whether a generic selective-recomputation improvement reduces unnecessary remote computation without changing required outputs. On Colab T4/L4, compare baseline and candidate on independently owned target workloads with identical registered interruption and input-change scenarios. Measure recomputed work, elapsed time, resource cost, output correctness, lineage and unauthorised access. Pass only if the preregistered improvement criterion is met, all correctness and isolation checks pass, and rollback succeeds. Establish effect thresholds from target operational requirements before observing confirmatory results.

**Named follow-up — H43 independent replication, not run.** `[INFERENCE]` Have an independent operator reproduce the originating effect, then test the frozen proposition on a materially different principal using target-local materials and a preregistered comparison on Colab T4/L4 or ProxyCLIAPI as appropriate. Record beneficial, detrimental or inconclusive effects. E4 requires a valid independent positive replication of the stated benefit; E5 additionally requires review and approval. The investigation remains reportable if the replication fails.

## Acceptance criteria (each checkbox from the issue: met or not met, with why)

- [x] **Transfer, replication and publication method.** Met at the research-design level: classification, authorisation, E0–E5 gates, comparative design, outcome rules, publication review and withdrawal procedure specified. Demonstrated transfer remains assigned to H30/H43.
- [x] **Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts.** Met. The methodological hypothesis is accepted with the proposal-versus-recommendation qualification; actual cross-principal benefit remains untested.

Neither checkbox constitutes completion of H30, H43 or the parent epic.

## Sources (URL, what it supports, fetched or not)

All sources below were fetched on 2026-12-30 through the coordinated retrieval run. Abstract-only evidence is identified; no claim relies on inaccessible full text.

| Source | Evidence used | Status |
|---|---|---|
| #152, #109, H30, H43 | Question, invariants, permissions, dependencies and acceptance | Fetched, GitHub issue bodies |
| Repository snapshot | Registry, audits, standards and preregistration precedents cited by path and line above | Retrieved locally via pinned Git objects; web URL not independently fetched |
| [Nosek & Errington](https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.3000691), [Desai et al.](https://arxiv.org/html/2407.10239v1), [Pineau et al.](https://www.jmlr.org/papers/v22/20-303.html) | Diagnostic replication, validation terminology and reproducibility programme | Fetched; PLOS text, arXiv sections, JMLR abstract |
| [WILDS](https://proceedings.mlr.press/v139/koh21a.html), [DomainBed](https://arxiv.org/abs/2007.01434), [Wang et al.](https://arxiv.org/abs/1811.09751), [Locatello et al.](https://proceedings.mlr.press/v119/locatello20a.html) | Distribution shifts, selection sensitivity, negative and positive transfer | Fetched, abstracts |
| [Open Science Collaboration](https://langcog.stanford.edu/papers_new/osc-2015-science.pdf), [Many Labs 2](https://research.vu.nl/ws/files/101283934/Many_Labs_2_Investigating_Variation_in_Replicability_Across_Samples_and_Settings.pdf) | Empirical variation in replication outcomes | Fetched, paper/manuscript PDFs |
| [Yarkoni](https://www.cambridge.org/core/journals/behavioral-and-brain-sciences/article/abs/generalizability-crisis/AD386115BA539A759ACB3093760F4824), [Agarwal et al.](https://proceedings.neurips.cc/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html), [Hwang et al.](https://arxiv.org/abs/2405.19703), [Demšar](https://www.jmlr.org/papers/v7/demsar06a.html) | Generalisation units, uncertainty, aggregation limitations and multiple-dataset comparisons | Fetched, abstracts |
| [Nosek et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC5856500/), [COS preregistration](https://www.cos.io/initiatives/prereg), [COS Registered Reports](https://www.cos.io/initiatives/registered-reports), [NeurIPS checklist](https://neurips.cc/public/guides/PaperChecklist) | Prospective design, outcome-independent review and reporting | Fetched, PMC abstract and first-party guidance |

## Implications for Il-Divino

| Finding → consuming work package | Status |
|---|---|
| Existing research registry distinguishes evidence quality and utilisation → H12 | **Implemented** for the existing principal; shared maturity and scope transitions deferred |
| Frozen independent evaluation and fail-closed release precedent → H23/H43 | **Implemented** as a principal-specific protocol; execution and independent replication deferred |
| Shared engineering improvement requires authorised target-local comparison → H30 | **Deferred** |
| E0–E5 transitions and contradiction-aware recommendation gates → H43 | **Deferred** |
| Absence of shared ancestry and meaningful independence of the target investigation → H16/H42/H43 | **Not statically checkable** in full; requires provenance evidence and accountable review |
| Transfer of UI-aesthetic findings to another research population → H30/H43 | **Not statically checkable**; requires an appropriate independent study |
| Reversible adoption with traceable evidence → H31/H44 | **Deferred** |

## Deliberate non-claims

- No existing Il-Divino finding has been shown here to transfer to another principal.
- Two principal identifiers, two successful executions or two citations do not establish independent replication.
- E5 is a proposed governance decision, not a scientific guarantee or permission to publish private evidence.
- No universal number of seeds, sample size, significance threshold, effect margin or minimum domain count is asserted.
- A same-data reproduction is not independent cross-domain evidence; a successful onboarding is not a demonstrated research benefit.
- A negative or inconclusive replication is a valid research output, not a completed positive transfer demonstration.
- No protected research, training examples, model behaviour or private evaluation artifacts need to cross principal boundaries to demonstrate the proposed engineering-transfer method.
