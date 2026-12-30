# R08 — When adaptation is justified over retrieval and other non-training interventions

Issue: #151 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope:** Capability-gap classification and intervention selection for the shared research harness, including the web-UI aesthetics principal. Consuming work package: H40 #163.  
**Evidence status:** Primary-source review and static repository inspection complete for this decision framework. External experimental findings are abstract-level reports, not independently replicated results. No Il-Divino intervention comparison has been executed.

## Verdict

**Adopt the capability-gap hypothesis, with an important qualification: classify the gap to choose the first experiment, not to predetermine its winner.** [INFERENCE]

Start with retrieval when the missing input is accessible information; better instructions or demonstrations when the task is underspecified; deterministic tools when correctness can be computed; and supervised or preference adaptation when a persistent behavioural error survives appropriate non-training controls. Test a hybrid when access to evidence and the ability to use that evidence are separate bottlenecks.

**Authorize significant adaptation expenditure only against a named gap, a qualified non-training alternative, and a preregistered criterion for improvement or cost reduction.** A technically successful training run is not evidence that training was necessary. [INFERENCE]

Confidence is **high** that no universal ordering of interventions is justified by the retrieved evidence, **moderate** in the proposed diagnostic framework, and **insufficient** to select an intervention for Il-Divino itself. The evidence cannot establish whether its aesthetic generation task benefits more from retrieved designs, supervised fine-tuning (SFT), preference optimization, or their combination. Nor does it establish a universal minimum dataset size, serving-volume crossover, or acceptable quality regression.

## Findings

### The training matrix does not answer the decision question

The existing W18 experiment programme is a useful foundation. It distinguishes unmodified inference (E00), ordinary HTML SFT (E01), research-filtered and contextual SFT (E02–E03), preference and revision supervision (E04–E05), combined objectives (E06), and quantized deployment (E07). The controls include token-matched training comparisons, fixed evaluation conditions and repeated seeds (`docs/audits/training_experiments.md:39–64`).

That matrix can answer whether particular supervision strategies improve over ordinary training. It cannot establish whether training was preferable to retrieving relevant design references, improving the brief, or applying a deterministic correction. **E03 is contextual training, not a frozen-model retrieval baseline.** H40 explicitly identifies the missing classification and retrieval comparison.

The distinction matters because W18 is preregistered, not executed: `training_executed=false`, zero recorded runs, no checkpoints or metrics, and no authorization for external compute (`docs/experiments/training_experiment_status.json:12–35`). The separate hosted baseline comprises twelve tasks and a single judge; H18 #158 explicitly says it supports no model selection.

### Retrieval and training solve overlapping, not interchangeable, problems

| Evidence | Counterevidence or boundary | Decision consequence [INFERENCE] |
|---|---|---|
| [Ovadia et al.](https://arxiv.org/abs/2312.05934) report retrieval outperforming **unsupervised** fine-tuning for existing and novel factual knowledge. [Soudani et al.](https://arxiv.org/abs/2403.01432) find particularly strong retrieval results for less popular facts across twelve language models. | [Yang et al.](https://arxiv.org/abs/2601.07054) report SFT achieving the highest overall accuracy in their multi-hop QA comparison, despite strong retrieval gains and weak continual-pretraining gains. | Distinguish unsupervised knowledge exposure from supervised task learning. A result against one is not a verdict against the other. |
| [Ram et al.](https://arxiv.org/abs/2302.00083) demonstrate document grounding without modifying the language model. | The original [RAG paper](https://arxiv.org/abs/2005.11401) itself fine-tunes retrieval-augmented models. [Li et al.](https://arxiv.org/abs/2407.16833) find sufficiently resourced long context outperforming retrieval on average in their comparison, with retrieval retaining a cost advantage. | Record exactly which components are trained. Compare retrieval with simply supplying the necessary context when feasible. |
| [Mosbach et al.](https://arxiv.org/abs/2305.16938) find broadly similar out-of-domain generalization and substantial variation between controlled few-shot training and in-context learning. | [Liu et al.](https://arxiv.org/abs/2205.05638) report better accuracy and lower computational costs for parameter-efficient training in their settings. A [December 2026 comparison](https://arxiv.org/abs/2612.05231) reports an average crossover near 50 labelled examples across 17 narrow tasks, but explicitly reports task-dependent reversals. | Compare learning curves and inference costs; do not encode “50 examples” or any other universal training threshold. |
| [PAL](https://arxiv.org/abs/2211.10435) improves several reasoning tasks by delegating execution to an interpreter. | The model still has to produce the correct executable decomposition; the result concerns specified reasoning tasks, not aesthetic judgement. | When correctness is computable, test delegation before teaching the model to approximate the computation. |
| [RAFT](https://arxiv.org/abs/2403.10131) reports benefits from training models to use relevant documents and ignore distractors. An [agriculture case study](https://arxiv.org/abs/2401.08406) reports over six percentage points from fine-tuning and a further five from retrieval. | A [controlled 4B medical QA comparison](https://arxiv.org/abs/2604.23801) reports a 6.8-point advantage for the domain-adapted model, but no statistically significant retrieval gain in either model. | Measure the hybrid's incremental value. Complementarity is plausible, not guaranteed. |

These differences are substantive: knowledge source, supervision objective, retrieval quality, base model, task structure and deployment cost all vary. Pooling their reported improvements into an expected Il-Divino effect size would be unjustified. [INFERENCE]

### Adaptation has multiple objectives and multiple failure modes

[LoRA](https://arxiv.org/abs/2106.09685) freezes pretrained weights and learns low-rank updates. [QLoRA](https://arxiv.org/abs/2305.14314) propagates gradients through a frozen quantized base into low-rank adapters. These are means of implementing adaptation, not evidence that adaptation is the right intervention.

The distinction has consequences for retention. [Biderman et al.](https://arxiv.org/abs/2405.09673) report that standard low-rank configurations substantially underperform full fine-tuning in their programming and mathematics experiments, while better preserving performance outside the target domain. [Qi et al.](https://arxiv.org/abs/2310.03693) report that even benign fine-tuning can degrade safety alignment. Neither target-task quality nor reduced training memory is sufficient as a promotion criterion. [INFERENCE]

Likewise, [DPO](https://arxiv.org/abs/2305.18290) provides a direct preference-learning objective with favourable results on sentiment, summarization and dialogue. [Xu et al.](https://arxiv.org/abs/2404.10719) report that carefully configured PPO surpassed competing approaches on their evaluated alignment testbeds. Neither establishes that preference training is superior to SFT for web design. Preference supervision requires a demonstrated comparative judgement problem and trustworthy comparisons, not merely the availability of pairs. [INFERENCE]

### Implications of the nearest domain evidence

[Design2Code](https://arxiv.org/abs/2403.03163) identifies visual-element recall and layout generation as weaknesses in screenshot-to-code evaluation over 484 webpages. [WebSight](https://arxiv.org/abs/2403.09029) demonstrates fine-tuning a vision-language model on synthetic screenshot/HTML pairs. These support separating visual information recovery from code generation, but neither study establishes a gain in open-ended aesthetic preference.

In industrial C++ completion, [Wang et al.](https://arxiv.org/abs/2505.15179) report that appropriate retrieval can outperform fine-tuning alone and that their combination improves further; BM25 was particularly effective and efficient among the studied retrieval methods. [CodeRAG-Bench](https://arxiv.org/abs/2406.14497) identifies retrieval failures under limited lexical overlap and generation failures under inadequate context or evidence integration.

[INFERENCE] Il-Divino should therefore distinguish at least four failures: a missing design requirement, insufficient representation of a visual reference, inability to implement a known layout, and disagreement about which valid design is preferable. Treating all four as an aesthetic training deficit would obscure the intervention being tested.

## Decision / recommendation

### Capability-gap routing

The following is the proposed H40 decision table. It is an **[INFERENCE]** from the evidence above, not a universal empirical ranking.

| Named capability gap | First intervention and diagnostic | When adaptation becomes a justified candidate |
|---|---|---|
| Ambiguous instructions or missing constraints | Rewrite the task specification; provide structured requirements and a validated output contract. Compare with the original prompt. | A stable, correctly specified requirement remains systematically unmet on unseen examples. |
| Unfamiliar task or output convention | Few-shot demonstrations selected without evaluation-label access. Test alternative examples and ordering. | Quality plateaus below the target, varies excessively with exemplars, or recurring context costs violate the serving budget. |
| Missing, rare, private or changing information | Supply verified evidence directly, then compare retrieval against that ideal-context diagnostic. | The information is available but the model repeatedly fails to use it, or a stable supervised mapping provides an independently measured advantage. |
| Exact computation, schema validity or mechanically checkable constraint | Deterministic validator, parser, solver or bounded repair procedure; measure standalone correctness and end-to-end utility. | The remaining error is deciding which valid action to take, not executing the check. |
| Missing input signal or representation | Compare richer permitted inputs with the current representation; reassess whether the target is identifiable. | Only after demonstrating that the needed signal is present and the residual error is learnable. |
| Stable transformation, classification or generation behaviour | Strong prompt and demonstration controls; compare a conventional supervised estimator where the task allows it. | Representative input–target pairs exist and SFT improves held-out behaviour or materially reduces lifecycle cost without unacceptable regression. |
| Consistent disagreement between otherwise valid outputs | Explicit rubric, blinded pairwise assessment and agreement checks; compare selection or reranking without generator training. | Reliable preferences remain unmet by the strongest eligible baseline; compare preference optimization against matched SFT continuation. |
| Relevant context retrieved but ignored or misused | Remove distractors, improve ordering and test evidence consumption separately from retrieval recall. | A retrieval-conditioned training arm improves over both frozen retrieval and adaptation without retrieval. |
| Insufficient throughput or excessive recurring cost | Shorter prompts, caching, smaller qualified models, deterministic preprocessing or routing. | Adaptation meets a preregistered quality-retention margin and reduces measured total cost under a realistic workload. |
| Unreliable labels, leakage or unstable evaluation | Repair data, splits or evaluation before choosing an intervention. | No adaptation spend justified until the comparison becomes interpretable. |

A programme may select **neither retrieval nor adaptation**. A retrieval index is not a mandatory harness dependency, and an already adequate unmodified model is a valid outcome.

### Proposed controlled comparison — not run

**Hypothesis:** matching interventions to diagnosed residual errors improves the principal's held-out `design_score` or reduces cost at retained quality, relative to its strongest eligible non-training strategy. [INFERENCE]

1. Freeze a qualified base revision, development split, independent evaluation split, task specification, decoding settings, render configuration and judge rubric. Group derived pages and related templates before selecting demonstrations, building indexes or generating supervision. Record the permitted reference corpus independently of the evaluation corpus.
2. Establish an unmodified reference (**B**, corresponding to E00), improved instructions (**P**), few-shot examples (**F**), retrieval (**R**) and deterministic assistance (**T**). Test applicable combinations, including the strongest practical non-training system. Record exclusions and reasons; a programme need not run irrelevant arms.
3. Diagnose retrieval with independently selected relevant context (**O**) and matched irrelevant context (**N**). Exclude target artifacts, labels and equivalent derivatives. Compare coverage, useful-document recall, downstream quality, additional context tokens and latency. O is a privileged diagnostic, not a deployable candidate.
4. For a justified behavioural gap, compare SFT (**A**) and SFT plus preference supervision (**D**) against matched controls. Preserve W18's supervision-specific comparisons, particularly E04's SFT continuation control (`docs/audits/training_experiments.md:44–49`). Add retrieval plus adaptation (**AR**) using the same frozen retrieval policy as R.
5. Run a matched factorial comparison of P, R, A and AR. Hold all non-intervention variables fixed, including the underlying instruction policy. Report adaptation without retrieval, adaptation conditional on retrieval, and the interaction:
   \[
   I=(S_{AR}-S_A)-(S_R-S_P).
   \]
   A positive interaction alone does not establish that the hybrid is worth deploying.

Select the strongest feasible non-training comparator **on development data**, then lock the primary comparison before final evaluation. Report paired differences with uncertainty clustered by independent task or design family, variation across seeds, invalid-output rates, secondary functional metrics, and retained behaviour on independently specified tasks. Preserve W18's training seeds `[13, 29, 47]`, evaluation seeds `[1, 2, 3]` and matching requirements where applicable (`docs/audits/training_experiments.md:39,54`). [INFERENCE]

**Promotion rule [INFERENCE]:** preregister minimum useful gain \(\delta\), permissible retained-behaviour losses \(\epsilon_k\), uncertainty procedure, resource ceilings and acceptable operational risk. For a quality-driven decision, require the lower confidence bound of the primary paired gain to exceed \(\delta\), and each protected behaviour to satisfy its non-inferiority margin. For an efficiency-driven decision, require quality non-inferiority and a measured minimum cost reduction. A hybrid must justify its incremental cost against the better eligible individual intervention. Decline promotion on a material regression or resource violation; return **inconclusive** if uncertainty prevents a decision. Failure to reject a difference is not equivalence.

**Lifecycle accounting [INFERENCE]:** compare qualifying strategies over the same workload:

\[
C_j=F_j+Nq_j+\sum_u M_{j,u},
\]

where \(F_j\) includes preparation, training, indexing and deployment; \(q_j\) includes retrieval, reranking, context, inference and tool execution per request; and \(M_{j,u}\) includes each actual refresh, retraining and revalidation event. Report resource quantities separately from monetary prices, along with latency and refresh scenarios. An adapter's initial expense is recoverable through volume only if its recurring savings exceed its additional lifecycle costs. No universal monetary crossover is established.

**Execution boundary:** use Unsloth on Colab T4/L4 for matched adaptable-model experiments, and permitted DeepSeek-V4.1-Flash ProxyCLIAPI calls for hosted generation baselines and judging. Different model families are separate system comparisons, not causal controls for adaptation. No local benchmark, model download for execution, training or quantization (`AGENTS.md:64–78`). External execution remains unauthorized in the recorded W18 status.

## Plan changes

### H40 — Build the adaptation decision framework (#163)

[INFERENCE] Add the following requirements to its scope and acceptance evidence:

- **Before significant spend:** require a decision record containing programme and role, observable failure examples, gap classification, target behaviour, qualified model revision, strongest relevant non-training comparator, rejected alternatives with reasons, supervision source, budget and authorization. Define “significant” through the programme's budget policy rather than a global dollar amount.
- **Before execution:** require a registered comparison, data and reference-corpus manifests, intervention variables, retained-behaviour suite, practical effect thresholds, uncertainty method and resource limits. Distinguish frozen retrieval from training the retriever, generator or both.
- **After execution:** record quality, cost, latency, refresh burden, retained behaviour and evidence references; return `retain_baseline`, `use_non_training`, `adapt`, `hybrid`, or `inconclusive`, with reconsideration conditions.
- **Verification evidence:** demonstrate rejection of a training request without a named gap or applicable comparator; demonstrate acceptance of a valid non-training-only decision and an inconclusive comparison. Record the actual verification command and resulting evidence in H40 when implemented.

Do not silently reinterpret or replace W18's existing experiments. Register complementary intervention comparisons through H23 and link them to the applicable E00–E07 evidence.

## Cross-workstream

- H18 #158: supply role-qualified candidates and measured baseline capability. A declared capability is insufficient.
- H22 #129: supply reproducible SFT, parameter-efficient and preference recipes, checkpoint ancestry and effective supervision accounting.
- H23 #130: own the controlled comparisons, non-training alternatives, seed management, ablations and uncertainty. H40 consumes their evidence rather than duplicating experiment execution.
- [INFERENCE] R03, R04–R06, R07, R09, R11 and R12 respectively constrain representation adequacy, permissible evidence and derivatives, cost measurement, transfer tests, independent judgement and programme isolation. Retrieval must respect the same provenance and access boundaries as training.

These dependencies do not imply completion of H40's three explicit blockers.

## Limitations and replication status

**No experiment was run or replicated.** The literature evidence consists of fetched primary abstracts, not full-paper audits of datasets, controls, statistical analyses or implementation details. Results span different tasks and model families and are not interchangeable effect estimates. The repository inspection establishes the W18 comparison boundary, not the absence of every possible retrieval implementation elsewhere.

**Named follow-up — H40 intervention-selection pilot:** execute the comparison specified above after H18, H22 and H23 provide their required contracts and compute is authorized. Predeclare its practical margins and sample design using programme-specific development evidence. Preserve a final unseen-family evaluation and report negative or inconclusive results. This follow-up is necessary to choose an Il-Divino intervention, not to establish the routing framework.

## Acceptance criteria

| #151 criterion | Status | Evidence |
|---|---|---|
| Decision framework mapping gap types to first interventions, with evidence and limits. | **Met** | Capability-gap routing table, conflicting primary evidence, complete intervention scope, controlled comparisons and promotion rules. |
| Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts. | **Met** | Conditional recommendation, explicit limits and unexecuted pilot. The principal-specific winner remains inconclusive. |

Research acceptance does not constitute implementation or verification of H40.

## Sources

All linked sources below were **fetched on 2026-12-30**. Paper links are primary arXiv abstracts and metadata; full texts were not fetched.

| Sources | Supports |
|---|---|
| #151, #109 (relevant extracts), #163, #107 | Research question, consuming package and existing experiment scope. |
| #158, #129, #130 | Qualification, adaptation and experimentation dependencies. |
| `dfd4595:docs/audits/training_experiments.md:5–14,39–64,141–144`; `dfd4595:docs/experiments/training_experiment_status.json:12–35`; `dfd4595:AGENTS.md:64–78` | Preregistration, actual execution state and compute restrictions; fetched from committed blobs. |
| [RAG](https://arxiv.org/abs/2005.11401), [In-Context RALM](https://arxiv.org/abs/2302.00083), [long context comparison](https://arxiv.org/abs/2407.16833) | Trained versus frozen retrieval and direct-context alternatives. |
| [Knowledge injection](https://arxiv.org/abs/2312.05934), [less popular knowledge](https://arxiv.org/abs/2403.01432), [multi-hop QA](https://arxiv.org/abs/2601.07054) | Contrasting outcomes for retrieval, unsupervised adaptation and SFT. |
| [Few-shot controlled comparison](https://arxiv.org/abs/2305.16938), [T-Few](https://arxiv.org/abs/2205.05638), [narrow-task crossover study](https://arxiv.org/abs/2612.05231), [PAL](https://arxiv.org/abs/2211.10435) | In-context alternatives, cost and sample dependence, executable tools. |
| [RAFT](https://arxiv.org/abs/2403.10131), [agriculture](https://arxiv.org/abs/2401.08406), [medical QA](https://arxiv.org/abs/2604.23801) | Hybrid benefits and counterexample. |
| [LoRA](https://arxiv.org/abs/2106.09685), [QLoRA](https://arxiv.org/abs/2305.14314), [forgetting](https://arxiv.org/abs/2405.09673), [safety regression](https://arxiv.org/abs/2310.03693) | Adaptation mechanisms and retention risks. |
| [DPO](https://arxiv.org/abs/2305.18290), [DPO/PPO comparison](https://arxiv.org/abs/2404.10719) | Preference optimization and limits of algorithm rankings. |
| [Design2Code](https://arxiv.org/abs/2403.03163), [WebSight](https://arxiv.org/abs/2403.09029), [industrial code completion](https://arxiv.org/abs/2505.15179), [CodeRAG-Bench](https://arxiv.org/abs/2406.14497) | Front-end generation evidence and code-retrieval limitations. |

## Implications for Il-Divino

| Finding | Consuming work package | Status at dfd4595 |
|---|---|---|
| Training-objective comparisons require matched controls. | H23 / H40 | **Implemented in W18 preregistration only**; execution blocked. |
| Capability gaps must be named before adaptation expenditure. | H40 | **Deferred** — decision record and enforcement proposed here. |
| Contextual SFT cannot substitute for a frozen retrieval comparison. | H23 / H40 | **Deferred** — complementary non-training and factorial comparisons required. |
| Retained behaviour and lifecycle cost can reverse a target-quality decision. | H18 / H22 / H40 | **Deferred** — promotion evidence required. |
| Whether training improves unseen web-design quality relative to the strongest feasible non-training strategy. | H40 | **Not statically checkable** — requires the controlled pilot. |

## Deliberate non-claims

- No claim that retrieval, SFT, DPO, LoRA or a hybrid is the winning Il-Divino configuration.
- No claim that screenshot reconstruction, code completion or factual QA measures aesthetic preference.
- No claim that a published sample-size crossover, memory reduction or accuracy improvement transfers to this principal.
- No claim that unexecuted W18 experiments, historical smoke runs or the descriptive hosted baseline establish causal improvement.
- No authorization for training expenditure, implementation completion, or closure of H40's dependencies.
