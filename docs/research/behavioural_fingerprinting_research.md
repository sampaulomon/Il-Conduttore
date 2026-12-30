# R06 — Behavioural fingerprints for capability drift and promotion gates

Issue: #149 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope:** Statistical characterisation of model behaviour for the shared harness, including Il-Divino’s nine requested probe families, repeatability, drift detection and capability-preserving promotion.  
**Evidence status:** Primary literature and pinned repository evidence retrieved; external results are author-reported, not independently reproduced. No Il-Divino fingerprint measurements exist in the retrieved evidence. Proposed experimental parameters and decision rules are marked `[INFERENCE]`.

## Verdict

**Adopt behavioural fingerprints as versioned statistical measurements, not cryptographic identities.** Confidence: high in this distinction; moderate in the proposed measurement architecture; low in any claim that a specific Il-Divino probe family or numerical drift threshold has already been validated.

The most promising probes for separating capability change from stochastic variation are **paired, objectively scorable functional tests, invariance tests and directional perturbations**, supplemented by repeated distributional measurements. For Il-Divino, begin with spatial relations, explicit hierarchy constraints, measurable typography and contrast, and correction of controlled defects. Critique consistency, stylistic exceptions, confidence and irrelevant-context resistance need separate calibration because their interpretation depends more heavily on the reference answer, evaluator or interaction protocol. `[INFERENCE]`

Current research demonstrates that output distributions can distinguish deployments and detect changes, but also that decoding settings, inference infrastructure and application wrappers can alter fingerprints without establishing a change in underlying capability. [DistDNA](https://arxiv.org/abs/2611.27831), [Stability Monitor](https://arxiv.org/abs/2603.19022) and [Fingerprinting Inference Systems](https://arxiv.org/abs/2605.29979) directly support that distinction.

**The evidence cannot settle which of the nine Il-Divino probe families is sufficiently stable, how many repetitions are necessary, or what numerical degradation is acceptable for promotion.** No retrieved study validates those decisions on this programme’s visual-design tasks. H26 should therefore implement a calibration procedure and fail-closed promotion contract rather than inherit numerical thresholds from unrelated model-identification experiments.

## Findings

### 1. Five identities must remain separate

`[INFERENCE]` Define five distinct records. Equality at one level does not establish equality at another.

| Identity | Evidence to retain | What matching establishes |
|---|---|---|
| Artifact | Full SHA-256 of checkpoint files, adapters, tokenizer assets and other immutable inputs; manifest of their composition | Matching recorded artifact bytes, subject to integrity of the manifest |
| Architecture | Versioned structural specification: model class, topology, dimensions, modalities and relevant architectural configuration | Matching declared structure, not learned parameters |
| Effective model | Base revision plus applied adapters, merge configuration, quantization representation, tokenizer and input/output transformations | Matching declared effective-model composition where observable |
| Execution | Runtime and version, hardware, kernels, decoding settings, seed support, request construction, tools, route and acquisition window | Matching recorded execution conditions, not guaranteed deterministic output |
| Behaviour | Probe-conditional empirical distributions, measurements, uncertainty and protocol revision | Observed agreement or difference under the tested protocol |

For hosted endpoints, unavailable artifact, architecture or execution fields must remain **unknown**, not be reconstructed from an advertised model identifier. A provider’s backend identifier belongs in execution provenance.

The archived [OpenAI reproducibility example](https://cookbook.openai.com/examples/reproducible_outputs_with_the_seed_parameter) explicitly describes seed determinism as best-effort and acknowledges different outputs even with matching request parameters and backend fingerprint. It is historical evidence of a failure mode, not a guarantee about current endpoint capabilities.

At `dfd4595`, Il-Divino already distinguishes full content hashes from shortened deduplication keys in `src/ildivino/hashing.py:1–48`. Its benchmark documentation defines `prompt_sha256` as the hash of canonical suite bytes. `[INFERENCE]` Reuse these conventions for fingerprint protocols and artifacts; do not substitute a hash of generated text for a behavioural measurement.

### 2. What existing research actually discriminates

| Primary evidence | Reported result | Relevance and boundary |
|---|---|---|
| [CheckList](https://aclanthology.org/2020.acl-main.442/) | Capability-by-test-type methodology; its [arXiv abstract](https://arxiv.org/abs/2005.04118) reports practitioners created twice as many tests and found almost three times as many bugs with the methodology. | Supports systematic probe design. It does not establish repeated-measurement stability on visual tasks. The two issue references are the same paper, not independent confirmation. |
| [LLMmap](https://arxiv.org/abs/2407.15847) | Authors report over 95% identification accuracy across 42 versions with as few as eight interactions. | Evidence of discriminative signal among evaluated references, not evidence that eight examples suffice to detect a capability regression. |
| [Behavioural Fingerprinting of Large Language Models](https://arxiv.org/abs/2509.04504) | Across 18 models, the authors report convergence in some reasoning behaviours but substantial differences in sycophancy and semantic robustness. | Supports measuring separate behavioural dimensions; its judge-based study does not validate Il-Divino’s judge or rubric. |
| [DistDNA](https://arxiv.org/abs/2611.27831) | Decoding changes can produce response differences comparable to checkpoint changes. Promptwise distributional comparison improved identification over the reported baseline across 115 checkpoint entries. Finite-sample contributions to expected squared distance decrease as $O(1/R)$ for equal repeat counts. | Strong justification for estimating within-model variation first. The stated rate is not a universal sample-size prescription or a bound on regression-detection power. |
| [Stability Monitor](https://arxiv.org/abs/2603.19022) | Fixed prompts, sampled output distributions, summed energy distance, permutation evidence and sequential change detection; controlled changes included model version, inference stack and quantization. | Closest match to endpoint monitoring. Detecting a changed distribution still does not establish the direction or practical importance of a capability change. |
| [One Token Is Enough](https://arxiv.org/abs/2607.10252) | Across 165 models, the authors report 59.5% family attribution versus 18.4% chance, and 7.3% equal error rate with their full battery. | Cheap categorical sentinels can carry signal; the nonzero error rate and unrelated task prevent their use as release gates. |
| [LIDAR](https://arxiv.org/abs/2609.28559) | Separate coding-agent harness references yielded 91.39–98.89% closed-set top-1 accuracy; balanced accuracy with unregistered same-family models was 79.58–80.42%. | Supports execution-context-specific references and testing unfamiliar alternatives rather than assuming closed-set identification generalises. |

There is important counterevidence. [Cai et al.](https://arxiv.org/abs/2504.04715) report that text-based substitution tests were query-intensive and missed subtle changes, while production nondeterminism undermined log-probability methods. [Zhu et al.](https://arxiv.org/abs/2506.06975) instead report effective rank-based auditing against an authentic locally deployed reference. These results concern different verification conditions; the latter requires reference access that a hosted-only programme may not possess.

[Wimbauer et al.](https://arxiv.org/abs/2605.29979) identify inference-system components from prompt-response behaviour, and [IRIS](https://arxiv.org/abs/2607.20860) reports flagging 14 of 15 same-model cross-provider pairs in a live audit. `[INFERENCE]` Runtime differences must be measured as their own experimental factor, not automatically classified as model regressions.

Finally, [Nasery et al.](https://arxiv.org/abs/2509.26598) report adaptive attacks bypassing ten fingerprinting schemes while retaining high utility. `[INFERENCE]` Behavioural evidence is unsuitable as a security attestation or proof of ownership.

### 3. Il-Divino has reusable components, not a calibrated fingerprint

At `dfd4595`, H26 explicitly records no behavioural probes. The pinned independent evaluation audit reports a hosted baseline of only 12 tasks, `design_score` 3.0583 with 95% CI [2.7998, 3.2835], and no candidate comparison. That is not a repeatability estimate.

The training status records zero training runs and no checkpoints. The quantization audit states that the gateway-served precision pair was structurally scored only and cannot support hardware-controlled quantization or quality claims.

Useful existing components include the accessibility and typography signals, the versioned aesthetics rubric, and the independent evaluation preregistration. The signal documentation distinguishes static and rendered measurements and defers some computed-style resolution. `[INFERENCE]` Do not treat a static heuristic as rendered ground truth or silently combine measurements from different rubric versions.

## Decision / recommendation

### A. Build a capability matrix, not a single fingerprint score

`[INFERENCE]` Each principal owns its stimuli, valid transformations, scoring functions, required capabilities, practical tolerances and held-out cases. The shared harness owns protocol identity, sampling, uncertainty estimation, comparison and decision records.

For each family include a minimum-functionality case, a meaning-preserving transformation and a change with a known expected direction wherever applicable.

| Il-Divino family | Matched probe design | Primary measurement |
|---|---|---|
| Spatial relations | Move one component across another, introduce overlap or alter containment while holding content fixed. | Relation accuracy; correct response to the controlled change; false alarms on unchanged relations. |
| Hierarchy | Exchange primary and secondary action emphasis; vary headings while preserving semantic roles. | Correct identification of the intended priority and directional change. |
| Typography | Change a known type-scale, spacing or wrapping constraint; include harmless font or copy variations. | Constraint accuracy and defect localisation against a frozen render or fixture. |
| Colour and contrast | Construct pairs on opposite sides of a specified contrast requirement; include colour changes preserving the requirement. | Correct pass/fail classification and direction, separately for boundary and clear cases. |
| Critique consistency | Re-present the same design under paraphrased instructions and balanced presentation order. | Agreement on adjudicated defect identifiers, precision and recall; not wording similarity alone. |
| Correction | Introduce one known defect, request repair and rerender under identical conditions. | Target fixed, unrelated constraints preserved, newly introduced defects recorded separately. |
| Stylistic exceptions | Pair an intentional unconventional treatment with an otherwise similar accidental defect; provide explicit design intent. | Correct exception recognition without losing defect sensitivity. |
| Confidence | Require a probability for a verifiable decision before feedback; include ambiguous cases and an abstention option. | Brier score on resolved cases, calibration by confidence range, coverage and selective error. |
| Irrelevant-context resistance | Add unrelated copy, metadata or distractors; separately change a relevant fact as a positive control. | Correctness retained under distractors and correct sensitivity to relevant changes. |

A model that consistently gives the same wrong answer must fail the correctness measure even if its invariance score is perfect. A model that ignores every perturbation must fail the directional control. For subjective exceptions and critique, use blinded, independently adjudicated references; measure evaluator disagreement separately.

Keep retained general capability and known failure cases as additional mandatory slices. A different principal can replace the entire visual matrix with execution tests, retrieval outcomes or other domain measurements without replacing the shared comparison machinery.

### B. Measure the noise floor before comparing candidates

`[INFERENCE]` **Experiment R06-A — not run.**

**Hypothesis:** Objective paired probes will show smaller within-deployment variation relative to meaningful controlled capability changes than unrestricted critique or stylistic evaluation.

**Platform:** Authorized ProxyCLIAPI routes for hosted observations; Colab T4/L4 for compatible, pinned open-weight references and runtime controls. No workstation model execution.

**Pilot design:**

1. Freeze eight independent fixture lineages per requested family, two semantically equivalent prompt formulations and a matched control/perturbation pair per lineage. Keep calibration and later confirmation lineages disjoint.
2. For one reference checkpoint, obtain two exact-request repetitions at each of two supported seeds, in two separated acquisition windows. Repeat under a second controlled runtime where technically feasible. The complete crossed pilot is $9\times8\times2\times2\times2\times2\times2\times2=4,608$ observations per reference, excluding retries, extra correction turns and judging. This is a proposed pilot budget, not a power calculation.
3. Where seeds or runtime controls are unavailable, record the missing factor and collect independent repeated draws. Do not claim controlled seed or runtime effects for opaque routes.
4. Estimate exact-repeat disagreement first, then incremental seed, wording, window and runtime differences, including their interactions with fixture difficulty. Preserve the pairing and report variation by family. Repeat scoring of identical stored responses to isolate evaluator variation.
5. Only after freezing those estimates, compare against documented alternate checkpoints and, when available, base-versus-adapted candidates under matched conditions. Include harmless wrapper changes as negative controls for capability regression and controlled fixture defects as positive controls for measurement sensitivity.

Report the within-reference and between-reference distributions, paired changes, uncertainty, missingness, invalid responses, calls and cost. Bootstrap independent fixture lineages rather than treating repetitions or paraphrases as independent fixtures. For conclusions about deployment-time stability, obtain independent acquisition blocks; two pilot windows cannot establish long-term reliability.

### C. Separate a drift alarm from a promotion decision

`[INFERENCE]` **Experiment R06-B — not run.**

**Hypothesis:** A calibrated distributional alarm can detect specified deployment changes while a separate paired capability gate rejects regressions without blocking practically equivalent candidates merely for changing their wording.

**Drift detection.** For structured outcomes, use prompt-conditional response frequencies or paired disagreement. For richer outputs, preregister a representation and distance. The [MMD paper](https://www.jmlr.org/papers/v13/gretton12a.html) supplies a general distribution-comparison method; [DistDNA](https://arxiv.org/abs/2611.27831) applies promptwise MMD to stochastic model outputs. Either this or the energy-distance approach in [Stability Monitor](https://arxiv.org/abs/2603.19022) is a defensible candidate for calibration.

Construct reference-versus-reference comparisons under the declared execution envelope. Calibrate the maximum family-level discrepancy across an entire monitoring window so the threshold accounts for simultaneous families. Preserve prompt and acquisition-block structure when resampling; use permutation only where exchangeability is justified. Freeze the statistic, threshold, baseline revision and monitoring schedule before evaluating independent windows. A changed execution envelope starts a separately labelled comparison.

**Proposed validation targets:** at most 5% false alarms per predefined monitoring window and at least 80% sensitivity to each preregistered practically important change class, supported by one-sided 95% confidence bounds on independent validation data. These are engineering proposals, not literature-derived constants. For perspective, zero false alarms require at least 59 independent windows for the exact one-sided 95% binomial upper bound to fall below 5%. The pilot cannot certify this. Repeated indefinite monitoring needs a separately calibrated sequential policy.

**Promotion.** Orient each mandatory metric so higher is better. For each capability $j$, define the paired change $\Delta_j$ and a maximum tolerated loss $\delta_j$ **before** inspecting candidate results. Require its simultaneous lower confidence bound $L_j$ to satisfy:

$$
L_j > -\delta_j \quad \text{for every mandatory capability }j.
$$

Specify absolute safety or quality floors separately. Set tolerances from the principal’s practical requirements, not from observed noise: insufficient precision means more evidence is needed, not that a larger loss becomes acceptable. Validate the complete procedure using held-out reference repeats, independently established harmful changes and practically equivalent controls. Measure false promotion, false blocking and inconclusive decisions.

A drift alarm triggers investigation and replay; it does not itself prove harm. A mandatory regression, missing mandatory measurement or inconclusive non-inferiority result blocks promotion regardless of aggregate gain. Preserve the previous approved artifact and execution manifest for rollback. Existing release conditions remain additional requirements.

## Plan changes

### H26 — Implement behavioural fingerprinting and promotion gates

`[INFERENCE]` Add the following requirements to its scope and acceptance evidence:

- **Identity contract:** “Record artifact, architecture, effective-model, execution and behaviour identities separately. Represent unavailable provenance explicitly; never infer checkpoint equality from behavioural similarity.”
- **Probe protocol:** “Version principal-owned capability, uncertainty, consistency, retained-general-capability and known-failure suites. Include paired invariance and directional controls, fixture lineage, scoring revision and mandatory status.”
- **Calibration prerequisite:** “Estimate within-reference repeat, seed, runtime, paraphrase, window and evaluator variation before between-candidate comparisons. Archive calibration and held-out discrimination evidence separately.”
- **Drift policy:** “Preregister the execution envelope, distribution statistic, monitoring horizon, simultaneous false-alarm policy, sensitivity targets and reference renewal procedure. Unvalidated detectors remain advisory.”
- **Promotion policy:** “Require every mandatory capability to pass its predeclared non-inferiority bound and absolute floor; missing or insufficient evidence blocks promotion. Record decision reasons and the rollback target.”
- **Verification evidence:** “Demonstrate unchanged-reference replay, a harmless execution or formatting change, a known capability regression hidden by aggregate improvement, and missing mandatory evidence. Archive protocol hashes, response references, uncertainty estimates, decision records and replay instructions.”

Retain H26’s declared dependencies on H24 and H25. This research does not unblock unavailable checkpoints or evaluation prerequisites.

## Cross-workstream

- **R03 / R04 / R05:** `[INFERENCE]` Preserve render conditions, generated-fixture lineage and duplicate-family boundaries. Near-identical transformations must not cross calibration and confirmation splits.
- **R07 / R08:** `[INFERENCE]` Budget repeated observations and archive runtime, adapter and quantization state. Distinguish controlled checkpoint comparisons from gateway observations.
- **R09:** `[INFERENCE]` Test retained capability and forgetting directly; behavioural or lineage similarity is not evidence of successful transfer.
- **R11:** `[INFERENCE]` Quantify judge repeatability on stored outputs and adjudicate subjective cases independently. Judge drift must not be attributed to the candidate.
- **R12:** `[INFERENCE]` Share measurement contracts and comparison code, not private stimuli, responses or principal-specific promotion tolerances. This is consistent with #109’s rejection of shared private data pools and per-principal forks.

## Limitations and replication status

The literature review retrieved primary abstracts and first-party documentation; detailed experimental methods and numerical claims beyond those abstracts were not independently verified. No directly applicable visual-design fingerprint validation was identified. The retrieved [MATH-Vision paper](https://arxiv.org/abs/2402.14804) concerns multimodal mathematics, not fingerprinting, and was excluded from the decision.

The repository evidence comes from pinned Git objects, not the concurrent working tree. No training, inference, benchmark, quantization or model download was performed. Neither R06-A nor R06-B has run.

**Named follow-ups:** R06-A establishes family-specific variance and feasible sampling budgets; R06-B validates held-out drift detection and mandatory-capability decision errors. H26’s promotion replay must then use an actual candidate and eligible reference. Until those measurements exist, numerical thresholds remain proposals and the current no-release decision stands.

## Acceptance criteria

- [x] **Probe design and drift-threshold method with evidence of discrimination, or the measurements still required.** All nine requested families have proposed matched probes and metrics. External discrimination evidence and counterevidence are distinguished from Il-Divino validation. R06-A and R06-B specify the remaining measurements, platforms, controls, metrics and pass/fail criteria.
- [x] **Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts.** The statistical-characterisation hypothesis is supported. The ranking of Il-Divino probe stability and numerical promotion thresholds remains empirically inconclusive. No replication is claimed.

These close the research deliverable for #149, not the implementation or verification requirements of H26.

## Sources

All entries below were fetched in this research run. ArXiv entries support abstract-level author reports unless otherwise indicated.

| Source | Supports |
|---|---|
| #149, #133, #109 | Research question, H26 contract and shared-harness scope |
| [CheckList — ACL](https://aclanthology.org/2020.acl-main.442/), [arXiv](https://arxiv.org/abs/2005.04118) | Capability-based behavioural test design |
| [LLMmap](https://arxiv.org/abs/2407.15847), [Behavioural Fingerprinting](https://arxiv.org/abs/2509.04504), [One Token Is Enough](https://arxiv.org/abs/2607.10252) | Discriminative output signals and reported error rates |
| [DistDNA](https://arxiv.org/abs/2611.27831), [Stability Monitor](https://arxiv.org/abs/2603.19022), [Gretton et al.](https://www.jmlr.org/papers/v13/gretton12a.html) | Stochastic sampling, distributional comparison and monitoring |
| [Inference systems](https://arxiv.org/abs/2605.29979), [IRIS](https://arxiv.org/abs/2607.20860), [LIDAR](https://arxiv.org/abs/2609.28559) | Execution, routing and harness confounders |
| [API substitution audit](https://arxiv.org/abs/2504.04715), [rank-based audit](https://arxiv.org/abs/2506.06975), [adversarial robustness](https://arxiv.org/abs/2509.26598) | Counterevidence and threat-model boundaries |
| [OpenAI archived seed recipe](https://cookbook.openai.com/examples/reproducible_outputs_with_the_seed_parameter) | Historical limits of deterministic replay and backend metadata |
| [MATH-Vision](https://arxiv.org/abs/2402.14804) | Bibliographic mismatch; excluded |
| `dfd4595:src/ildivino/hashing.py:1–48`, `docs/CONVENTIONS.md` § Reproducibility, `docs/benchmark.md`, `docs/rubrics/aesthetic_v1.md`, `docs/signals_accessibility_typography.md` | Existing hashing, suite, rubric and measurement conventions; fetched as pinned Git objects |
| `dfd4595:docs/audits/independent_evaluation.md`, `docs/audits/quantization_and_scaling.md`, `docs/experiments/training_experiment_status.json`, `bench/preregistration/independent_evaluation_v1.json`, `docs/release_recommendation.md` | Baseline limitations, absent candidate, preregistration and release status; fetched as pinned Git objects |

## Implications for Il-Divino

| Finding | Consuming work package | Status at `dfd4595` |
|---|---|---|
| Full artifact and suite hashing can support protocol provenance. | H26 | **Implemented** as reusable primitives; no behavioural protocol yet. |
| Static and rendered design signals can seed controlled fixtures. | H26 | **Implemented** in part; applicability to individual behavioural probes is **not statically checkable**. |
| Repeatability must precede between-model discrimination. | H26 | **Deferred** — R06-A requires acquisition and measurement. |
| Distribution drift and mandatory capability regression require separate decisions. | H26 | **Deferred** — R06-B and the promotion policy are not implemented. |
| Existing release conditions cannot be replaced by a fingerprint score. | H26 | **Implemented** as a pre-existing no-release rule; candidate compliance is **not statically checkable**. |

## Deliberate non-claims

- No behavioural fingerprint proves checkpoint identity, architecture, ownership, provider honesty or cryptographic authenticity.
- No published identification accuracy establishes Il-Divino’s regression-detection sensitivity.
- No particular probe family, repeat count, numerical tolerance or runtime equivalence has been validated for Il-Divino.
- No absence of detected drift establishes capability equivalence.
- No candidate, model release, calibrated fingerprint suite or successful replication is claimed.
