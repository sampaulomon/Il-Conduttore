# R03 — Training data representation and modulation by capability

Issue: #146 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** Ten training-data forms, their relationship to learning objectives, and a controlled comparison protocol for the shared harness. Evidence comprises the committed Il-Divino implementation and audits, GitHub planning issues, primary research abstracts retrieved through the arXiv API, and the WebSight dataset card. No new training or evaluation experiment was performed. Recommendations and proposed experimental thresholds are marked `[INFERENCE]`.

## Verdict

**Make representation an independently versioned experimental variable, but do not select a universal winning representation.** Confidence is high in the need to distinguish representation, evidence selection, learning objective and training schedule; moderate in the capability-specific experimental priorities below; insufficient to claim that any alternative improves Il-Divino.

The strongest candidates are instruction–response supervision for generation, evidence-grounded critique for diagnosis, validated correction pairs for revision, comparable alternatives for preference learning, and paired visual evidence for visual understanding and screenshot-to-code. Ambiguity handling should be evaluated as a capability in its own right. Curriculum, contrastive objectives and negative examples warrant controlled ablations rather than default adoption.

The retrieved literature establishes promising results in particular settings, including negative and conditional results. It **does not establish a head-to-head ranking across all ten forms under the controls required by #146**. Controlled results for Il-Divino and subsequent principals await H23 and H37. This is an inconclusive empirical result, not evidence that representation is immaterial.

## Findings

### What the existing pipeline actually represents

At `dfd4595`, Il-Divino already separates some canonical supervision from model-specific rendering. The shared harness should extend that distinction rather than replace working projections.

| Existing representation | Committed evidence | Consequence |
|---|---|---|
| Instruction → HTML | `src/ildivino/train.py:96-108,297-306,380-389,497-546` derives a deterministic intent prompt and verbatim HTML completion, then adapts it to chat messages or prompt–completion. | A direct reference arm already exists. Changing serialization alone is not a new learning objective. |
| Screenshot and signals → rubric JSON | `src/ildivino/train.py:110-117,392-418`; `docs/training.md:91-103` describes optional screenshot inclusion alongside design signals. | Supports a prospective image-contribution ablation; annotation prediction is distinct from HTML generation. |
| Generation and structured critique | `src/ildivino/generation_supervision.py:40-91,94-150,1061-1079` defines seven generation objectives and one critique objective, with annotation requirements for critique. | Objective and capability are already distinct concepts. |
| Comparative supervision | `src/ildivino/preference_supervision.py:1-16,53-60,1856-1918,1994-2000` separates validated pairs from DPO, ORPO, reward-modeling, ranking and comparative-critique projections. | Reuse the evidence gate; do not equate projection availability with usable data. |
| Degradation and repair | `src/ildivino/revision_supervision.py:1-8,29-37,1777-1821` retains source identity, transformation, before/after artifacts, measured changes, functionality and validation status. | A suitable foundation for counterexample and correction experiments, provided validation passes. |

The reference snapshot `ds_webui_20261229_14` documents 6,035 retained samples and 4,698 training rows in each principal export (`docs/training.md:41-45`). The committed `data/processed/ds_webui_20261229_14/sft_train.jsonl` contains one user and one assistant message per row. Its manifest records 2,114,278 supervised completion tokens and 352,573 prompt tokens, no rejected or truncated rows, assistant-only masking and a canonical-text budget basis. The chat template had not yet been applied at that transformation stage.

**[INFERENCE]** Those counts are a useful reference, not proof that different trainers or representations consume identical effective tokens. The Colab trainer applies templates and constructs target masks (`training/colab_unsloth_sft.py:174-242,323`). Experimental accounting must therefore include post-rendering, post-mask measurements.

Two material constraints outweigh speculative representation gains:

- The W13 audit reports **zero validated preference pairs**: all 4,698 training samples had valid annotations but none had valid task metadata. All five derived format projections contained zero records (`docs/audits/preference_supervision.md`, verdict and coverage). The older axis-dominance exporter described in `docs/training.md:105-178` is not evidence that the stricter comparable-task population exists.
- W14 measured **32,537 experimental revision pairs, zero independently validated and zero decisive-training-eligible**. The proposed combined projection was not materialized (`docs/audits/training_experiments.md:84,115-116`).

H15 records that configurable weighting, sampling, curriculum and comparative ablations are absent. H37 similarly distinguishes existing diversity measurements from unimplemented contribution and learning-curve measurements.

### Literature assessment by representation

Reported effects below are the original authors’ abstract-level findings, not independently reproduced results. They use different tasks, scales and measures and must not be ranked by numerical magnitude.

| Form | Primary evidence, including counterevidence | Capability-specific experimental priority `[INFERENCE]` |
|---|---|---|
| **Instruction** | [FLAN](https://arxiv.org/abs/2109.01652) reports improved zero-shot transfer from instruction tuning across more than 60 tasks. Conversely, [Hewitt et al.](https://arxiv.org/abs/2409.14254) obtain instruction following from response-only training and narrow-domain adaptation. | Reference for generation. Compare semantically equivalent instructions; use response-only as a separate conditioning ablation, not proof that intent is dispensable. |
| **Worked example** | [Chain-of-thought prompting](https://arxiv.org/abs/2201.11903) studies inference-time demonstrations. [Scaling Instruction-Finetuned Language Models](https://arxiv.org/abs/2210.11416) includes chain-of-thought training alongside task and model scaling. Neither abstract isolates a matched web-design training effect. | Compare verified intermediate artifacts or design decisions with direct answers for compositional generation. Measure final artifact quality, not explanation length. |
| **Critique** | [Critique Fine-Tuning](https://arxiv.org/abs/2501.17703) reports 4–10% improvements over SFT across six mathematics benchmarks using teacher-generated critiques of noisy answers. | Prioritize grounded defect detection and rubric explanation. Test whether critique training transfers to generation rather than assuming it does. |
| **Correction** | [Constitutional AI](https://arxiv.org/abs/2212.08073) trains on revised responses. [SCoRe](https://arxiv.org/abs/2409.12917) finds offline correction-trace SFT often insufficient because of error-distribution mismatch or behavior collapse. [Self-Refine](https://arxiv.org/abs/2303.17651) improves outputs without additional training. | Compare direct repair, diagnosis-assisted repair and inference-only refinement. Evaluate naturally occurring model errors separately from constructed defects. |
| **Contrastive** | [CoIN](https://arxiv.org/abs/2402.11138) reports an average +2.5% accuracy on PromptBench using paraphrased instructions and a hidden-representation contrastive objective. | Test robustness to equivalent briefs and sensitivity to genuinely different constraints. Separate contrastive *examples* under SFT from a contrastive *loss*. |
| **Preference** | [DPO](https://arxiv.org/abs/2305.18290) offers an alternative preference objective; [ORPO](https://arxiv.org/abs/2403.07691) combines preference alignment with supervised training. [Kim et al.](https://arxiv.org/abs/2412.15282) find high-contrast pairs generally outperform low-contrast pairs, mixtures often work best, shared-prefix gains are marginal, and moderately difficult prompts generalize better than overly difficult ones. | Use comparable alternatives with independent evidence. Stratify by margin and difficulty; do not assume largest-margin-only selection or one optimizer wins. |
| **Counterexample** | [Learning From Failure](https://arxiv.org/abs/2402.11651) reports benefits from explicitly conditioned unsuccessful trajectories. [Hamdan and Yuret](https://arxiv.org/abs/2503.14391) find plausible near-misses influential under Likra, with gains concentrated in a training phase. | Test isolated, independently verified defects against obvious failures. Never present defective output as an unmarked desired answer. |
| **Multimodal** | [LLaVA](https://arxiv.org/abs/2304.08485) demonstrates visual instruction tuning. [WebSight](https://arxiv.org/abs/2403.09029) trains screenshot-to-HTML on synthetic pairs. [Design2Code](https://arxiv.org/abs/2403.03163) finds persistent visual-element recall and layout weaknesses on 484 real webpages. | Prioritize screenshot grounding, layout and element recall. Separate visual reconstruction from aesthetic judgment and test real-world transfer. |
| **Ambiguous** | [APA](https://arxiv.org/abs/2404.11972) reports better ambiguity handling while retaining clear-question answering. [ClarifyCoder](https://arxiv.org/abs/2504.16331) reports 63% communication and 52% good-question rates on ambiguous coding tasks. [Zhang et al.](https://arxiv.org/abs/2410.13788) report gains from evaluating subsequent conversational outcomes. | Train when to ask versus proceed using evidenced alternative interpretations. Score eventual task success and unnecessary questions on clear briefs. |
| **Curriculum** | [Instruction Tuning with Human Curriculum](https://arxiv.org/abs/2310.09518) reports gains over shuffling, including +4.76 on TruthfulQA. [Strategic Data Ordering](https://arxiv.org/abs/2405.07490) reports only slight improvements with Mistral-7B and Gemma-7B. | Treat ordering as a schedule intervention. Compare shuffled, easy-first and hard-first using exactly the same example multiset and exposure counts. |

The issue’s three starting references address related but different questions. [Data Shapley](https://arxiv.org/abs/1904.02868) describes example valuation relative to predictor performance. [LIMA](https://arxiv.org/abs/2305.11206) demonstrates strong alignment results with 1,000 curated examples on a 65B model; it does not establish a general sample requirement. [LESS](https://arxiv.org/abs/2402.04333) reports that an optimizer-aware selected 5% can often outperform the full instruction dataset. **[INFERENCE]** These support testing composition and contribution independently; none establishes that a particular representation caused the reported gains.

## Decision / recommendation

### Separate four experimental variables

**[INFERENCE]** Adopt a generic recipe over existing canonical evidence, with independently identifiable components:

1. **Representation:** model-visible inputs, evidence-derived targets, intermediate content, negative labels, modalities and inference-availability rules.
2. **Composition:** eligibility, source families, capability, difficulty, reliability, modality, example type, sampling probabilities and loss weights.
3. **Objective and rendering:** training loss, model adapter, processor, template, target mask, token limits and rejection policy.
4. **Schedule:** exposure order, repetitions, curriculum transitions and any adaptive selection checkpoint.

Each derived example retains all parent identities, evidence revision, split, transformation version and validation status. Preserve the distinction between collected labels, deterministic derivations and generated supervision. Record configured policies and realized distributions separately. The principal owns semantics, comparability and evaluation; the harness owns reproducible transformation, isolation, metering and comparison.

### Controlled comparison protocol

**[INFERENCE] — proposed experiment; not run.** Hypothesis: for a specified principal and capability, changing representation alone improves independent held-out quality at fixed training resources.

**Environment:** Colab T4/L4 for compatible training configurations; ProxyCLIAPI for approved inference-only controls or independent evaluation. No local training or benchmarking.

1. **Freeze the population.** Identify principal, capability, snapshot, approved source families and independent provenance groups. Assign groups to splits before projection. Use the intersection of eligible evidence across arms; reject cross-partition parents. Publish excluded counts and coverage loss. Keep the evaluation population fixed, independent of representation eligibility wherever the task permits.
2. **Freeze the training contract.** Pin base checkpoint and revision, tokenizer/processor, adapter configuration, objective, optimizer, learning-rate schedule, effective batch, update count, precision, context, masking policy and decoding/evaluation settings. Pair initialization and shuffle seeds across arms. Use at least three predefined training seeds where feasible; insufficient replication remains exploratory.
3. **Match resources explicitly.** Precompute rendered and supervised lengths, including visual tokens and paired continuations. Construct source-stratified matched batches under a preregistered total processed-token budget and supervised-token budget, with a proposed maximum 1% deviation. Preserve complete examples; do not truncate selectively or count padding as learning. Report unique parents, repetitions, masked tokens and actual accelerator time. If simultaneous matching is impossible, report separate fixed-exposure and fixed-compute comparisons and label the contrast confounded rather than declaring a pure representation effect.
4. **Change one factor.** Start with direct supervision versus alternative encoding of the same approved evidence. Then test composition, weighting and ordering independently. For interaction studies use a balanced representation × modulation factorial with both individual controls and the combined arm. Swapping SFT for DPO, adding a contrastive loss, introducing new annotation information or changing modality access is a separately labeled intervention, not an isolated formatting result.
5. **Measure learning, not merely training loss.** Evaluate the unchanged base model, direct reference and experimental arms at 25%, 50%, 75% and 100% of the common budget. Report learning curves, final performance, time to a predefined quality target, acquisition/validation cost, training cost and harmful subgroup shifts. Run both source-family removal and matched-size replacement ablations to separate quantity from composition.
6. **Make decisions before looking at results.** Preregister a capability-specific minimum useful improvement \( \delta \), maximum subgroup harm \( \epsilon \), and cost ceiling. Use paired differences on the same evaluation items, uncertainty clustered by independent source group and accounting for training-seed variability. Correct for multiple planned comparisons. Pass only if the adjusted 95% lower confidence bound exceeds \( \delta \), regression bounds stay within \( \epsilon \), and resource gates pass. An interval spanning the decision boundary is inconclusive; equivalence requires a separately specified equivalence margin.

### Capability scorecard

**[INFERENCE]** Il-Divino should instantiate the generic protocol as follows. Every row awaits H23/H37; none is a measured learning result.

| Capability | First comparison | Primary outcome and critical guardrail |
|---|---|---|
| Intent-conditioned generation | Direct HTML versus evidence-grounded worked example | Blinded brief fulfillment and rendered quality; executable output, accessibility and no invented requirements |
| Structured critique | Scores alone versus scores with grounded rationale | Agreement with independent adjudication and defect localization; unsupported observations |
| Revision | Direct repair versus critique-assisted repair | Independently verified defect resolution; collateral changes and unnecessary edits to correct designs |
| Comparative judgment | Validated pair decision versus comparative explanation | Held-out preference agreement; candidate-order reversal consistency and appropriate ties |
| Visual grounding | Signals-only versus screenshot-only versus both, using the same capable checkpoint | Layout and element recall or rubric agreement, according to objective; real-source generalization |
| Instruction robustness | Original versus verified equivalent and minimally changed briefs | Performance under paraphrase; responsiveness to changed constraints |
| Clarification | Direct response versus clarification-aware examples | Final task success after clarification; needless questions on unambiguous requests |

For other principals, require a corresponding capability-specific scorecard and independently approved evidence. Do not transfer Il-Divino’s rubric, difficulty rankings or successful sampling weights by default.

## Plan changes

| Work package | Concrete amendment `[INFERENCE]` |
|---|---|
| H15 — #157 | Add: “Generate alternative representations from the same approved parent evidence using separately versioned representation, composition, objective/rendering and schedule recipes. Support the ten R03 forms where evidence permits; record unsupported and ineligible forms explicitly. Preserve multi-parent lineage, split eligibility, supervision masks, validation status, negative-example semantics and realized exposure statistics. Supply matched reference arms and reject claims of isolated effects when objectives, available information or resource budgets differ.” |
| H37 — #161 | Add: “For each principal and capability, retain a paired comparison record with frozen population, checkpoint, objective, hyperparameters, budgets and evaluation; realized token/exposure counts; source-family removal and replacement ablations; learning curves; acquisition, validation and training cost; uncertainty and regression gates. Report improved, harmful, equivalent, inconclusive and ineligible populations separately. A failed eligibility gate is not a negative learning result.” |

Preserve H15’s existing H14/H28 dependencies and H37’s H15/H23 dependencies. The experimental designs do not bypass those blockers or constitute their completion evidence.

## Cross-workstream

- **R02/R07/R08:** Select compatible model revisions and resource envelopes before matching arms. Keep objective comparisons distinct from representation comparisons.
- **R04/R05:** Generated critiques, near-misses and ambiguous variants require evidence-quality controls and inherited duplicate-family splits.
- **R06:** Fingerprint the evidence snapshot, transformations, eligibility, rendering, masks, schedules, seeds and realized consumption independently.
- **R09/R10:** Reuse the comparison protocol across principals, not private examples or domain-specific recipes. Verify backend support for masks, weighting and multimodal processing before admitting an arm.
- **R11/R12:** Use blinded evaluation independent of the training-label producer where possible; restrict generated evidence and evaluation artifacts to authorized principals.

These are `[INFERENCE]` integration requirements, consistent with #109’s non-goals of shared private data, one universal runtime and automatic promotion.

## Limitations and replication status

- **H23/H37 controlled replication:** Not run. No training, benchmarking, quantization, model download or local MLX execution occurred. The scorecard describes experiments, not results.
- **H15 evidence readiness:** Recover comparable task metadata for preferences and independently validate revision transformations before decisive use. Current zero eligibility establishes a data constraint, not ineffectiveness.
- **Literature depth:** Primary abstracts were fetched, not complete methods, numerical tables, appendices or independent reproductions. Exact control matching and transfer of reported effects to design tasks remain unestablished.
- **Snapshot verification:** Repository findings use committed `dfd4595` only. The vision and canonical sample files were Git-LFS pointers; their contents were not independently inspected. Vision representation is established from committed code and documentation. The SFT manifest’s recorded generating SHA ends in `-dirty`; the committed export is observable, but exact historical regeneration is not established.
- **Source-shift assessment:** `docs/MODEL_CARD.md:314,331-332,358-360` identifies 5,764 WebSight examples among 6,035 retained samples. The [WebSight card](https://huggingface.co/datasets/HuggingFaceM4/WebSight) identifies synthetic data and specifies attribution, original-source compliance and disclosure of training use on release. Preserve these obligations and evaluate independently sourced designs before claiming generalization.

## Acceptance criteria

| Issue #146 criterion | Status | Evidence |
|---|---|---|
| Comparison protocol and literature assessment including negative results | **Met** | All ten forms assessed; controlled protocol distinguishes representation, objective and schedule. Includes response-only counterevidence, offline correction failures, conditional preference findings and small curriculum gains. |
| Controlled results per principal and capability, or an explicit statement that they await H23 | **Met by explicit deferral** | All controlled Il-Divino and subsequent-principal learning results await H23 and H37. No empirical winner declared. |
| Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts | **Met** | Architectural decision, evidence gaps, zero-eligibility findings, experiment design and inconclusive empirical verdict recorded. |

The research question can be recorded as **assessed, with controlled learning effects unresolved**. H15 and H37 remain implementation and measurement work.

## Sources

All sources listed below were **fetched in this run**. Paper evidence is limited to primary arXiv abstract metadata; repository paths and line references above refer to `dfd4595`.

| Source | Supports |
|---|---|
| #146, #109, #157, #161 | Research question, harness boundaries, affected packages and dependencies |
| [Data Shapley](https://arxiv.org/abs/1904.02868), [LIMA](https://arxiv.org/abs/2305.11206), [LESS](https://arxiv.org/abs/2402.04333) | Valuation, curation and targeted selection |
| [FLAN](https://arxiv.org/abs/2109.01652), [Instruction Following without Instruction Tuning](https://arxiv.org/abs/2409.14254), [Chain-of-Thought Prompting](https://arxiv.org/abs/2201.11903), [Scaling Instruction-Finetuned Language Models](https://arxiv.org/abs/2210.11416) | Instruction conditioning and worked examples |
| [CFT](https://arxiv.org/abs/2501.17703), [Constitutional AI](https://arxiv.org/abs/2212.08073), [SCoRe](https://arxiv.org/abs/2409.12917), [Self-Refine](https://arxiv.org/abs/2303.17651) | Critique, revision and correction limitations |
| [CoIN](https://arxiv.org/abs/2402.11138), [Learning From Failure](https://arxiv.org/abs/2402.11651), [Negative examples](https://arxiv.org/abs/2503.14391) | Contrastive robustness and counterexample conditions |
| [DPO](https://arxiv.org/abs/2305.18290), [ORPO](https://arxiv.org/abs/2403.07691), [Systematic preference examination](https://arxiv.org/abs/2412.15282) | Preference objectives, contrast, difficulty and mixture effects |
| [LLaVA](https://arxiv.org/abs/2304.08485), [WebSight](https://arxiv.org/abs/2403.09029), [WebSight card](https://huggingface.co/datasets/HuggingFaceM4/WebSight), [Design2Code](https://arxiv.org/abs/2403.03163) | Multimodal instruction, synthetic web data, terms and real-web failure modes |
| [APA](https://arxiv.org/abs/2404.11972), [ClarifyCoder](https://arxiv.org/abs/2504.16331), [Future conversation turns](https://arxiv.org/abs/2410.13788) | Ambiguity detection, clarification and consequential evaluation |
| [Human Curriculum](https://arxiv.org/abs/2310.09518), [Strategic Data Ordering](https://arxiv.org/abs/2405.07490) | Ordering effects and variation in reported gains |

## Implications for Il-Divino

| Finding → consequence | Consuming work package | Status |
|---|---|---|
| Canonical records and deterministic format adapters → retain as the reference projection layer | H15 | Implemented in the principal |
| Generation, structured critique, preference and revision projections → reuse evidence and eligibility distinctions | H15 | Implemented as projections; decisive preference and revision populations unavailable |
| Independently configurable modulation, negative-example and curriculum recipes → add matched experimental arms | H15 | Deferred |
| Learning curves, source-family ablations and contribution net of cost → distinguish improved data from additional compute | H37 | Deferred |
| Representation improves a particular capability without unacceptable regressions → require controlled measurements | H37, dependent on H23 | Not statically checkable |
| A successful recipe transfers to another principal → independently replicate against that principal’s baseline | H15/H37 | Not statically checkable |

## Deliberate non-claims

- No representation, curriculum, weighting rule, preference optimizer or example count is established as universally superior.
- Existing annotated samples do not establish valid comparable preference pairs; generated repair pairs do not establish correct repairs.
- Improved critique, explanation or screenshot reconstruction does not establish improved aesthetic generation.
- A model-specific loss change, additional supervision or expanded evidence modality is not an isolated representation effect.
- No controlled Il-Divino learning gain, transfer result, GPU feasibility result or cost saving is claimed.
