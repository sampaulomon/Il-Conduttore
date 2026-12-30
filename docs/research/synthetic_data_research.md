# R04 — Synthetic training data generation, validation and contamination policy

Issue: #147 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** Research question #147 of #109, informing H35 #160. Primary literature, provider terms, dataset documentation and pinned repository evidence reviewed. No new training or generation experiment performed. Downstream comparisons await H23.

## Verdict

**[INFERENCE] Adopt synthetic data as a governed derivative, never as independent evidence.** Permit it for controlled training experiments when its ancestry, permissions, generation process, validation and separation from protected populations are established. Preserve independently collected human evidence as the reference population.

Confidence is **high** that provenance, permission inheritance, independent evaluation and contamination controls are necessary; **moderate** that selective synthetic augmentation is worth investigating; **low** that any particular mixture, generation depth or validation procedure improves Il-Divino's aesthetic performance.

The evidence establishes that synthetic supervision can improve particular learning tasks and that recursive generation can destroy distributional coverage. It does **not** establish that synthetic training improves human judgments of web design, that expert review always pays for itself, that any universal synthetic fraction is safe, or that all existing Il-Divino training artifacts are cleared for redistribution.

The immediate concern is not hypothetical: 5,764 of the repository's 6,035 retained samples are WebSight, a synthetic dataset, and the rubric annotations are model-generated (`docs/MODEL_CARD.md:108-115,132-134`; [WebSight dataset card](https://huggingface.co/datasets/HuggingFaceM4/WebSight)). **[INFERENCE] The current corpus cannot serve as the human-only control.**

## Findings

### 1. Synthetic data can work, but the evidence is conditional

| Primary evidence | What was established | What remains unresolved here |
|---|---|---|
| [Self-Instruct](https://arxiv.org/abs/2212.10560) | Generated instructions, inputs and outputs were filtered for invalidity and similarity before fine-tuning. The authors report a 33% absolute improvement over vanilla GPT-3 on Super-NaturalInstructions. | Neither an aesthetic task nor an isolated estimate of filtering's contribution. |
| [Textbooks Are All You Need](https://arxiv.org/abs/2306.11644) | A code model trained with 6B selected web tokens and 1B synthetic tokens achieved 50.6% HumanEval and 55.5% MBPP pass@1. | The mixed recipe's performance does not establish a universally optimal ratio or the marginal benefit of synthetic tokens. |
| [Magpie](https://arxiv.org/abs/2406.08464) | Four million generated instruction-response instances were reduced to 300,000 selected examples; the authors report competitive instruction-following results. | Selection and teacher capabilities are material parts of the intervention. |
| [Chan et al.](https://arxiv.org/abs/2409.19759) | The best generation strategy depended on teacher-query budget relative to seed-set size: answering existing questions at lower ratios, generating questions at higher ratios. | No single generation strategy can be selected independently of resource constraints. |
| [Iskander et al.](https://arxiv.org/abs/2409.16341) | For tool-using models, smaller validated datasets outperformed larger unvalidated datasets. | Verification of tool use does not establish the value of expert review for subjective aesthetics. |
| [Schaffelder and Gatt](https://arxiv.org/abs/2511.01490) | Diverse synthetic sources mitigated distribution collapse in their fine-tuning study; human data was most effective at reducing self-preference bias, followed by multi-source synthetic data. | Diversity of model names alone is not evidence of genuinely independent sources or preserved UI diversity. |

The counterevidence matters. [Shumailov et al.](https://arxiv.org/abs/2305.17493) report disappearance of distribution tails under generated-data training. Their [Nature paper](https://www.nature.com/articles/s41586-024-07566-y) identifies finite-sample approximation error as a mechanism through which information can be lost at successive resampling steps. [Qiao et al.](https://arxiv.org/abs/2606.13732) further report that selection by verifiers with fragmented, biased reference populations can accelerate collapse rather than prevent it.

**[INFERENCE]** These findings argue against both extremes: banning all synthetic examples and assuming that sufficiently aggressive filtering makes recursion safe. Preserve observed populations, bound generation depth, evaluate distribution tails, and measure the effects of selection itself.

### 2. The current principal already depends heavily on synthetic material

At `dfd4595`:

- WebSight accounts for **95.51%** of retained samples, calculated from `data/manifests/ds_webui_20261229_14.json:19-30` and `docs/MODEL_CARD.md:108-115`. The remaining 271 samples are from MDN and Chota; their presence does not establish independently collected human aesthetic labels.
- The [WebSight card](https://huggingface.co/datasets/HuggingFaceM4/WebSight) explicitly describes synthetic English websites and corresponding screenshots. Its v0.1 generation description uses Mistral-7B-v0.1 for ideas and DeepSeek-Coder-33b-Instruct for implementations. The repository selects **v0.2**, whose creation details are deferred by the card to the technical report (`data/sources.yaml:216-236`). The [report abstract](https://arxiv.org/abs/2403.09029) describes two million synthetic pairs. **[INFERENCE]** Do not silently assign the documented v0.1 lineage to every v0.2 example.
- The dataset records 6,421 valid annotations covering 6,035 samples. Its manifest specifies `deepseek-v4.1-flash-1214`, rubric v1 and temperature zero (`docs/MODEL_CARD.md:132-148`; `data/manifests/ds_webui_20261229_14.json:32476-32480`).
- Certification reports zero cross-split duplicate families and 175 quarantined holdout records (`docs/audits/dataset_certification.md:11-30`). These are useful measured controls, not proof that upstream generators never encountered evaluation materials.

Existing deterministic projections provide a foundation: evidenced context, source identifiers, objective versions, placeholder rejection and screenshot correspondence checks (`src/ildivino/generation_supervision.py:1-8,29-34`; `docs/audits/generation_supervision.md:5-10,54-57,190-214`). Preference supervision already rejects unsupported comparisons and does not treat aggregate-score differences as sufficient (`src/ildivino/preference_supervision.py:1-17`).

The missing distinction is between **record production** and **independent evidence production**. A deterministic prompt projection, model annotation, rendered screenshot and synthetic HTML document can be different artifacts derived from the same underlying evidence.

The older ds10 audit illustrates why provenance must be observed rather than inferred from configuration: the manifest named Gemma while canonical annotations came from AtomicChat Qwen4; all 802 annotated records were subsequently judged stale. AtomicChat and DeepSeek agreed exactly on 59.3% of 8,020 axis comparisons, despite 98.6% being within one point (`docs/audits/annotation_reliability.md:12,45-48,78-89`). This is historical evidence, not a measurement of ds14 quality.

### 3. Output-training rights are route- and revision-specific

The repository requires permission for **both model training and redistribution of derived data**, preserving applicable attribution (`data/sources.yaml:4-15`; `docs/CONVENTIONS.md:31-47`). Its Apache-2.0 licence does not automatically cover datasets or generated outputs (`docs/decisions/dataset_redistribution.md:11,96,100`).

| Route or material | Verified provision | [INFERENCE] Admission consequence |
|---|---|---|
| DeepSeek direct service | [Open Platform Terms §4.2](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html), effective 2026-04-29, expressly permit training other models, including distillation, subject to law and the terms. [Terms of Use §4.2](https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html) additionally caution that outputs may not be unique. | Strong affirmative evidence for training through the applicable direct service, not blanket clearance of every proxy route, input or redistributed artifact. |
| OpenRouter | [Terms §§5.1, 6.1](https://openrouter.ai/terms) require compliance with underlying model terms and defer output ownership to them. | Resolve the actual model and applicable provider terms for each historical artifact. |
| Fireworks | [Terms §§3.2–3.7, 7, 11.2](https://fireworks.ai/terms-of-service) recognise customer content ownership between the parties, preserve additional model EULAs and exclude training/fine-tuning features from the inference zero-retention commitment. | Do not infer unrestricted training rights or inference-equivalent retention from content ownership. |
| Qwen | The [2023 Tongyi Qianwen agreement §5.b](https://raw.githubusercontent.com/QwenLM/Qwen/main/Tongyi%20Qianwen%20LICENSE%20AGREEMENT) prohibits using covered materials or outputs to improve other LLMs, except Tongyi Qianwen or its derivatives. The fetched [Qwen4](https://huggingface.co/Qwen/Qwen4-35B-A3B) and [AtomicChat](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF) cards instead declare Apache-2.0. | Do not transfer the older restriction indiscriminately to newer checkpoints, or treat card metadata as complete service clearance. |
| Gemma | [Gemma Terms §§1.1(e), 3.3](https://gemma.ai/resources/terms/) distinguish outputs from model derivatives but include certain synthetic-output distillation in the derivative definition. The terms explicitly refer Gemma 4 to its [Apache-2.0 licence](https://gemma.ai/resources/apache-2/). | Resolve the exact generation and applicable hosting terms; do not apply older Gemma derivative clauses automatically to Gemma 4. |
| WebSight | [Dataset terms](https://huggingface.co/datasets/HuggingFaceM4/WebSight) require compliance with original source licences and CC-BY-4.0, plus disclosure of dataset use when releasing a trained model or application. | Preserve attribution and release disclosure; verify upstream source permissions rather than assuming synthetic origin eliminates third-party obligations. |

The registry marks WebSight `trainable: true` with `evidence_strength: card-only` (`data/sources.yaml:216-236`). The card's upstream-licence condition contradicts the assumption that synthetic examples necessarily have no third-party rights-holder (`research/scraping_compliance_research.md:153`). The [DeepSeek-Coder metadata](https://huggingface.co/api/models/deepseek-ai/deepseek-coder-33b-instruct) specifies a custom licence; the [Mistral metadata](https://huggingface.co/api/models/mistralai/Mistral-7B-v0.1) specifies Apache-2.0. The former's complete licence and v0.2 generation chain remain unresolved.

The fetched [TokenLab terms](https://tokenlab.sh/tos) defer to underlying providers and describe forwarding requests. Their applicability to the repository's `api.tokenlab.amd.com` route (`THIRD_PARTY_NOTICES.md:210-231`) is **[UNVERIFIED]**. Likewise, a ProxyCLIAPI endpoint name is not evidence of the upstream contractual entitlement.

## Decision / recommendation

### Generation and lineage policy

**[INFERENCE]** Implement a principal-independent derivation graph, with principal-supplied generators, validators, similarity methods and evaluation metrics. Classify input origin and label origin separately.

| Required record group | Minimum information |
|---|---|
| Identity | Stable record and artifact identifiers, content digests, schema and objective versions, modality, principal and release. |
| Origin and ancestry | Observed, deterministic projection, transformed, model-generated or imported synthetic; typed parent IDs including exemplars, retrieval evidence and labels; root families, generation depth and uncertainty. |
| Generator | Actual model/provider/route, immutable revision where available, instruction and prompt-template digests, decoding configuration, seed when supported, invocation and output evidence, recipe version. |
| Permissions | Source and output terms references, effective versions, review evidence, permitted purposes, attribution, redistribution and retention obligations, approval state. |
| Protection | Inherited partition, protected-family references, duplicate-cluster ID, screening manifest and collision disposition. |
| Supervision and validation | Label origin, evaluator and revision, uncertainty, independent review/adjudication, validator versions, results, rejection reasons and eligibility. |
| Contribution | Sampling weight, token/example contribution, generator and family strata, generation cost and review cost. |

Define model-generation depth as one plus the maximum known parent generation depth for a new model-created artifact. Deterministic conversions preserve depth and add a derivation edge. Track generated labels separately from generated inputs. Imported synthetic data with unknown upstream depth remains **unknown**, never zero. Reject cycles and missing required ancestry; preserve unknown-depth imported material only in an explicitly governed, separately reported population, not a controlled-depth arm.

Default to one known generation step from authorised observed roots. Permit deeper recursion only in a preregistered experiment. Preserve the observed anchor and report unique roots, effective contribution and concentration by family, source, generator and depth; repeated projections do not increase the independent sample count.

### Permission and contamination policy

**[INFERENCE]** Before any generation, construct and freeze protected populations at source-family level. Include evaluation, holdout, calibration exclusions and declared external benchmark material. For UI data, group equivalent templates, sites, responsive variants and near-duplicate layouts where supported by evidence.

1. Exclude protected material from generation prompts, retrieval, exemplars, training annotations, filtering and generation caches.
2. Inherit the intersection of allowed purposes and the union of applicable obligations across all contributing parents. Unknown, prohibited or incompatible permissions block admission; rejection must respect deletion requirements.
3. Reject cross-partition ancestry and prohibited ancestors. Perform exact, normalised and principal-specific near-duplicate checks before admission and again against the final training export.
4. Quarantine unresolved matches. Preserve reason-coded evidence of deletions without retaining prohibited content.
5. Recompute descendant eligibility when permissions, protected sets or validation evidence change.

Exact matching is insufficient: [Yang et al.](https://arxiv.org/abs/2311.04850) demonstrate that paraphrasing and translation can bypass string-based benchmark decontamination and report contamination in generated datasets. **[INFERENCE]** Include UI-semantic and rendered-layout comparisons alongside HTML hashes; R05 must establish their operating thresholds.

Retain the existing UI preregistration's zero known overlap, independent judge and manual-review requirements. Its normalised HTML 13-gram thresholds, memorisation and diversity limits are principal-specific evaluation gates, not general-purpose similarity constants (`bench/preregistration/independent_evaluation_v1.json:339-367,416-423`).

### Validation and contribution policy

**[INFERENCE]** Apply mandatory rights, ancestry, structural, safety, execution and contamination gates to every arm. Then distinguish:

- **Unreviewed:** mandatory gates only; no discretionary expert quality selection.
- **Automatically validated:** independently computed task-specific properties and invariants.
- **Expert-reviewed:** blinded independent review with recorded accept, correct, reject or abstain decisions.

For UI examples, verify render correspondence, intended changes, asset integrity and preserved content. A measured overflow defect is evidence of overflow, not automatically of inferior overall aesthetics. Keep measured properties, derived rules and subjective preferences distinct.

Audit accepted **and rejected** samples by difficulty, generator and rare style. Record acceptance yield, error rates, cost per admitted example, coverage loss and concentration. Freeze the evaluation judge independently of training supervision, rewards and filtering; judge-only improvements cannot establish benefit (`bench/preregistration/independent_evaluation_v1.json:336-337,351-367`).

## Plan changes

### H35 — Govern synthetic training data (#160)

**[INFERENCE]** Add the following acceptance text:

- “Every emitted derivative records typed ancestry, separate input and supervision origin, actual generator and instruction evidence, model-generation depth or explicit unknown-depth status, and inherited permissions and partitions.”
- “Generation cannot access protected sources. Cycles, prohibited ancestry, incompatible rights, unauthorised routes, mixed partitions and unresolved protected-set matches prevent admission.”
- “Imported synthetic populations are identified independently of local generation. Deterministic projection cannot convert synthetic evidence into observed evidence or increase the independent-root count.”
- “Release evidence reports proposed, accepted, corrected, rejected and quarantined populations; contribution by examples and tokens; unique roots; depth, source and generator concentration; validation quality; diversity and review cost.”
- “Demonstrate enforcement with positive and negative fixtures, including transitive prohibited ancestry, unknown imported depth, stale generator evidence, rights revocation, protected exemplars and duplicate-family propagation. Record the verification command and evidence in the issue.”

Retain H14 and H15 as prerequisites specified by H35. Require their resulting contracts to support the ancestry and permission decisions above; their detailed designs were not independently reviewed here.

### H23 — Controlled empirical comparison

**[INFERENCE]** Add the experiment below to H23's preregistered comparisons. H23 is the measurement dependency named by #147; its full issue text was not retrieved.

## Cross-workstream

- **R02/R07:** Generator selection requires route-specific permission and accepted-example cost, not merely model availability.
- **R03/R06:** Representation changes must preserve ancestry; fingerprint the generation recipe, source population, validators and rights decisions separately from payload digests.
- **R05/R12:** Protected-family construction precedes generation. Isolation applies to retrieval indexes, prompts, annotation caches and rejection feedback as well as exported rows.
- **R08/R09:** Hold model, adaptation method and representation constant when estimating synthetic contribution. Evaluate transfer on previously unseen observed families.
- **R11:** An evaluator used for training labels or filtering is not independent release evidence. The historical judge identity recorded in the preregistration must be reconciled with ds14's actual manifest before interpreting independence (`bench/preregistration/independent_evaluation_v1.json:351-367`; `data/manifests/ds_webui_20261229_14.json:32476-32480`).

## Limitations and replication status

### H23 experiment — specified, not run

**[INFERENCE] Hypothesis:** Validated synthetic augmentation improves independently assessed human preference over equal-budget observed-only training without unacceptable memorisation, distribution narrowing or rare-family regressions.

Freeze authorised human-authored inputs and independently human-labelled supervision, partition by family before generation, and reserve an untouched human evaluation population. Disentangle input synthesis from label synthesis through separate matched comparisons.

| Arm | Population | Purpose |
|---|---|---|
| H | Human-only, including human labels | Independent anchor |
| H-repeat | Same observed population resampled to match exposure | Control for additional optimisation |
| S | Synthetic-only, known depth one | Test replacement |
| M | Human plus synthetic, known depth one | Test augmentation |
| M-review | Matched mixed population with expert review | Estimate review benefit |
| M-auto | Matched mixed population with automatic quality validation | Estimate automated selection benefit |
| M-depth | Matched mixed population at depths two and three, reported separately | Estimate recursion risk |

Use M as the unreviewed quality-selection control while retaining every mandatory gate. Generate common candidate pools where possible; report both matched training-token and matched acquisition-budget comparisons. Test 10%, 25% and 50% synthetic token shares on development data before freezing the final comparison. Keep initial checkpoint, optimiser, objective, training exposure and evaluation protocol fixed; use at least three training seeds where feasible.

Run training through Unsloth on Colab T4/L4; permitted generation and annotation calls through ProxyCLIAPI with the authorised DeepSeek route, subject to terms clearance (`AGENTS.md:64-84`). Record hardware, revisions, costs and evidence.

Primary metric: blinded human preference on unseen observed families. Secondary metrics: task correctness, subgroup preference, agreement, calibration, coverage of rare styles, memorisation, template concentration, rejection yield and cost. Estimate uncertainty by independent source family, accounting for seed variation and preregistered multiple comparisons.

**Proposed decision rule, not a measured threshold:** Promote a recipe only if its human preference advantage over both observed controls has a positive lower 95% confidence bound and a point estimate of at least two percentage points, critical subgroup non-inferiority is established within a preregistered two-point margin, and existing contamination and diversity gates pass. Determine sample size before final evaluation. An underpowered result is inconclusive. Judge-only gains, exposed-family-only gains or unresolved contamination fail the general-improvement claim.

### Named evidence follow-ups

- **H35 upstream rights audit:** Obtain the complete WebSight v0.2 generation and source-licence chain, the custom DeepSeek-Coder licence, and actual account/provider terms for historical annotations and prospective routes. Colab training terms and applicable intermediary agreements remain **[UNVERIFIED]**.
- **H23 observed reference population:** Establish sufficient independently human-labelled examples and evaluation power before comparing arms. Existing model-generated annotation coverage is not a substitute.
- **H23 recursion replication:** Measure depth and source-diversity effects independently; the cited literature does not determine their magnitude for UI aesthetics.

No benchmarks, training, quantisation, model downloads or new generation runs were performed. Repository counts are reported from committed evidence, not independently rerun. Several literature findings are based on fetched abstracts rather than complete methodological replication.

## Acceptance criteria

| Issue #147 checkbox | Status | Evidence |
|---|---|---|
| Generation, validation and contamination policy with required record metadata | **Met — research specification** | Typed ancestry, origin, depth, generator identity, permissions, protected partitions, validation, contribution and disposition specified. Implementation remains H35. |
| Measured comparisons, or an explicit statement that they await H23 | **Met — deferred measurement** | All requested populations are included in the H23 design. No Il-Divino treatment effect is claimed. |
| Findings, limitations, decision and replication status recorded; negative or inconclusive result counts | **Met** | Conditional recommendation, adverse evidence, unresolved rights, proposed decision rules and non-replication status documented. |

These criteria concern the research question, not completion of H35 or permission to release a dataset or model.

## Sources

All links below were fetched in this research run unless explicitly marked otherwise. Repository paths cited inline refer exclusively to `dfd4595`.

| Source | Evidence used |
|---|---|
| #147, #109, #160, #101 | Research scope, plan, H35 requirements and existing projection objectives. |
| [Self-Instruct](https://arxiv.org/abs/2212.10560), [phi-1](https://arxiv.org/abs/2306.11644), [Magpie](https://arxiv.org/abs/2406.08464) | Generated and mixed training recipes; abstracts fetched. |
| [Chan et al.](https://arxiv.org/abs/2409.19759), [Iskander et al.](https://arxiv.org/abs/2409.16341), [Schaffelder and Gatt](https://arxiv.org/abs/2511.01490) | Budget sensitivity, validation and diversity; abstracts fetched. |
| [The Curse of Recursion](https://arxiv.org/abs/2305.17493), [Nature article](https://www.nature.com/articles/s41586-024-07566-y), [Qiao et al.](https://arxiv.org/abs/2606.13732) | Recursion, sampling loss and biased verification; abstracts and Nature article excerpts fetched. |
| [Yang et al.](https://arxiv.org/abs/2311.04850) | Rephrased contamination and limits of string matching; abstract fetched. |
| [WebSight card](https://huggingface.co/datasets/HuggingFaceM4/WebSight), [technical report](https://arxiv.org/abs/2403.09029) | Synthetic origin, documented generation, licence conditions and report scope; card and abstract fetched. |
| [DeepSeek Open Platform](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html), [DeepSeek Terms of Use](https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html) | Express training and distillation permission subject to applicable conditions. |
| [OpenRouter](https://openrouter.ai/terms), [Fireworks](https://fireworks.ai/terms-of-service), [TokenLab](https://tokenlab.sh/tos) | Intermediary, ownership, model-specific and retention provisions; applicability to particular historical routes not established. |
| [Tongyi agreement](https://raw.githubusercontent.com/QwenLM/Qwen/main/Tongyi%20Qianwen%20LICENSE%20AGREEMENT), [Qwen4](https://huggingface.co/Qwen/Qwen4-35B-A3B), [AtomicChat](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF) | Older output-use restriction and distinct newer checkpoint metadata. |
| [Gemma Terms](https://gemma.ai/resources/terms/), [Gemma 4 licence](https://gemma.ai/resources/apache-2/) | Version-specific derivative and licence scope. |
| [DeepSeek-Coder](https://huggingface.co/api/models/deepseek-ai/deepseek-coder-33b-instruct), [Mistral](https://huggingface.co/api/models/mistralai/Mistral-7B-v0.1) | WebSight v0.1 generator licence metadata; custom licence text not fetched. |

## Implications for Il-Divino

| Finding | Consuming work package | Status at `dfd4595` |
|---|---|---|
| Existing deterministic projections retain source evidence and reject unsupported examples. | H35 | **Implemented in part** — projection controls exist; complete synthetic lineage does not. |
| Synthetic WebSight inputs and model-generated labels dominate the current corpus. | H35 | **Deferred** — separate origin classification, generation depth and contribution accounting required. |
| Source permission cannot substitute for output and upstream-route clearance. | H35 | **Deferred** — source gate exists; complete model-output review unresolved. |
| Protected-family and judge-independence requirements must precede generation. | H35 | **Implemented in part** — split audits and preregistration exist; end-to-end generation isolation is not established. |
| Synthetic quality, review benefit and recursion risk require matched downstream comparisons. | H23 | **Not statically checkable** — remote experiments and independent human evaluation required. |

## Deliberate non-claims

- No claim that synthetic supervision improves Il-Divino's aesthetic quality or that the proposed mixture and depth limits are empirically optimal.
- No claim that structural certification, annotation coverage or model agreement establishes human ground truth.
- No claim that upstream pretraining exposure can be excluded by downstream duplicate checks.
- No claim that every existing synthetic artifact is unlawful, cleared for redistribution, or covered by the repository's software licence.
- No claim that expert review invariably improves performance, that recursive collapse is unavoidable under every training regime, or that a model's commercial availability establishes permission to distil its outputs.
- No dataset or model release approval follows from this research decision.
