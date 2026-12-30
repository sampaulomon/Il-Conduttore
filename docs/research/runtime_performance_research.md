# Non-functional research — Runtime performance: Python control plane versus Rust rewrite

Retrieved: 2026-12-31 · Repo snapshot: pre-remediation · Scope: current `src/il_conduttore` implementation only

**Question:** What is the performance gap between the current stdlib-only Python harness and a Rust rewrite or recompile of the same design?

**Evidence status:** Microbenchmarks were run against the checkout at the pre-remediation checkout on macOS arm64 with Python 3.15.3. No Rust implementation was built or measured; all Rust speedup estimates are `[INFERENCE]`. The two recommended algorithmic fixes below were applied afterward.

## Verdict

**No whole-repository Rust rewrite is justified on performance grounds.** The largest measured costs are avoidable algorithms and filesystem access, not interpreter overhead.

A faithful same-design Rust rewrite would likely improve end-to-end wall-clock by about **1.2–3x** for typical control-plane workloads, because JSON I/O, fsync and subprocess waits dominate. `[INFERENCE]`

CPU-bound kernels translated unchanged could see larger gains — roughly **10–30x** for near-duplicate scanning and **20–50x** for bootstrap resampling — but those kernels are small compared with the filesystem-backed control plane. `[INFERENCE]`

## Method

Measurements used direct Python calls on the current checkout. Storage benchmarks used temporary directories. Results are single-host, mostly single-run wall-clock measurements, not statistically rigorous benchmarks.

- `digest_object` and `canonical_json`: 100,000 repetitions on a roughly 500-byte record.
- `find_near_duplicates`: text modality at 60, 120 and 240 items; the 120-item run was profiled with `cProfile`.
- `_bootstrap_ci`: 1,000 resamples with 400 and 800 observations.
- `Store.append_event`: 50–600 events in a temporary store; fsync-only and cumulative JSONL parsing were measured separately.
- Cold import startup: three subprocess runs of `import il_conduttore`.

## Findings

| Area | Measured on current checkout | Same-design Rust estimate | Dominant limiter |
|---|---:|---:|---|
| `digest_object` per small record | 4.0 µs/op | 2–4x faster `[INFERENCE]` | Python call overhead; JSON and SHA-256 already run in C/OpenSSL |
| `canonical_json` per small record | 3.0 µs/op | 2–4x faster `[INFERENCE]` | Python call overhead around C JSON encoder |
| `Store.append_event`, 600 events | 494 ms total, O(n²) | 2–5x faster `[INFERENCE]` | Full-ledger JSONL reread on every append |
| Near-duplicate scan, 240 unique items | 1.41 s, O(n² × tokens × SHA-256) | 10–30x faster `[INFERENCE]` | Recomputing semantic vectors for every pair |
| Paired bootstrap, 1,000 resamples × 800 observations | 110 ms | 20–50x faster `[INFERENCE]` | Pure Python resampling loop |
| Cold import startup | 42 ms | 10–30x faster `[INFERENCE]` | Python interpreter startup |
| Atomic write plus fsync, 600 writes | 16.6 ms on this host | Near parity `[INFERENCE]` | Syscalls and storage device |
| Artifact blob hashing | Not separately timed | Near parity `[INFERENCE]` | OpenSSL SHA-256 and blob I/O |

### 1. Ledger append is quadratic in event count

`Store.append_event` at `src/il_conduttore/core.py:267` calls `read_events` at `src/il_conduttore/core.py:251` before every append. Appending `n` events therefore parses the whole ledger O(n²) times.

At 600 events, cumulative full-ledger reads and parses took about 520 ms, while 600 append-plus-fsync writes took 16.6 ms and 600 canonicalize-plus-digest operations took 3.5 ms. The dominant cost is the reread, not durability or hashing.

### 2. Near-duplicate detection recomputes semantic vectors

`find_near_duplicates` at `src/il_conduttore/data.py:1001` compares every item pair. For each non-exact pair, `_pair_similarity` calls `_semantic_similarity`, which rebuilds both 64-dimension vectors through `_semantic_vector` at `src/il_conduttore/data.py:912` and re-hashes every token.

The 120-item profile recorded 14,400 `_semantic_vector` calls and 479,280 `sha256_hex` calls. Runtime rose from 96 ms at 60 unique items to 359 ms at 120 and 1,408 ms at 240. The stored fingerprint already contains a precomputed semantic vector, so most of this work is redundant.

### 3. Pure Python loops are visible but smaller

`_bootstrap_ci` at `src/il_conduttore/evaluation.py:841` scales linearly with observations and resamples: 28 ms at 200 observations, 110 ms at 800 and 491 ms at 3,200 for 1,000 resamples. Rust could run this loop much faster, but absolute cost is low.

### 4. Language-independent work dominates

- The repo is about 22,155 lines of stdlib-only Python across 16 modules under `src/il_conduttore`.
- The harness is a control plane for records, validation, registries and metering; principal training and inference live outside this repository. Even a zero-cost harness removes only the control-plane share of total pipeline time.
- Storage work is unchanged by language: atomic temp-file writes, `fsync`, JSONL rereads and directory scans remain the same syscalls and data volume unless the storage design changes.
- Python's hot JSON and SHA-256 primitives already execute in C or OpenSSL, narrowing the language gap.
- Storage writes are serialized by a single `RLock`; there is no CPU thread pool. The GIL is not a major current constraint, and Rust parallelism helps only if parallel CPU scans are introduced.
- Graph traversal such as `assess_impact` (`src/il_conduttore/research.py:1336`) and `_all_nodes` (`src/il_conduttore/research.py:1415`) repeatedly scans records and can degrade on large stores; this is an indexing problem before it is a language problem.

## Limitations

- Benchmarks use one host, one Python build and synthetic inputs; no real principal workload trace was available.
- No Rust prototype was built, so all Rust factors are `[INFERENCE]`, not measured comparisons.
- Startup numbers apply to one-shot scripts and CLIs; they do not matter for a long-lived process.
- The analysis does not quantify rewrite cost, migration risk, contract parity effort or long-term maintenance.

## Recommendation

1. Fix the O(n²) ledger append by maintaining an in-memory tail or checkpoint index instead of rereading the ledger on every append, using the existing lock for serialization.
2. Precompute semantic vectors once per item and compare stored fingerprints instead of recomputing per pair; consider exact-hash buckets and blocking to avoid pairwise comparison.
3. Stream or index directory and record scans, and batch durable writes where contract semantics permit.
4. Only after those changes, if CPU still dominates, extract the specific hot kernel behind a small native extension or CLI. A full Rust rewrite is defensible only for non-speed goals such as a single static binary, lower baseline memory, true multi-core scanning at very large record counts or a strict cold-start SLA.

## Follow-up status

- `Store.append_event` now caches the ledger tail keyed by file identity, size and modification time, avoiding a full ledger reread on every append while refreshing when another instance changes the file.
- `find_near_duplicates` now reuses the semantic vector already stored in each fingerprint instead of recomputing both vectors for every pair.
- `find_near_duplicates` now blocks candidates by exact digest, 64-bit Hamming banding and semantic overlap-subset/prefix indexes instead of comparing every item pair.
