# R02 — Selecting model families by research role and measured capability

Issue: #145 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** Principal-independent model discovery and qualification for H17, H18 and H38. Current publisher declarations, selected governing licence texts, runtime documentation and the repository baseline were inspected. This is a static evidence review, not an execution or deployment certification.

## Verdict

**Select by role and capability, but qualify against the principal's actual task, data and operating constraints.** [INFERENCE] The hypothesis in #145 is supported as a harness design principle, not as an empirical finding that a particular model transfers successfully between principals.

The most useful initial comparison set is:

- **Reasoning, generation and multimodal understanding:** Qwen3.5, Qwen3-VL and Gemma 4, with DeepSeek-V4.1-Flash as the currently permitted hosted comparator.
- **Embedding and reranking:** Qwen3-Embedding and Qwen3-Reranker as distinct components; EmbeddingGemma as a licence-conditional alternative.
- **Visual representation:** SigLIP 2 and DINOv2 as frozen-feature baselines, not assumed aesthetic judges.
- **Extraction and OCR:** DeepSeek-OCR-2, GLM-OCR and PaddleOCR-VL, with general-purpose multimodal models as controls.
- **Teaching, student deployment and independent evaluation:** assignments to be earned separately through measured quality, transfer, cost, rights and independence tests.

These are **[INFERENCE] candidates for qualification, not winners**. Confidence is high in the architectural recommendation, moderate in the proposed comparison set and insufficient to rank models for Il-Divino. Published model capabilities and runtime listings cannot establish UI-design judgement, teacher effectiveness, independent evaluator validity, successful training on T4/L4, or production fitness.

## Findings

### 1. The repository has capability contracts, not a qualified model catalogue

At `dfd4595`, `docs/schemas/model_capability_profile.json:6` describes a model-independent contract for export adapters, compatibility checks and token budgets. Its required properties cover architecture, tokenizer, templates, modalities, precision, objectives and validation, but not publisher, licence, deployment rights or role qualification.

The existing `src/ildivino/model_profiles.py` distinguishes `declared`, `executed` and `blocked` evidence. These must not become approval states. For example, `docs/model_profiles/inkling2_small_fireworks_moe.json` records executed tokenization, template rendering and masking verification while explicitly excluding model-weight and training execution. The ranking profile records no executed scalar-head evaluation. See `docs/audits/model_portability.md` and H17.

H18 identifies only one descriptive hosted baseline, with 12 examples and a single judge. `docs/MODEL_CARD.md` reports no human labels or calibrated agreement. Consequently, the existing evidence supports neither a winning model nor an independently validated evaluator.

The distinction matters because #109 expressly separates revision identity, discovery, release acceptance and cross-principal validity through INV06, INV30, INV16 and INV31.

### 2. Current candidate inventory

The table distinguishes **publisher-declared licences** from directly inspected governing texts. Runtime evidence means documented implementation or loading support, not successful execution on project hardware. Proposed role assignments are [INFERENCE].

| Candidate and proposed role | Licence evidence | Runtime or compatibility evidence |
|---|---|---|
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B): reasoning, screenshot critique, generation, potential student | Apache-2.0; [actual licence fetched](https://huggingface.co/Qwen/Qwen3.5-4B/raw/main/LICENSE) | Publisher identifies a causal language model with vision encoder and Transformers/vLLM compatibility. [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) lists `Qwen3_5ForConditionalGeneration`; [Unsloth](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) lists 4B artifacts. |
| [Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct): dedicated multimodal comparator, annotation and student | Apache-2.0, publisher card | Card provides `Qwen3VLForConditionalGeneration`; [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) names this checkpoint and lists LoRA support; [Unsloth](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) lists 4-bit variants. |
| [Gemma 4](https://gemma.ai/models/gemma-4/model-card/): independent-family reasoning and vision comparison; E2B/E4B student candidates, 12B/26B-A4B/31B reference candidates | [Apache-2.0 governing text](https://gemma.ai/resources/apache-2/); [26B-A4B](https://huggingface.co/google/gemma-4-26B-A4B-it) and [31B](https://huggingface.co/google/gemma-4-31B-it) repositories report ungated access | [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) distinguishes standard and Unified implementations. [Unsloth](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) lists 12B, 26B-A4B and 31B distributions. |
| [DeepSeek-V4.1-Flash](https://huggingface.co/api/models/deepseek-ai/DeepSeek-V4.1-Flash): hosted baseline, teacher or judge candidate | MIT, publisher metadata; hosted-service terms separate | Publisher reports image-text-to-text, FP8 and `DeepseekV41ForCausalLM`. `AGENTS.md:64-84` permits this family through ProxyCLIAPI. [Unsloth](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) lists a Flash-1214 distribution; exact equivalence with the served revision is unverified. |
| [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B): retrieval and text representation | Apache-2.0, publisher card | Sentence Transformers loading example; [vLLM embedding documentation](https://raw.githubusercontent.com/vllm-project/vllm/main/docs/models/pooling_models/embed.md) names the checkpoint and pooling conversion. |
| [Qwen3-Reranker-0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B): second-stage relevance scoring | Apache-2.0, publisher card | [vLLM scoring documentation](https://raw.githubusercontent.com/vllm-project/vllm/main/docs/models/pooling_models/scoring.md) specifies sequence-classification overrides, `no`/`yes` classifier tokens and original-reranker handling. Not interchangeable with embedding inference. |
| [EmbeddingGemma-300m](https://huggingface.co/api/models/google/embeddinggemma-300m): licence-conditional representation comparator | Gated; [Gemma Terms](https://gemma.ai/resources/terms/) explicitly include EmbeddingGemma | Sentence Transformers metadata and [vLLM pooling support](https://raw.githubusercontent.com/vllm-project/vllm/main/docs/models/pooling_models/embed.md). |
| [DeepSeek-OCR](https://huggingface.co/api/models/deepseek-ai/DeepSeek-OCR) and [DeepSeek-OCR-2](https://huggingface.co/deepseek-ai/DeepSeek-OCR-2): text, document and layout extraction | MIT and Apache-2.0 respectively, publisher declarations | [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) lists separate OCR and OCR2 architectures. The second card documents dynamic resolution and separate grounded Markdown/free-OCR prompts. |
| [GLM-OCR](https://huggingface.co/zai-org/GLM-OCR): structured extraction | MIT model; publisher explicitly identifies an Apache-2.0 PP-DocLayoutV3 dependency in the complete pipeline | [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) lists `GlmOcrForConditionalGeneration`. Pipeline dependencies require their own records. |
| [PaddleOCR-VL](https://huggingface.co/PaddlePaddle/PaddleOCR-VL): document parsing and reading order | Apache-2.0, publisher card | [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) lists `PaddleOCRVLForConditionalGeneration`. The card identifies a newer 1.6 release; do not transfer approval to it automatically. |
| [Inkling 2 Mini](https://thinkingmachines.ai/model-card/inkling-2-mini/) and [Small](https://thinkingmachines.ai/model-card/inkling-2-small/): multimodal reference and potential teacher candidates | Apache-2.0, publisher cards | [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) distinguishes looped Mini from Small; [Unsloth](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) lists both. Small's published hardware configurations are outside the permitted single-GPU Colab comparison. Mini fit remains unmeasured. |
| [GLM-5.3-Flash](https://huggingface.co/api/models/zai-org/GLM-5.3-Flash) and [Kimi-K2.6](https://huggingface.co/api/models/moonshotai/Kimi-K2.6): alternative reference families | MIT and `other`/modified-MIT respectively; Kimi also declares custom code | [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) lists both, with a Rust frontend qualification for GLM-5.3-Flash. Neither has an established permitted execution route here. |

**Discovery-only extensions.** [SigLIP 2](https://huggingface.co/google/siglip2-base-patch16-224) declares Apache-2.0 and image-text retrieval/visual encoding. [DINOv2-base](https://huggingface.co/facebook/dinov2-base) declares Apache-2.0 and feature extraction without a fine-tuned head; its card expressly credits Hugging Face rather than the releasing team. [Qwen2.5-Coder-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct) declares Apache-2.0 and code specialization. These are useful proposed controls, but exact permitted runtime configurations were not established by the retrieved evidence. They should not enter a runtime-verified shortlist.

### 3. Evidence that changes the selection policy

**Licence inheritance is not a family-level boolean.** [Gemma 3-4B](https://huggingface.co/google/gemma-3-4b-it) is gated under the [Gemma Terms](https://gemma.ai/resources/terms/), whereas Gemma 4 is governed by [Apache-2.0](https://gemma.ai/resources/apache-2/). The former terms distinguish outputs from model derivatives but expressly include certain transfers through synthetic outputs and distillation in the derivative definition. They also impose redistribution conditions. [INFERENCE] A teacher's permission to generate outputs does not establish permission to train and distribute every resulting student. Review the particular transfer and release path.

**An architecture support listing is insufficient.** [vLLM](https://docs.vllm.ai/en/latest/models/supported_models/) documents preprocessing differences for Qwen-VL relative to official examples, distinguishes Gemma 4 Unified from tower-based models, and offers different support assurance levels. Its listed DeepSeek-V4 architectures do not by themselves establish support for the distinct V4.1 architecture reported by the [publisher](https://huggingface.co/api/models/deepseek-ai/DeepSeek-V4.1-Flash).

**Active parameters are not a deployment budget.** [Inkling Mini](https://thinkingmachines.ai/model-card/inkling-2-mini/) reports 26.4B total parameters and 5.4B active with looping, versus 3.4B on a single pass. [Gemma 4](https://gemma.ai/models/gemma-4/model-card/) reports 25.2B total and 3.8B active for its MoE variant. [INFERENCE] Record weight storage, active computation, loop count, numerical format, processor cost and measured working memory independently.

**General benchmarks cannot adjudicate the principal.** [MTEB](https://arxiv.org/abs/2210.07316) found no embedding method dominant across its evaluated tasks. [HELM](https://arxiv.org/abs/2211.09110) explicitly evaluates multiple desiderata across scenarios. [LLM-as-a-judge research](https://arxiv.org/abs/2306.05685) identifies position, verbosity and self-enhancement biases alongside promising agreement results. None establishes performance for the Il-Divino rubric.

## Decision / recommendation

### Adopt an eight-stage qualification ladder

[INFERENCE] The unit of selection should be:

**principal contract × role × immutable model revision × adaptation × execution configuration × evaluation version.**

Discovery creates a candidate. Every subsequent stage records evidence, failures and the conditions under which reconsideration is justified.

| Stage | Required evidence | Disposition rule |
|---|---|---|
| 1. Eligibility | Publisher, revision, governing terms, dependency licences, data permissions, permitted output reuse, adaptation and deployment route | Prohibited use fails; unresolved rights block the affected use. |
| 2. Compatibility | Architecture, tokenizer, processor, template, input/output schema, precision, runtime versions, supported objectives and hardware | Reject unsupported combinations explicitly. Distinguish documented compatibility from observed execution. |
| 3. Capability probes | Small, fixed role-specific examples covering ordinary cases, boundaries, malformed inputs and negative controls | All mandatory contract checks must pass; record unsupported capabilities rather than substituting another model. |
| 4. Principal benchmark | Frozen grouped splits, applicable baselines, independent targets, quality and uncertainty by slice | Require the preregistered superiority or non-inferiority criterion and mandatory slice floors. |
| 5. Adaptability | Frozen versus adapted comparison, permitted training method, derivative lineage, regression and transfer measurements | Adapt only for a demonstrated deficiency. Mark not applicable for immutable inference-only roles. |
| 6. Operational | Peak memory, throughput, latency distribution, valid-output rate, retries, total cost and failure recovery | All mandatory resource and reliability ceilings must hold in the intended configuration. |
| 7. Behavioural | Bias, robustness, abstention, unsupported claims, data leakage, prompt injection and relevant harmful behavior | Reject material policy violations; require independent evidence for evaluator roles. |
| 8. Release | Reproducible evidence bundle, intended uses, exclusions, residual risks, rollback target and explicit approval | Qualification permits consideration; only a recorded release decision promotes the revision. |

This follows the multi-scenario principle of [HELM](https://arxiv.org/abs/2211.09110), the intended-use and disaggregated reporting principles of [Model Cards](https://arxiv.org/abs/1810.03993), and the distinction between capability and propensity for harmful behavior in [Model evaluation for extreme risks](https://arxiv.org/abs/2305.15324). The exact ladder and gates are proposed harness policy, not claims that those papers prescribe this implementation.

### Role-specific experiments

All experiments below are **[INFERENCE], not run**. Use paired examples, grouped by independent source before splitting. Freeze primary metrics, minimum useful gains, non-inferiority margins, mandatory slices, failure ceilings and sample-size justification before observing candidate results. Estimate paired 95% confidence intervals by resampling independent groups. Insufficient precision is inconclusive, not a pass.

| Experiment | Hypothesis and design | Decision metric and pass rule |
|---|---|---|
| Reasoning, research and generation | Compare Qwen3.5, Gemma 4 and the permitted hosted baseline against the principal's existing method. Include answerable and deliberately underspecified tasks; validate generated artifacts independently. | Correctness, evidence attribution, artifact validity and unsupported-claim rate. Require improvement beyond the predefined margin without violating validity or factuality ceilings. |
| Multimodal critique | Compare source-only, screenshot-only and combined inputs on the same UI examples; include visually subtle defects and tall screenshots. | Independently verified defect precision/recall and pairwise preference agreement. Require incremental benefit over the best cheaper input configuration. |
| Embedding and reranking | Compare lexical retrieval, dense retrieval and dense retrieval plus reranking on held-out relevance labels and hard negatives. Evaluate visual features separately where applicable. | Recall@k and nDCG@k, with index size and latency. Require reranking to improve ranking quality without exceeding the end-to-end budget. |
| Extraction/OCR | Compare specialist OCR, a general VLM and deterministic source extraction where source is available. Include small text, multilingual layouts, tables and absent fields. | Character error rate, field F1, reading-order accuracy and hallucinated-field rate. Require acceptable performance on every mandatory document class. |
| Teacher/student | Compare identical student bases trained with independently audited teacher labels, available non-synthetic labels and a frozen baseline. Match training budgets and exclude overlapping evaluation groups. | Held-out student gain, teacher-error propagation, regression slices and full generation-plus-training cost. Require positive incremental utility and documented transfer rights. |
| Independent evaluator | Blind identities, balance presentation order and generator families, compare candidate judgements with independent human decisions and check preference reversals. | Human agreement, calibration, position and family-conditioned bias, abstention and reproducibility. Require agreement above its floor and bias below each ceiling. Family difference alone is insufficient. |
| Deployment | Compare eligible precision and runtime variants with the same reference inputs and decoding contract. | Require quality non-inferiority, valid-output reliability and measured memory, latency and cost within budget. |

For adaptation, [QLoRA](https://arxiv.org/abs/2305.14314) establishes a mechanism for training low-rank adapters through frozen quantized weights, not evidence that every listed multimodal architecture fits the project hardware.

**Execution boundary:** `AGENTS.md:64-84` permits Unsloth on Colab T4/L4 through generated drivers, or ProxyCLIAPI with DeepSeek-V4.1-Flash for applicable generation, baseline, judgement and annotation calls. No other hosted provider or local Mac execution is authorized by that policy. Candidates without a compatible permitted runner remain blocked. Human evaluation and paid compute require explicit owner authorization under #109.

**Selection rule:** [INFERENCE] Apply mandatory gates first, then publish the non-dominated quality–cost–latency alternatives, including adaptation feasibility. Use the principal's preregistered decision rule to choose among them. Do not compensate for a failed licence, safety or independence requirement with a higher aggregate score.

## Plan changes

| Work package | Concrete change [INFERENCE] |
|---|---|
| H17 — #125 | “Keep capability profiles as reusable contracts. Introduce immutable artifact and execution records containing publisher, resolved revision, component digests, tokenizer/processor/template, architecture, quantization, adaptations, runtime and dependency lineage. Store licence declarations, governing documents, permitted uses and evidence provenance separately. Discovery never changes the approved binding.” Add pooling, classification and visual-feature capability descriptions without forcing them into generative training contracts. |
| H18 — #158 | “Implement the eight-stage R02 ladder. Every role declares required capabilities, independent targets, baselines, mandatory slices, uncertainty method, resource ceilings and decision margins. Persist measured versus reported evidence, invalid outputs, rejection reasons and reconsideration conditions. Publish per-role trade-offs rather than a global ranking.” Include teaching, student deployment and independent evaluation as separately qualified roles. |
| H38 — #162 | “Maintain candidate, qualified, approved, deprecated and withdrawn lifecycle states independently of evidence status. Material changes to weights, adapters, provider revision, runtime, preprocessing, template, quantization, rights or benchmark contract trigger scoped requalification. Preserve the approved binding until explicit promotion; retain rollback identity and rejection history.” Add recurring drift probes and a fail-closed response to unresolved provider changes. |

## Cross-workstream

- **R03/R06:** Feature caches must identify the exact processor, pooling semantics, precision and revision; the Qwen preprocessing discrepancy makes runtime identity consequential.
- **R04/R08:** Teacher-output rights and derivative restrictions must travel with synthetic datasets and student adaptations. Quantized variants need their own evidence.
- **R05/R09:** Freeze duplicate groups before qualification. A result on Il-Divino cannot establish transfer; #109 assigns cross-domain proof to H32.
- **R07/R10:** Framework support and artifact availability do not establish measured hardware fit. The existing Inkling dependency conflict in `AGENTS.md:91-95` reinforces the need to pin and test the resolved environment.
- **R11/R12:** Judge independence requires calibration and lineage checks; permission to submit one principal's data does not authorize another's.

## Limitations and replication status

**Static review completed; empirical replication not attempted.** No model downloads for execution, benchmarks, training or quantization were performed. No historical non-compliant Mac evidence is counted.

Named follow-ups:

1. **H17 artifact-resolution review:** Capture immutable revisions, complete governing licence documents for each shortlisted checkpoint and derivative, provider terms and custom-code review. Publisher metadata verifies declarations, not every downstream right.
2. **H18 runner feasibility:** Resolve exact Unsloth integration and measured T4/L4 fit for each eligible role. The [Unsloth catalogue](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) is a distribution inventory, not a successful training record. Resolve the hosted DeepSeek revision independently of its alias.
3. **H18 independent benchmark:** Execute the proposed experiments only after authorization and benchmark readiness. `docs/independent_evaluation_protocol.md` is preregistered but blocked; preserve its blinding, independent raters, randomization and adjudication for the applicable UI comparison.
4. **H38 drift validation:** Exercise revision replacement, rejection, rollback and provider-change scenarios before relying on continuous qualification.

## Acceptance criteria

| Issue #145 criterion | Status | Evidence |
|---|---|---|
| Current candidate inventory with verified licences and runtimes | **Met at documentary level** | Current publisher licence declarations and runtime implementation documentation were fetched for the comparison inventory. Directly inspected licence texts, conditional candidates and discovery-only gaps are distinguished. No observed execution or blanket legal clearance is claimed. |
| Qualification method; no winner declared without measured principal-specific results | **Met** | Eight stages, role-specific experiments, gate rules, uncertainty and resource comparisons are specified. No model is selected. |
| Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts | **Met** | The design recommendation is supported; model superiority and transfer remain inconclusive, with named follow-ups and explicit execution status. |

## Sources

All linked sources in the inventory and findings were **fetched on 2026-12-30** through the coordinated evidence retrieval. The following index groups the principal evidence by purpose.

| Source | Supports | Status |
|---|---|---|
| #145, #109, #125, #158, #162 | Scope, invariants, baseline and affected packages | Fetched |
| [Qwen licence](https://huggingface.co/Qwen/Qwen3.5-4B/raw/main/LICENSE), [Gemma Terms](https://gemma.ai/resources/terms/), [Gemma 4 licence](https://gemma.ai/resources/apache-2/) | Governing texts and generation-specific distinctions | Fetched |
| [Gemma 4 card](https://gemma.ai/models/gemma-4/model-card/), [Inkling Mini](https://thinkingmachines.ai/model-card/inkling-2-mini/), [Inkling Small](https://thinkingmachines.ai/model-card/inkling-2-small/) and the publisher repositories linked in the inventory | Model identity, modalities, numerical formats and declared licences | Fetched |
| [vLLM model support](https://docs.vllm.ai/en/latest/models/supported_models/), [embedding](https://raw.githubusercontent.com/vllm-project/vllm/main/docs/models/pooling_models/embed.md), [scoring](https://raw.githubusercontent.com/vllm-project/vllm/main/docs/models/pooling_models/scoring.md), [Transformers](https://huggingface.co/docs/transformers/index), [Unsloth](https://unsloth.ai/docs/get-started/unsloth-model-catalog.md) | Documented architecture support, task-specific configuration and distributions | Fetched |
| [HELM](https://arxiv.org/abs/2211.09110), [MTEB](https://arxiv.org/abs/2210.07316), [Model Cards](https://arxiv.org/abs/1810.03993), [LLM-as-a-judge](https://arxiv.org/abs/2306.05685), [QLoRA](https://arxiv.org/abs/2305.14314), [Model evaluation for extreme risks](https://arxiv.org/abs/2305.15324) | Evaluation design, reporting, evaluator biases and adaptation mechanisms | Fetched; abstract-level evidence |
| [SGLang support page](https://docs.sglang.ai/supported_models/generative_models.html) | Independent SGLang runtime confirmation | [UNVERIFIED] HTTP 404; not relied upon |
| Repository files cited above at `dfd4595`, including `AGENTS.md:64-84`, `AGENTS.md:91-95` and `docs/schemas/model_capability_profile.json:6` | Local contracts, compute restrictions and evaluation readiness | Fetched at pinned commit |

## Implications for Il-Divino

| Finding | Consuming work package | Status at `dfd4595` |
|---|---|---|
| Existing capability and export contracts can inform registry records without conferring approval. | H17 | **Implemented:** profile and compatibility foundation only. |
| Immutable model discovery, governing-rights records and runtime lineage are required. | H17 | **Deferred:** discovery and lifecycle not implemented. |
| Screenshot critique, code generation, retrieval and evaluation require separate evidence. | H18 | **Deferred:** qualification and selection experiments not executed. |
| UI preference validity, teacher effectiveness, quantization fidelity and hardware fit require observed outcomes. | H18 | **Not statically checkable.** |
| A newly discovered revision must not replace an approved model automatically. | H38 | **Deferred:** continuous qualification and promotion lifecycle not implemented. |
| Cross-principal model suitability cannot be inferred from web-UI results. | H18/H32 | **Not statically checkable:** requires an independent second principal. |

## Deliberate non-claims

- No candidate is declared the best model, teacher, student, annotator or independent evaluator.
- No published benchmark is treated as an Il-Divino result.
- No runtime listing is treated as proof of successful Colab execution, training compatibility, numerical equivalence or acceptable cost.
- No publisher licence label is treated as comprehensive clearance for hosted use, synthetic-data transfer, adaptation or redistribution.
- No existing representative profile, tokenizer execution, historical Mac run or single-judge baseline is treated as release evidence.
- No universal model selection rule is inferred from a single principal.
