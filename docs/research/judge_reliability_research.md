# R11 — Decision authority and calibration for model-assisted judges

Issue: #153 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** R11 informs H41 of the shared harness plan. Evidence comprises committed code, protocols, preregistrations, historical audits and nine retrieved primary-paper abstracts. No new model or human evaluation was performed. Independent human calibration remains blocked by #99.

## Verdict

**A model judge is a measurement instrument, not ground truth. Grant no current judge independent decision authority in Il-Divino.** Confidence is high in this operational decision: the existing model–model audit failed its exact-agreement requirement, historical supervision shows substantial evidence and score-distribution defects, and no independent human calibration exists. Confidence is **undetermined** in any particular judge's ability to reproduce designer preferences: the necessary measurements have not been collected.

**[INFERENCE]** The shared harness should permit diagnostic observations without successful calibration, provided their status is explicit. Automated screening, annotation or comparative evaluation requires qualification for the particular instrument, population, representation, rubric and intended decision. A successful qualification is not transferable by default. For Il-Divino, even a qualified judge remains secondary to blinded human preference for release, as already required by `docs/independent_evaluation_protocol.md` §8 and `bench/preregistration/independent_evaluation_v1.json:326-338`.

The evidence cannot establish which judge is best, whether any of the ten aesthetic axes is reliably machine-assessable, whether judge errors are stable over time, or whether automated screening would save enough human effort to justify its error rate.

## Findings

### Published evidence supports conditional use, not general authority

| Primary evidence | Result and relevance |
|---|---|
| [Zheng et al., MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685) | Strong judges achieved over 80% human agreement in the studied conversational evaluations. The authors also identify position, verbosity, self-enhancement and reasoning limitations. This is positive evidence for the possibility of useful judging, not validation of UI scoring. |
| [Liu et al., G-Eval](https://arxiv.org/abs/2303.16634) | Reported Spearman correlation of 0.514 with human summarization judgments and potential preference for model-generated text. Rank correlation is not equivalent to exact agreement or reliable threshold decisions. |
| [Luera et al., MLLM as a UI Judge](https://arxiv.org/abs/2510.08783) | Directly relevant evidence: three model families evaluated across 30 interfaces approximate human preferences on some dimensions but diverge on others. The retrieved abstract does not establish validity for `rubric_v1`. |
| [Wang et al., Large Language Models are not Fair Evaluators](https://arxiv.org/abs/2305.17926); [Shi et al., Judging the Judges](https://arxiv.org/abs/2406.07791) | Candidate ordering can change rankings. Shi et al. distinguish repetition stability, position consistency and preference fairness; position effects vary across judges, tasks and candidate quality gaps. |
| [Panickssery et al., LLM Evaluators Recognize and Favor Their Own Generations](https://arxiv.org/abs/2404.13076); [Ye et al., Justice or Prejudice?](https://arxiv.org/abs/2410.02736) | Self-preference can persist when humans consider outputs equally good; a broader bias study reports task-specific failures despite strong aggregate performance. |
| [Tian et al., Overconfidence in LLM-as-a-Judge](https://arxiv.org/abs/2508.06225); [Lee et al., How to Correctly Report LLM-as-a-Judge Evaluations](https://arxiv.org/abs/2511.21140) | Reported confidence can overstate accuracy. Imperfect sensitivity and specificity can bias aggregate evaluation; uncertainty from human calibration as well as the evaluation sample matters. |

**[INFERENCE]** These results disconfirm both extremes: judges are not necessarily useless, and high agreement on one benchmark does not justify unqualified use elsewhere. A second model is a useful sensitivity check, not an independent human reference. Fluency, confidence and agreement between models are insufficient evidence of validity.

### Existing implementation is a substantial starting point

`docs/rubrics/aesthetic_v1.md:6-17,129-165` specifies ten anchored ordinal axes, observable evidence, accessibility capping, pairwise reasoning and tie rules. It requires two independent judges plus adjudication for benchmark references and a 5% double-score audit for bulk annotation.

`src/ildivino/annotate.py:48-63,210-240` defines the current default judge, temperature zero, seed seven, prompt construction and hashing. The prompt includes a screenshot and signals. `docs/schemas/annotation_record.json` defines fingerprint fields including the rubric, signals, model, prompt and decoding configuration. `src/ildivino/annotation_quality.py:20-88,327,420` implements stratified audit selection, unknown-score handling and exact/within-one/inflation reporting. These are useful provenance and agreement primitives; they do not establish human validity.

`src/ildivino/pilot.py:130-152,2571,3755-3831,4020` already contains a preregistered designer-calibration workflow, quadratic weighted kappa (QWK), bootstrap intervals and explicit failure conditions. Missing judge responses produce a pending assessment, not a validity claim. `scripts/independent_evaluation.py:166,371,563` provides protocol/status/release inspection rather than executing an evaluation.

**[INFERENCE]** Extract and generalize those responsibilities rather than introducing a parallel judge framework. Keep the ten aesthetic axes, evidence semantics, accessibility cap, designer eligibility and release policy in the principal.

### Historical evidence is negative or incomplete

The retrospective model–model pilot selected 41 of 803 paired candidates across 17 strata. DeepSeek-V4.1-Flash and Qwen4-35B-A3B agreed exactly on **316/410 (77.1%)** axis comparisons and within one anchor on **410/410 (100%)**. Only spacing rhythm, visual hierarchy and originality passed the 80% exact bar. The recorded overall decision was failure. Score buckets four and five contained no candidate records. The report declares inflation unmeasured, although its narrative also mentions one matching high axis score; reconcile the denominator against the underlying artifact before reusing that statistic. See `bench/artifacts/annotation_audit/20261228/RESULTS.md` and `docs/annotation_quality.md`.

The separate W04 audit found all 802 annotated records in historical dataset `ds_webui_20261228_10` stale and untrusted, zero scores of four or five among 8,020 axis ratings, no confidence observations, and 502 accessibility rationales citing obsolete evidence. Production-versus-token-lab exact agreement ranged from 52.9% to 63.4% for the three substantial comparisons, despite within-one agreement of 98.6–99.4%. The required production audit slice was absent. These are historical findings, not measurements of the current dataset. See `docs/audits/annotation_reliability.md`.

**[INFERENCE]** Within-one agreement can conceal a collapsed scale and consequential disagreements. An accessibility score of two versus three can change the design-score cap even while satisfying within-one agreement. Report downstream decision errors, not agreement alone.

Two further discrepancies require resolution before qualification:

- The W19 prose identifies `deepseek-v4.1-flash-1214` as ds14 supervision; the machine-readable preregistration names AtomicChat/Qwen4. Both name DeepSeek-V4.1-Flash for baseline evaluation. Independence cannot be established by choosing whichever declaration is convenient. Reconcile against immutable training provenance and record family/version separation. See `docs/independent_evaluation_protocol.md` §8 and `bench/preregistration/independent_evaluation_v1.json:351-367`.
- The annotation audit defines inflation as a secondary low score conditional on a primary high score; W10 evaluates a focal low score against a high reference and separately records the converse. Preserve score direction, reference identity and conditional denominator explicitly. See `src/ildivino/annotation_quality.py:420` and `docs/aesthetic_calibration_protocol.md` §6.

## Decision / recommendation

### Qualification and authority

**[INFERENCE]** Use an explicit, versioned authorization record rather than an evaluator-wide `trusted` flag.

| Authority | Required evidence | Permitted action |
|---|---|---|
| Unqualified or expired | Identity, input provenance and declared absence of calibration | Diagnostics and hypothesis generation only; no automatic exclusion, ranking decision, reference label or release claim. |
| Qualified screening | Independent references, acceptable decision errors and coverage, passed robustness probes within scope | Route cases to review or perform the specifically approved screening action; retain an audit sample and appeal path. |
| Qualified annotation/comparison | Prospective human calibration, applicable agreement gates, independence and ongoing audits | Produce explicitly model-derived annotations or secondary comparative evidence in the qualified population. Not human ground truth. |
| Release evidence | Principal-specific release protocol | In Il-Divino, blinded human preference remains the sole RC2/RC3 gate. Judge-only improvements cannot authorize release. |

Record evaluator revision, model/provider identity, prompt and rubric hashes, decoding, representation and renderer revisions, parser, input eligibility, reference population, calibration artifact, decision policy, thresholds, validity period, excluded strata and status. A changed dependency, failed sentinel or undisclosed model revision suspends the affected authority pending equivalence evidence or requalification.

### Human reference and calibration

Reuse W10/#99, `docs/aesthetic_calibration_protocol.md` §§1–10 and `bench/preregistration/designer_calibration_v1.json`:

1. Obtain written authorization, approved budget, recruitment, consent, confidentiality/conflict declarations and privacy review. Planning estimate only: **USD 4,500–11,000**, two designers at 10–16 hours each, adjudication 4–8 hours, three to four weeks from authorization.
2. Freeze and verify the stratified sample, reserve and exclusion registry. The prepared study uses 120 items and 24 actual reserve items; the configurable default reserve is 48. The historical frame contains only 19 high-band candidates against the target of 20, three dark-style examples and no interactive components. Supplement or narrow the population transparently before locking; do not infer reliability for absent strata. See `docs/audits/aesthetic_calibration.md` and `src/ildivino/pilot.py:130-152`.
3. Collect independently shuffled, blinded assessments from two eligible designers. Lock both responses before third-designer adjudication of every disagreement. Preserve individual scores, confidence, rationales and adjudication separately. No averaging or imputation. A disagreement can represent defensible alternative preferences; adjudication supplies an operational reference, not proof the minority judgment was wrong.
4. Run a fresh, frozen judge on the same material without access to human ratings. Exclude calibration and reserve items from training and final evaluation. **[INFERENCE]** If fitting a probability mapping, changing prompts or selecting judges, use separate development data and a locked qualification partition; do not tune against the W10 assessment itself.
5. Retain W10's preregistered decision rules. Require complete coverage, at least 100 paired observations per axis, 95% lower bounds of exact agreement ≥0.80, within-one ≥0.95 and QWK ≥0.60; measured inflation strictly below 0.10; and at least 20 high-reference pairs overall. Undefined kappa or unmeasured inflation cannot pass. Require every axis and overall to pass for the existing full-rubric claim. See `docs/aesthetic_calibration_protocol.md` §6 and `src/ildivino/pilot.py:2571,3755-3831`.

For W19 additionally retain pairwise agreement ≥0.70 with CI lower **>0.50**, per-axis Spearman ≥0.70, exact ≥0.80, within-one ≥0.95 and ordinal Krippendorff's α ≥0.667. These are project decision rules, not universal validity standards. See `bench/preregistration/independent_evaluation_v1.json:326-338`.

### Required report and uncertainty

**[INFERENCE]** Emit the following by comparison, axis and relevant subgroup. Human–human comparisons use independent pre-adjudication ratings; judge–human comparisons use the frozen operational consensus and separately show sensitivity to each original designer.

| Measure | Estimand | Current independent-human result |
|---|---|---|
| QWK; ordinal Krippendorff's α | Chance-adjusted ordinal agreement; report marginal degeneracy and missingness | Not estimable |
| Spearman rank correlation | Agreement in ordering over common items, with ties retained | Not estimable |
| Exact, within-one and preference agreement | Matching scores or mapped win/loss/tie outcomes; report decisive-only agreement and coverage separately | Not estimable |
| False acceptance | Judge accepts among human-rejected cases | Not estimable |
| False rejection | Judge rejects among human-accepted cases | Not estimable |
| Calibration error | For a declared probability of acceptance, fixed-bin expected calibration error, bin counts, reliability curve and Brier score | Not estimable; historical annotations lack probabilities |
| Grounding, repeatability and drift | Unsupported evidence, repeated-decision reversals and temporal changes | No prospective qualification measurements |

Predeclare the binary acceptance policy, including cap behavior, ties, abstentions and invalid outputs. Show confusion counts and denominators. Never convert absent classes to zero error. Report probability calibration only for a defined probabilistic forecast; an ordinal score divided by five is not such a forecast.

Use paired 95% intervals, preserving all axes, raters, repeats and presentation variants of a sampled item together. W10 specifies 2,000 bootstrap resamples; W19 separately specifies 10,000 stratified item resamples for preference (`docs/independent_evaluation_protocol.md` §7). Reconcile W10's pooled-pair prose with the item-cluster plan in `src/ildivino/pilot.py:2571` before execution. **[INFERENCE]** For rare decision errors, add a justified finite-sample bound where independent binary units permit it; a zero-event bootstrap alone cannot establish negligible risk. If a fitted calibration mapping is used, propagate its uncertainty rather than treating the fitted map as known.

### Prospective challenge battery

**[INFERENCE]** Run the following paired experiments through ProxyCLIAPI after authorization; use Colab T4/L4 only if an approved local judge requires it. **None has been run.** Freeze the candidate suite, comparison strata, practical tolerances, minimum coverage and controls before looking at outcomes.

| Probe | Hypothesis and design | Measurement and decision |
|---|---|---|
| Position | A/B and B/A should agree after mapping to candidate identity; include near-ties and large gaps. | Reversal and directional side-preference intervals; require both within registered tolerances. |
| Verbosity | Semantically equivalent, evidence-preserving short/long presentations should not change quality judgments. | Paired score differences and decision flips; reject material length preference. |
| Self-preference | Matched human-rated outputs from related and unrelated generators should receive comparable residual scores. Blind generator identity. | Family-conditioned residual and preference differences; reject material unexplained advantage. |
| Style | Human-conditioned residuals should not systematically favor a style or domain. Include actual style strata, not assumed equivalent redesigns. | Apply W10 §7: signed bias, exact agreement, intervals, minimum group size ten, FDR adjustment and 0.10-anchor effect flag; unsupported strata remain unqualified. |
| Repeatability | Identical frozen requests should reproduce judgments; vary prompt wording and decoding separately as sensitivity checks. | Within-request variation and reversal intervals; fail unstable decisions, do not count repeats as independent items. |
| Grounding | Evidence should correspond to the supplied render, DOM or signals. Include withheld, stale and contradictory cues plus verified true controls. | Unsupported-citation and consequential-error rates; fail material reliance on false evidence or inability to recognize true controls. |
| Drift | A locked sentinel panel should preserve decisions across scheduled reruns and revision changes. | Paired changes, subgroup errors and calibration degradation; suspend on failed equivalence or provenance change. |

For each new risk gate, require the upper uncertainty bound on harmful error below the approved maximum and lower coverage bound above the approved minimum; for signed effects require the interval inside the equivalence margin. Missing tolerances, inadequate support or inconclusive intervals mean **not qualified**, not a pass. Numerical risk budgets for the new probes require a principal decision; they are not established by the retrieved literature.

## Plan changes

### H41 — Calibrate evaluators and judges (#143)

**[INFERENCE]** Add the following to scope and acceptance:

- “Register immutable evaluator revisions and qualification records keyed by principal, population, input representation, rubric, decision and calibration evidence. Every result references its qualification status and permitted use, including explicit unqualified diagnostics.”
- “Preserve independent human judgments, disagreement and adjudication provenance; exclude calibration and reserve groups from training and final evaluation. Report agreement, decision errors, probability calibration where applicable, coverage and uncertainty.”
- “Require prospective position, verbosity, self-preference, style, repeatability, grounding and drift probes. Fail closed for missing evidence, unresolved evaluator identity, insufficient strata and expired qualification.”
- “Distinguish reference construction, ongoing audit and release authority. Requalify on material changes. Record verification evidence and update affected protocols; do not generalize Il-Divino's numeric gates to other principals.”

Retain H41's dependencies on H24/#131 and H25/#132, identified by #143; their individual issue bodies were not independently retrieved.

## Cross-workstream

**[INFERENCE]** R03 must identify the exact presentation being calibrated; R04 must distinguish synthetic supervision from independent evaluation; R05 must keep related artifacts together across qualification boundaries; R06 must fingerprint evaluator dependencies and adjudication provenance; R07 must budget repeats, counterbalancing and human review; R09 must require evidence before transferring qualification; R12 must isolate untrusted evaluated content from evaluator instructions and capabilities.

Resolve the W19 supervision-identity conflict before choosing the independence control. Preserve the existing judge-imitation rule: if judge gains are unsupported by blinded human preference or materially exceed human gains, investigate evaluative overfitting and do not release (`docs/independent_evaluation_protocol.md` §8).

## Limitations and replication status

- **Human qualification — blocked by #99.** No authorized responses, human agreement intervals, preference comparison or valid calibration-error estimate exist. The historical pilot is not a substitute.
- **Protocol reconciliation — H41 follow-up.** Resolve judge identity, inflation denominator and pooled uncertainty semantics. Verify exclusion enforcement and freeze the study before authorization-dependent execution.
- **Metric implementation — H41 follow-up.** Verify the ordinal α implementation and distance convention against a primary specification before use. No external primary definition was retrieved; the α threshold here is solely the project's preregistration.
- **Prospective validation — H41 follow-up.** Run the challenge battery and a frozen qualification assessment. Published findings were inspected at abstract level, not independently reproduced. No full-text effect-size or protocol replication claims are made.
- **Verification status.** Repository evidence was inspected at the specified commit. No tests, model requests, training, benchmarks or human studies were executed in this research run. The existing calibration CLI workflow is documented in `docs/aesthetic_calibration_protocol.md` §10.

## Acceptance criteria

- [x] **Calibration protocol and permitted-use limits, with agreement against independent human judgement or a named blocker (#99).** Existing W10/W19 gates, proposed qualification record, prohibited uses, challenge designs and required metrics are specified. #99 is the named blocker explicitly allowed by R11; actual human agreement remains unmeasured.
- [x] **Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts.** Current authority is diagnostic only. Empirical human validity is inconclusive. This resolves the research-policy question, not H41 implementation or W10 execution.

## Sources

All sources below were fetched on 2026-12-30 through the coordinated evidence retrieval unless otherwise marked.

- #153, #109, #143, #99 — research scope, parent plan, H41 and human-study blocker; fetched.
- Repository at `dfd4595`, via `git show`: `src/ildivino/{annotate,annotation_quality,pilot}.py`, `scripts/independent_evaluation.py`, `docs/schemas/annotation_record.json` — implementation and metric contracts; fetched.
- Same commit: `docs/rubrics/aesthetic_v1.md`, `docs/annotation_quality.md`, `docs/aesthetic_calibration_protocol.md`, `docs/independent_evaluation_protocol.md`, `bench/preregistration/{designer_calibration_v1,independent_evaluation_v1}.json` — rubric, study design, authority and thresholds; fetched.
- Same commit: `docs/audits/{annotation_reliability,aesthetic_calibration,independent_evaluation}.md`, `bench/artifacts/annotation_audit/20261228/RESULTS.md` — historical measurements and blockers; fetched.
- [2306.05685](https://arxiv.org/abs/2306.05685), [2303.16634](https://arxiv.org/abs/2303.16634), [2510.08783](https://arxiv.org/abs/2510.08783) — human alignment and UI-specific evidence; abstracts fetched.
- [2305.17926](https://arxiv.org/abs/2305.17926), [2406.07791](https://arxiv.org/abs/2406.07791), [2404.13076](https://arxiv.org/abs/2404.13076), [2410.02736](https://arxiv.org/abs/2410.02736) — order, self-preference and task-dependent bias; abstracts fetched.
- [2508.06225](https://arxiv.org/abs/2508.06225), [2511.21140](https://arxiv.org/abs/2511.21140) — overconfidence and uncertainty in judge-assisted estimates; abstracts fetched.

## Implications for Il-Divino

| Finding | Consuming work | Status |
|---|---|---|
| Existing rubric, audit selection, agreement and designer-study primitives are reusable | H41 | Implemented in the principal; shared extraction deferred |
| Independent human evidence is indispensable for the intended qualification | H41 / W10 | Deferred, blocked by #99 |
| Historical model agreement fails the exact bar and inadequately covers high scores | H41 | Historical evidence implemented and recorded; current validity not statically checkable |
| Judge identity conflicts undermine independence claims | H41 / W19 | Reconciliation deferred |
| Qualification must be decision-specific, monitored and revocable | H41 | Deferred |
| Blinded human preference remains the release gate | H41 / W19 | Policy preregistered; execution and actual agreement not statically checkable |

## Deliberate non-claims

No claim that model judges are universally unreliable, that a particular vendor or family is preferable, that the historical ds10 defects necessarily persist in ds14, that two agreeing judges establish truth, or that human disagreement is annotation error. No claim of measured human calibration, verified style neutrality, successful drift monitoring, safe automated acceptance, or release readiness.
