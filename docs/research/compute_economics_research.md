# R07 — Compute economics across permitted hosts and workloads
Issue: #150 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope:** Colab T4 and L4 through Unsloth, and ProxyCLIAPI through the permitted DeepSeek-V4.1-Flash route. Compare complete research workloads, including failures and recovery, rather than isolated accelerator or token throughput.

**Evidence status:** Repository policy, implementation, issue requirements, manufacturer specifications, Google Workspace plan pricing, Colab resource constraints and upstream API tariffs were retrieved. Account-specific charges, actual Colab compute-unit consumption, proxy routing and equivalent workload measurements remain unavailable. No model execution was performed.

## Verdict

**No permitted host can presently be identified as the cheapest for any workload. High confidence in this negative finding; insufficient evidence for a performance or cost ranking.** H39 explicitly records that the existing quantization matrix and probe contain no metered cost data. Neither public tariffs nor hardware specifications supply the missing measurements.

[INFERENCE] Adopt **total attributable cost per accepted result**, constrained by quality, authorization, reliability and deadline, as the placement criterion. Keep native resource consumption alongside monetary cost. This supports the hypothesis in R07 as a decision framework, not as an experimentally demonstrated result.

The evidence does establish three consequential distinctions:

1. Colab subscriptions buy an allocation of compute units and access opportunities, not guaranteed T4 or L4 hours. [Google Colab FAQ](https://research.google.com/colaboratory/faq.html)
2. ProxyCLIAPI is an intermediary, not a verified tariff. Its upstream project reports that built-in usage statistics are no longer shipped since v6.10.0. [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI)
3. The permitted hosts are not interchangeable for every workload. The repository authorizes the proxy for generation, automated baselines, judging and annotation—not training or quantization. `AGENTS.md:64–84`.

## Findings

### 1. Authorization determines the comparison set

The hard compute rule permits Unsloth on Colab T4/L4 using generated drivers, or ProxyCLIAPI at `http://localhost:8317/v1` with DeepSeek-V4.1-Flash for the specified inference activities. The development Mac cannot run benchmarks, quantization, training, MLX or model downloads intended for execution. Historical noncompliant Mac evidence is quarantined and cannot count toward gates. `AGENTS.md:64–84`.

Although `AGENTS.md:88–95` describes a Fireworks training recipe, the hard rule and #150 restrict this comparison to exactly three candidates. The existence of a recipe or a [Fireworks promotion](https://fireworks.ai/pricing) does not expand that authorization. Likewise, Google Cloud accelerator rentals and Colab Enterprise are outside the comparison.

[INFERENCE] Store execution authorization separately from advertised runtime capability. An unsupported workload/host combination should be marked **ineligible**, not benchmarked, assigned an infinite estimated price, or silently rerouted.

### 2. Current Colab economics and limits

Google's [Workspace add-ons table](https://knowledge.workspace.google.com/admin/getting-started/editions/google-workspace-add-ons) provides the following USD prices per user per month. These are **Workspace offers**, not verified personal-account offers.

| Workspace plan | Annual/fixed-term monthly rate | Flexible monthly rate | Monthly compute units | Allocated USD/CU at full utilization [INFERENCE] |
|---|---:|---:|---:|---:|
| Colab | Free | Free | No guaranteed allocation | Undefined |
| Pro | $8.33 | $9.99 | 100 | $0.08330 / $0.09990 |
| Pro+ | $41.66 | $49.99 | 500 | $0.08332 / $0.09998 |

The final column divides the displayed subscription price by the listed allowance. It is **not** a marginal purchase price, a GPU-hour rate, or an observed bill. The first-party table says 500 units for Pro+; a conflicting 600-unit search summary is [UNVERIFIED] and excluded. The [personal Colab signup page](https://colab.research.google.com/signup) was not successfully retrieved.

Google's [Colab FAQ](https://research.google.com/colaboratory/faq.html) establishes constraints relevant to placement:

- Hardware assignment fluctuates with demand and is not guaranteed regardless of subscription or compute-unit balance.
- Overall limits, idle timeouts, maximum VM lifetime and available accelerator types vary; Google does not publish fixed limits for all these factors.
- Free notebooks can run for at most 12 hours depending on availability and usage. Google describes 12 hours as the general maximum, with Pro+ continuous execution up to 24 hours when sufficient units remain.
- Paid runtimes can terminate when compute units are exhausted. Exhausted paid accounts revert to free-tier policies until replenished.
- High-memory runtime access concerns **system memory**; it is not an upgrade to the selected GPU's memory.

No first-party T4 or L4 compute-unit burn rate was retrieved. [INFERENCE] Measure actual unit consumption for each session; do not derive it from subscription price alone.

Google Cloud's [accelerator pricing](https://cloud.google.com/products/compute/pricing/accelerator-optimized) illustrates a further accounting trap: the displayed Iowa T4 price of $0.35/hour is a GPU attachment excluding the underlying machine, whereas the L4 `g2-standard-4` price of $0.706832276/hour describes a VM configuration. Neither is a Colab tariff. Their ratio is not evidence that an L4 Colab session costs twice as much.

### 3. Hardware and runtime feasibility

| Manufacturer specification | [NVIDIA T4](https://www.nvidia.com/en-us/data-center/tesla-t4/) | [NVIDIA L4](https://www.nvidia.com/en-us/data-center/l4/) |
|---|---:|---:|
| GPU memory | 16 GB GDDR6 | 24 GB |
| Memory bandwidth | 320+ GB/s | 300 GB/s |
| FP32 | 8.1 TFLOPS | 30.3 TFLOPS |
| Advertised FP16 Tensor performance | 65 TFLOPS | 242 TFLOPS with sparsity |
| Advertised BF16 Tensor performance | Not established by the retrieved table | 242 TFLOPS with sparsity |

NVIDIA specifies that the starred L4 Tensor figures are halved without sparsity. [INFERENCE] The L4 offers 50% more nominal GPU memory, but its listed bandwidth is not higher than T4's. A compute-bound speedup cannot automatically be transferred to memory-bound decoding, and the sparse headline figures do not establish dense training throughput.

At `dfd4595`, `training/colab_unsloth_sft.py:1–21,38–55` documents a four-bit Unsloth Inkling-2-Mini recipe for text and vision. The driver implementation requires CUDA, selects FP16 rather than BF16 below compute capability 8, and configures batch size 1, gradient accumulation 4, an eight-bit AdamW optimizer and seed 3407. Its smoke defaults include four optimizer steps, sequence length 1024 and eight input rows.

The current [bitsandbytes installation guide](https://huggingface.co/docs/bitsandbytes/main/en/installation) lists compute capability 6.0+ for NF4/FP4 and eight-bit optimizers, and 7.5+ for `LLM.int8()`. It lists Python ≥3.10 and PyTorch ≥2.6. The repository's preflight minimum is PyTorch 2.4. `training/colab_unsloth_sft.py:38–55`.

[INFERENCE] A machine passing the existing PyTorch minimum is not necessarily compatible with the current bitsandbytes release. Record the actual resolved package set and validate its combined requirements before measuring. The repository also documents a declared Unsloth/Transformers version conflict and a two-stage installation workaround; that is a reproducibility risk, not proof of runtime success. `AGENTS.md:91–95`.

The [vLLM quantization matrix](https://docs.vllm.ai/en/latest/features/quantization/) additionally distinguishes hardware-specific techniques and activation-scheme fallback. [INFERENCE] Record effective precision and kernel implementation rather than just requested quantization. This is a methodological observation, not authorization to add vLLM as a benchmark runtime.

### 4. ProxyCLIAPI economics and limits

The [DeepSeek pricing page](https://api-docs.deepseek.com/quick_start/pricing) identifies `deepseek-flash` as DeepSeek-V4.1-Flash-1214. It lists vision support, a 1M context, maximum 384K output, and both thinking and non-thinking modes. Legacy Flash names can resolve to the current model rather than their retired originals.

Direct DeepSeek API prices in USD per million tokens:

| Charge | Off-peak | Peak |
|---|---:|---:|
| Cache-hit input | $0.003 | $0.006 |
| Cache-miss input | $0.15 | $0.30 |
| Output | $0.60 | $1.20 |

Peak periods are 01:00–04:00 and 06:00–10:00 UTC Monday–Friday, excluding Chinese public holidays. Remaining hours are off-peak. [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing).

The direct API documents Flash concurrency of 2,500 at account level, HTTP 429 above the applicable limit, and connection closure if inference has not begun after ten minutes. [DeepSeek rate limits](https://api-docs.deepseek.com/quick_start/rate_limit).

**These are upstream reference terms, not verified limits or prices for the permitted proxy.** [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) supports configurable upstreams and OAuth-backed services. Its source repository reports removal of built-in usage statistics since v6.10.0 and planned retirement of built-in `/v0/management` endpoints on 2027-01-01 UTC in favor of `/v8/management`.

[INFERENCE] Capture sanitized usage at the harness boundary, reconcile it with authorized account-level billing evidence, and record requested and resolved model identities. Neither a compatible endpoint nor a matching alias establishes the provider, entitlement, caching behavior or actual charge. Do not depend on legacy management endpoints or store credentials.

For a **verified direct-equivalent tariff only**, off-peak reference cost is:

\[
C_{\mathrm{ref}}=
(0.003H+0.15M+0.60O)/10^6
\]

where \(H,M,O\) are cache-hit input, cache-miss input and output tokens. Peak reference cost doubles. [INFERENCE] Calculate by billing interval and retain missing usage categories as unknown; never substitute this reference estimate for an observed proxy charge.

## Decision / recommendation

### Adopt a workload-specific placement contract

[INFERENCE] Define the following profiles. Candidates are eligible for evaluation, not ranked.

| Profile | Eligible candidates | Accepted-result denominator |
|---|---|---|
| Text adapter training | Colab T4, L4 | Completed run reaching registered held-out criteria |
| Vision adapter training | Colab T4, L4 | Completed run meeting multimodal evaluation criteria |
| Quantization and compatibility probe | Colab T4, L4 | Valid artifact passing the registered correctness/quality gate |
| Generation and automated baseline | Colab T4/L4 through an authorized Unsloth driver; permitted proxy | Valid, quality-qualified completion |
| Annotation, synthetic generation and judging | Permitted proxy; Colab where an authorized equivalent driver exists | Accepted annotation, unique validated record or calibrated decision |

Do not count hypothetical Colab drivers as implemented. The existing smoke recipe establishes a starting configuration, not a throughput or quality benchmark. Different model identities permit a **system-level** comparison under common acceptance criteria, not a controlled claim about the relative speed of two runtimes.

For attempts \(r\) in a comparable profile \(w\):

\[
K_w=
\frac{\sum_r(C_{\mathrm{compute},r}+C_{\mathrm{transfer},r}
+C_{\mathrm{storage},r}+C_{\mathrm{recovery},r})}
{\sum_r A_r}
\]

[INFERENCE] Include unsuccessful attempts and discarded outputs. Charge recovery only for incremental costs not already included elsewhere. Zero accepted results means no demonstrated viable placement; unknown charges mean no monetary ranking. Report accepted outputs per native unit separately, with no invented conversion between compute units and tokens.

Keep marginal cash cost, allocated subscription cost, elapsed time and operator minutes distinct. Do not silently monetize human effort. Preserve queue time even when unbilled. Record cold, warm and resumed execution separately.

### Replication protocol

All experiments below are **not run**. Use the #109 reference dataset `ds_webui_20261229_14` for the first principal's frozen fixture, with only authorized exports and a recorded manifest. Other principals supply their own representative fixtures and quality gates.

**A — T4 versus L4, by profile.** [INFERENCE] Hypothesis: additional L4 consumption is offset by more accepted work or fewer capacity failures. Use generated Colab drivers, pin model and dataset revisions, and hold effective training work, input distribution, optimizer, seed and evaluation constant. Record hardware-dependent dtype changes as treatment differences. Sample independent, alternating or randomized session blocks across comparable demand periods; retain unavailable allocations and failed attempts. Begin with a bounded pilot, then preregister replication count from observed variability and authorized budget.

**B — Remote generation versus proxy.** [INFERENCE] Hypothesis: avoiding VM preparation makes routed inference cheaper at low volumes. Pair equivalent permitted prompts, image sizes, output limits and acceptance checks. Record model identity, thinking mode, cache state, timestamp, retries and actual charge. Vary volume to expose startup amortization. If models differ, blind evaluation of outputs and report only system-level results.

**C — Interruption and recovery.** [INFERENCE] Hypothesis: durable checkpoints lower expected completion cost for long sessions. On an authorized Colab run, compare uninterrupted execution with deliberate interruption and recovery over a bounded deterministic fixture. Measure serialization, transfer, repeated work and resumed sample coverage. Require valid final artifacts, no unexplained sample omission or duplication, and quality within preregistered tolerance. Estimate checkpoint economics only against measured interruption history or explicitly labeled scenarios.

**Common decision rule.** [INFERENCE] Reject configurations violating authorization, quality, memory, budget or deadline constraints. Publish all failures and successful attempts. Compare total cost divided by total accepted results, not the average of per-attempt ratios. For a monetary winner, require reconciled billing and a preregistered paired uncertainty analysis supporting lower cost while satisfying the quality margin; resample independent session blocks rather than individual correlated tokens. Otherwise report inconclusive. A single feasible candidate is a feasibility result, not evidence of price superiority.

## Plan changes

### H39 — Profile compute economics and workloads (#142)

[INFERENCE] Add the following requirements to H39, retaining its H20/H21 blockers:

- **Profile definition:** version the workload, fixture distribution, accepted-result predicate, quality margin, deadline, authorized routes, resource ceiling and equivalence class.
- **Attempt ledger:** retain principal and run identifiers, requested and actual hardware, model/runtime revisions, effective dtype, allocation outcome, queue/start/install/load/execute/checkpoint/export/recovery timings, throughput, peak device and host memory, transferred bytes, storage duration, operator minutes, failure category and accepted-result count.
- **Billing evidence:** store native units, accounting interval, applicable tariff and date, marginal versus allocated charges, retries, reconciliation status and uncertainty. Mark inaccessible proxy hardware telemetry unavailable rather than zero.
- **Placement report:** require a measured comparison, reproduction command or evidence location, hardware history and explicit invalidation conditions for every placement claim. Publish negative and inconclusive outcomes. Re-evaluate after material model, runtime, pricing, quota or workload changes.
- **Evidence handling:** generate Colab drivers with `uv run ildivino train --export colab_script`; return sanitized evidence to `docs/experiments/evidence/` with hardware, package versions and model revision as required by `AGENTS.md:74–79`. Never count quarantined Mac evidence.

## Cross-workstream

- **H20/H21:** H39 is blocked on #127 and #128 as recorded in #142. [INFERENCE] Agree the attempt identifier, event timings, native usage and failure semantics before implementing placement.
- **R02/R08/R10:** Treat memory estimates and runtime support matrices as screening evidence. The PyTorch/bitsandbytes requirements mismatch and effective precision belong in the environment record.
- **R03/R04/R05/R11:** Define acceptance after representation validation, filtering, deduplication and judge calibration. Raw generated tokens are not accepted records.
- **R06/R12:** Record resolved model and execution identity without secrets; keep billing, fixtures and outputs principal-scoped. [INFERENCE] Share engineering observations only at an authorized aggregation level.

## Limitations and replication status

No benchmark, training, quantization, MLX operation or model download was performed. There are no measured queue times, throughput, peak-memory observations, failure probabilities, recovery charges or accepted-output costs. No repository change is implied by this note.

**R07 account reconciliation — #150/#142:** Establish the owner's actual Colab plan, compute-unit ledger, proxy upstream identity and charge history through authorized, sanitized records. The consumer pricing page was inaccessible; Workspace rates cannot establish those terms.

**R07 matched replication — #150/#142:** Execute protocols A–C after the metering dependencies and resource authorization are available. Report separately any profiles for which equivalent work or reliable charges cannot be established.

The issue's MLCommons starting points were not fetched and do not support any claim in this note.

## Acceptance criteria

| #150 criterion | Status | Evidence |
|---|---|---|
| Metered equivalent workloads per profile; no ranking without measurements. | **Not met** | No metered workload executions exist in the retrieved evidence. Profiles and matched protocols are specified; no ranking is asserted. |
| Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts. | **Met** | Current first-party terms, policy, runtime constraints, decision method, remaining evidence gaps and unexecuted replication protocols are documented. |

**Research disposition:** Inconclusive; retain the measurement requirement. This note does not establish completion of H39 or justify closing its placement gate.

## Sources

All sources below were fetched on 2026-12-30 unless explicitly marked otherwise.

- #150, #109, #142 — scope, reference dataset, missing metering, dependencies and acceptance criteria.
- `dfd4595:AGENTS.md:58–95`, `dfd4595:docs/STANDARDS.md` §5, `dfd4595:training/colab_unsloth_sft.py`, `dfd4595:runs/fireworks_recipe.py` — policy, reporting requirements, training defaults and recipe boundaries; fetched from the Git object store.
- [Google Colab FAQ](https://research.google.com/colaboratory/faq.html), [Google Workspace add-ons](https://knowledge.workspace.google.com/admin/getting-started/editions/google-workspace-add-ons) — allocation uncertainty, session limits, subscription prices and compute-unit allowances.
- [Google Cloud accelerator pricing](https://cloud.google.com/products/compute/pricing/accelerator-optimized), [Fireworks pricing](https://fireworks.ai/pricing) — excluded tariff comparisons, not permitted placement evidence.
- [NVIDIA T4](https://www.nvidia.com/en-us/data-center/tesla-t4/), [NVIDIA L4](https://www.nvidia.com/en-us/data-center/l4/) — device specifications and sparsity qualifications.
- [bitsandbytes installation](https://huggingface.co/docs/bitsandbytes/main/en/installation), [vLLM quantization](https://docs.vllm.ai/en/latest/features/quantization/) — runtime requirements and hardware-specific implementation constraints.
- [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing), [DeepSeek rate limits](https://api-docs.deepseek.com/quick_start/rate_limit), [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) — upstream reference rates, limits, aliases and proxy metering caveats.
- [UNVERIFIED] [Colab personal pricing](https://colab.research.google.com/signup) — attempted; JavaScript/sign-in prevented tariff retrieval.
- [UNVERIFIED] [MLCommons inference](https://mlcommons.org/benchmarks/inference-datacenter/), [MLCommons training](https://mlcommons.org/benchmarks/training/) — issue bibliography, not fetched.

## Implications for Il-Divino

| Finding | Consumer | Status |
|---|---|---|
| The authorized Colab smoke recipe distinguishes text and vision and selects FP16 below capability 8. | H39 workload definition | **Implemented** in the existing driver; economic instrumentation not established |
| Account-specific compute-unit consumption and proxy charges determine actual placement cost. | H39, dependent on H20/H21 | **Not statically checkable** |
| Current hardware specifications cannot prove workload fit or economic superiority. | H39 placement gate | **Deferred** pending remote replication |
| Accepted-output accounting must include failures, rejection and recovery. | H39 measurement report | **Deferred** pending metered evidence |
| Historical Mac measurements cannot satisfy a placement gate. | H39 evidence eligibility | **Implemented** as repository policy; automated enforcement not established |

## Deliberate non-claims

No T4/L4 hourly Colab rate, guaranteed allocation, proxy entitlement, installed package compatibility, model fit, quality equivalence, measured saving or cheapest host is claimed. No external hosting alternative is recommended or authorized. A documented protocol is not a completed measurement.

## Retrieval requests

- https://colab.research.google.com/signup — authenticated, owner-applicable plan terms and compute-unit purchase pricing, without credentials or personal identifiers.
- `site:research.google.com/colaboratory "compute units" "T4" "L4" consumption` — first-party accelerator-specific unit accounting, if published.
- the private upstream repository — H20's actual metering contract and verification requirements.
- the private upstream repository — H21's actual execution and evidence contract.
- `dfd4595:docs/experiments/quantization_scaling_matrix.json` — existing profile identifiers and artifact fields for H39 integration.
