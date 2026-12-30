# R05 — Duplicate detection and contamination controls by modality

Issue: #148 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** Research decision for H16 (#124) and H36 (#141). Primary literature, implementation documentation, commit-pinned code and historical audits reviewed. No new experiments performed. Existing audit measurements are distinguished from proposed calibration criteria.

## Verdict

**Adopt layered detection, with separate policies for identity, similarity, ancestry and prohibited overlap.** Confidence is high that these relations cannot be represented adequately by one fingerprint; moderate in the proposed provider selection; insufficient to endorse numerical enforcement thresholds for the current dataset.

For the web-UI principal, retain full SHA-256 identity checks, explicit source ancestry, content-aware screenshot hashes, corroborated text/template evidence and complete-linkage family grouping. Add versioned canonical representations, MinHash-based candidate discovery for sufficiently substantial text and structural features, and an embedding-based discovery challenger for disguised examples. Evaluate SimHash and PDQ against the baseline rather than making either mandatory.

**The effectiveness question remains empirically inconclusive for `ds_webui_20261229_14`.** Historical measurements establish that the revised family policy reduced pathological clustering and a small earlier precision sample passed. They do not establish current precision, recall, false-positive rates or false-negative rates across transformations. In particular, clean known-family splits do not establish absence of contamination. H36 must supply that evidence before approximate matching becomes an independently sufficient exclusion rule.

These conclusions address #148 and the ancestry, evaluation protection, calibration and negative-result requirements of #109, especially INV04, INV05, INV15, INV23 and INV24.

## Findings

### Existing implementation is a substantial baseline

The repository already distinguishes several kinds of evidence. It does not merely deduplicate files.

| Mechanism at `dfd4595` | Behaviour and limitation |
|---|---|
| Content addressing | Full SHA-256 helpers for bytes, UTF-8 text and files; `sha256_json` uses compact, sorted-key JSON. `content_key` truncates to 32 hexadecimal characters explicitly for bucketing, not provenance. `src/ildivino/hashing.py:15-38`. |
| Exact exclusion | Matching content SHA-256 excludes a duplicate; matching screenshot SHA-256 excludes a record categorised as a near-duplicate. Both record ownership and a family edge before continuing. The latter is an **exact screenshot digest match**, despite the exclusion category. `src/ildivino/build.py:940-1010`. |
| Strong grouping | Exact HTML and nontrivial normalized visible text can union records. Text requires at least 60 characters and eight tokens. Normalization removes selected tags, collapses whitespace and lowercases text. `src/ildivino/build.py:30-39,442-456,1040-1085`. |
| Weak textual evidence | Same-title pairs require text similarity ≥0.90; same-template pairs ≥0.70; both require at least 40 characters. Similarity is `difflib.SequenceMatcher`, not MinHash or SimHash. `src/ildivino/build.py:459-469,1092-1155`. |
| Weak visual evidence | Two 64-bit hashes over a content-bounded grayscale crop: average hash Hamming distance ≤6 **and** horizontal difference hash distance ≤8. Low-content or low-variance crops are skipped. A match additionally requires template agreement or sufficient text similarity. `src/ildivino/build.py:30-39,625-698,1092-1155`. |
| Cohesion and isolation | Strong components merge through complete linkage over corroborated weak evidence, preventing weak-only transitive chains. Family membership determines ordinary splits; holdout status propagates across a family. Validation checks cohesion and cross-split membership. `src/ildivino/build.py:506-549,1157-1328,1690-1736`. |
| Protected digests | Holdout and calibration registries supply forbidden digests; matching includes HTML, nested digest fields and decoded base64 payloads. A strict holdout loader rejects missing or empty sources, but other paths permit missing sources to contribute an empty set, and `assert_rows_clear` returns when the forbidden set is empty. `src/ildivino/holdout.py:134-178,196-230,355-378`. |

Tests cover cross-source screenshot identity, tampered family isolation, near-text grouping, complete-linkage determinism and nontrivial exact text (`tests/test_build.py:628-666,1015-1075`). These establish intended behaviour, not statistical detection performance.

[INFERENCE] Preserve the existing cohesion rule. Reconsider whether shared nontrivial visible text should always constitute strong identity: the repository itself documents unrelated demonstrations sharing long filler paragraphs (`docs/audits/family_precision.md:147-155`). Likewise, equal rendered pixels need not imply interchangeable HTML, accessibility or behavioural observations. The principal must define which differences matter for its research question.

### What the existing measurements establish

The historical family-precision audit records a major improvement:

- On the 803-record historical corpus, the largest retained family fell from 753 records to 38. Including excluded members, the corresponding largest-family counts were 769 and 44.
- On `ds_webui_20261229_14`, 6,035 retained records occupied 5,913 groups. The largest retained family contained 33 records (0.55%); 49 duplicate-family entries were recorded, 46 with at least two retained members.
- The manual historical precision sample found 30 genuine pairs out of 30, with reported Wilson 95% interval 0.8865–1.0000. The audit explicitly disclaims a precision estimate for the current dataset.

Source: `docs/audits/family_precision.md:3,19-34,38-81,140-155`.

A separate historical 803-record audit found no exact HTML, normalized HTML or screenshot SHA-256 repeats among retained records. Nevertheless, visual similarity yielded the following candidate counts (`docs/audits/dataset_quality.md:109-140`):

| Historical criterion | Candidate pairs | Cross-split pairs | Largest cluster |
|---|---:|---:|---:|
| pHash ≤4 | 272 | 81 | 29 |
| pHash ≤8 | 1,138 | 407 | 261 |
| pHash ≤10 | 2,201 | 788 | 438 |
| pHash ≤8 and thumbnail RMS ≤0.03 | 590 | 180 | 128 |

These are screening results, **not labelled contamination counts**. Nor is the audit’s pHash criterion interchangeable with the current average/difference-hash implementation. [INFERENCE] Both the substantial variation with threshold and the historical giant family argue against treating a distance cutoff followed by unrestricted connected components as proof of identity.

### Algorithm choice and blind spots

| Modality or relation | Recommended method [INFERENCE] | Evidence and blind spots |
|---|---|---|
| Raw bytes and immutable artifacts | Full SHA-256, with artifact type and representation recorded. | [NIST SHS](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) provides the hash-standard reference; `src/ildivino/hashing.py:15-38` establishes the implementation. Byte changes defeat exact equality. Never use a shortened bucket key as final identity. |
| Structured data and canonical content | Hash a versioned, explicitly specified canonical representation alongside the original. | [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) specifies deterministic JSON canonicalization. The repository’s Python serializer is not demonstrated to conform to JCS. HTML, text and decoded image normalization require separate policies; removing meaningful distinctions creates false equivalences. |
| Text, HTML and structural features | Shingle-based MinHash for discovery; verify with actual set resemblance and directional containment. Retain the existing text matcher as a baseline. | [Broder](https://www.cs.princeton.edu/courses/archive/spr05/cos598E/bib/broder97resemblance.pdf) distinguishes resemblance from containment. Shared boilerplate can dominate; short texts provide little evidence; paraphrases can escape. A copied passage embedded in a long document warrants containment testing even when global resemblance is low. |
| Weighted text or structural vectors | SimHash-style random-hyperplane signatures as a challenger; Hamming retrieval followed by vector or feature verification. | [Charikar](https://www.cs.princeton.edu/courses/archive/spr04/cos598B/bib/CharikarEstim.pdf) gives hyperplane collision probability $1-\theta/\pi$. This supports angular-similarity sketches, not a universal distance threshold. Feature weighting, sparse inputs and dominant common features change the operating point. |
| Screenshots and images | Retain content-aware average/difference hashes; compare DCT-style pHash and PDQ on labelled variants. | [Krawetz](https://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html) describes difference hashing and explicitly distinguishes scaling from rotation. [McKeown and Buchanan](https://arxiv.org/html/2212.08035v1) evaluate inter-image and variant distances at million-image scale. Cropping, reflow, blank regions and visually common templates require independent UI-specific assessment. |
| Semantic and disguised copies | Embedding retrieval for candidates, then task-specific verification or adjudication. | [SemDeDup](https://arxiv.org/abs/2303.09540) reports substantial redundancy reduction on a LAION subset; [D4](https://arxiv.org/abs/2308.12284) reports benefits from embedding-based selection after deduplication. Neither establishes that semantically similar examples are prohibited copies. |
| Acquired and synthetic descendants | Persist and traverse source, parent, generation and transformation links; inherit prohibited-use restrictions. | #109 requires ancestry preservation and partitioning before derivation. [INFERENCE] Recorded ancestry detects known descendants even when their content changes completely, but cannot recover missing, incorrect or external provenance by itself. |

The evidence supports discovery through multiple channels, not simply more aggressive filtering:

- [FineWeb §3.4](https://arxiv.org/html/2406.17557v1) used English word five-grams and 112 MinHashes in 14 bands of eight, targeting approximately 75% similarity. Its individual-snapshot deduplication outperformed the studied global alternatives. [INFERENCE] The scope and retention policy of deduplication can change dataset quality; more removal is not inherently better.
- [MinHash LSH documentation](https://ekzhu.com/datasketch/lsh.html) gives candidate probability $P(s)=1-(1-s^r)^b$ for similarity $s$, $b$ bands and $r$ rows. [INFERENCE] FineWeb’s parameters yield approximately 77% candidate probability at $s=0.75$ under that model, not guaranteed retrieval at the nominal threshold. Search recall must be measured separately.
- The [PDQ reference README](https://raw.githubusercontent.com/facebook/ThreatExchange/main/pdq/README.md) recommends distance ≤31 and discarding hashes of quality ≤49. These are useful **challenger settings**, not established UI enforcement thresholds. McKeown and Buchanan report mean normalized PDQ distance 0.5000 for unrelated Flickr images, with a range extending down to 0.0391 ([Table 3](https://arxiv.org/html/2212.08035v1)); even unrelated-image comparisons can produce unusually close scores.
- [Yang et al.](https://arxiv.org/abs/2311.04850) demonstrate that paraphrasing and translation can bypass string-based benchmark decontamination, including risks in synthetic data. [Lee et al.](https://aclanthology.org/2022.acl-long.577/) report reduced memorized output and train–test overlap after text deduplication; [Kandpal et al.](https://arxiv.org/abs/2202.06539) relate repetition to memorization and privacy exposure. These motivate detection across learning paths, without establishing transfer of any specific threshold to web-UI data.

## Decision / recommendation

### Separate evidence from action

[INFERENCE] The shared harness should provide a modality-neutral evidence contract. Providers should produce versioned signatures and scored candidate pairs, not silently remove data.

1. **Identify:** Record immutable raw digests, canonical digests with policy versions, source identifiers and derivation edges. Partition source families before generation or other derivation.
2. **Discover:** Union candidates from authorized identity registries, ancestry, text/structural sketches, visual distances and optional embedding searches. Record unavailable or skipped modalities explicitly.
3. **Verify:** Preserve the unordered pair, provider/configuration version, underlying representation digests, raw scores, retrieval channel, supporting evidence and adjudication. Distinguish exact identity, transformed copy, partial containment, common template, semantic resemblance, intentional contrast and unresolved relation.
4. **Decide:** Apply independent policies for storage sharing, training retention, family grouping and protected-data exclusion. A legal training example may be ineligible for an independent evaluation split without being a duplicate worth deleting.
5. **Audit:** Check both final groups and individual cross-boundary matches. Complete linkage prevents bridging, but a rejected cluster merge does not invalidate a genuine cross-split pair. Quarantine unresolved protected overlaps rather than treating a missing match or incomplete group as clearance.

Known protected identities and ancestry require mandatory blocking on prohibited paths. Approximate evidence without calibration supports review and quarantine, not irreversible automatic deletion. A private fingerprint search must obey the authorization boundary required by INV29 of #109.

### H36 calibration experiment — not run

**Hypothesis [INFERENCE]:** Multichannel discovery plus corroborated verification improves recall of transformed copies at the same false-merge ceiling as the existing policy, without suppressing aesthetics-relevant contrasts.

**Execution environment:** Authorized Colab T4/L4 session, using CPU operations there for deterministic hashing and structural comparisons and accelerator inference only for approved embedding challengers. Use an authorized ProxyCLIAPI route only if a separately approved semantic adjudication comparison is required. No local execution.

**Population and labels:**

- Freeze a reference manifest for `ds_webui_20261229_14`. Partition independent source families into calibration and untouched assessment populations before creating transformations. Keep all related examples within one population.
- Include naturally occurring copies, independently sampled background pairs, near-threshold candidates and hard negatives drawn from shared frameworks, filler text, repeated navigation, sparse layouts and independent pages of the same category.
- Generate labelled variants covering metadata and encoding changes, HTML reformatting, wrapper changes, reordered attributes, partial insertion, paraphrase, translation, recompression, resizing, cropping, overlays, viewport reflow, recolouring and synthetic descendants. Include combined transformations and a disguised evaluation example with ancestry deliberately unavailable to the content detector.
- Include protected contrast pairs where spacing, typography, palette or accessibility differences carry the target label. Known derivation identifies ancestry, not necessarily interchangeability.
- Obtain independent blinded labels from two reviewers, adjudicate disagreements and retain uncertain cases. Record both copy relation and whether the overlap violates the intended partition or use policy.

**Comparisons:** Exact-only; existing family policy; MinHash; SimHash; current visual fingerprints; pHash/PDQ; embedding retrieval; and their candidate unions with and without corroboration. Evaluate exhaustive pair scoring on an independently selected manageable subset, plus known transformed positives regardless of retrieval, so that false negatives absent from every candidate list remain observable.

**Measurements:** For each provider, modality, transformation and final policy, publish TP, FP, TN and FN counts; precision, recall, false-positive rate and false-negative rate; candidate recall; abstention and missing-modality rates; reviewed pairs per thousand records; runtime and storage; largest family and cross-source distribution; and prohibited cross-partition matches. Report family-aware uncertainty intervals and correct enriched sampling for deployment prevalence. Do not infer production precision from a balanced challenge set.

**Proposed decision gates [INFERENCE], not measured requirements:**

- All known prohibited identity and ancestry fixtures must be blocked on every prohibited path; no confirmed prohibited overlap may remain unresolved at release.
- Require a one-sided 95% lower confidence bound ≥95% for discovery recall on the declared target population and ≥99.5% for automatic-merge precision, with no automatic merges of protected contrast pairs in the held-out challenge set. Publish subgroup results; do not authorize an unsupported modality or transformation class through an aggregate score.
- Select automatic-accept and review thresholds on calibration data only. Freeze providers, representations, index parameters, thresholds and policies before final assessment. Prefer the least expensive qualifying configuration; otherwise retain review-only handling and report the failed gate.

For scale planning, with zero false merges among $n$ independent accepted decisions, the one-sided exact 95% lower bound on precision is $0.05^{1/n}$. Reaching 99.5% requires at least 598 independent decisions. [INFERENCE] Thirty historical successes cannot establish that operating point, and correlated pairs from one site cannot substitute for independent families.

A negative outcome is actionable: omit providers with negligible additional recall, reject embeddings that predominantly retrieve independent designs, or restrict automatic exclusion to exact identity and trusted ancestry if visual false merges remain excessive.

## Plan changes

### H16 — Implement data quality and contamination controls (#124)

Add the following requirements:

> Partition source families before derivation. Preserve full artifact identity, versioned canonical identity and ancestry independently of approximate similarity. Carry protected-use restrictions through derivation and check generation, retrieval, annotation, tuning, selection and training paths. Require an available authorized protection registry for guarded operations; distinguish unavailable evidence from a verified negative.

> Retain inspectable candidate and decision evidence. Separate discovery, grouping, retention and prohibited-overlap handling. Preserve complete-linkage cohesion for corroborated weak matches, audit cross-partition pairs independently of cluster membership, and quarantine unresolved protected matches. Demonstrate a disguised evaluation example, including a content-only case without a usable ancestry link.

Acceptance evidence should distinguish known blocked overlaps, reviewed exceptions, unscorable inputs and residual unknowns. Retain H16’s existing coverage, imbalance and annotation-disagreement scope.

### H36 — Calibrate fingerprint and similarity thresholds (#141)

Add the following requirements:

> Maintain provenance-disjoint labelled calibration and assessment manifests for each enforced relation and modality. Compare existing and challenger providers across declared transformations and hard negatives. Measure candidate recall separately from verification, report full confusion counts and uncertainty, and distinguish discovery thresholds from enforcement thresholds.

> Bind every enforcement threshold to provider, representation, configuration, population, label-policy and assessment versions. Record invalidation conditions for changed providers, preprocessing and acquisition populations. Unsupported operating points remain review-only. Publish failed comparisons as well as qualifying settings.

[INFERENCE] Avoid a dependency cycle: H16 supplies the evidence interfaces, known-overlap controls and review-only discovery baseline; H36 evaluates them and authorizes approximate enforcement. The parent currently lists H16 after H07/H14 and H36 after H07/H16 (#109).

## Cross-workstream

- **R03 / R04:** Agree which representation changes carry labels and preserve synthetic source ancestry before transformation. Detection cannot recover every missing derivation edge.
- **R06:** Keep cryptographic artifact and experiment identity distinct from approximate similarity signatures. Changing a threshold invalidates decisions, not necessarily stored fingerprints.
- **R07 / R11:** Include retrieval, verification and review costs in provider comparisons. Automated judges must not supply both unchallenged reference labels and the detector under evaluation.
- **R12:** Authorize lookup, candidate disclosure and evidence access independently. [INFERENCE] A digest or embedding membership query can expose information even without returning the original artifact.
- **R13 / R14:** Challenge the proposed gates, the status of exact visible-text unions and the distinction between legitimate template reuse and prohibited copying.

## Limitations and replication status

**Historical evidence only:** The reported audits were not rerun. No new labelled transformation measurements, provider benchmarks, model downloads, training or calibration runs were performed. Repository observations refer exclusively to `dfd4595`; uncommitted changes to `src/ildivino/build.py`, `src/ildivino/holdout.py` and `scripts/independent_evaluation.py` were not assessed.

**Named follow-up — H36 labelled transformation assessment:** Run the specified experiment, publish manifests and independently reproducible confusion counts, and decide whether any approximate rule qualifies for enforcement.

**Named follow-up — H16 protected-path challenge:** Exercise missing registries, encoded copies, known descendants, partial copies and independently disguised evaluation examples through each prohibited path. Static inspection does not establish end-to-end coverage.

**Source limits:** The SHA standard landing page, several paper abstracts and selected primary-source sections were retrieved, not every full benchmark or normative specification. Charikar supports the mathematical construction used for the SimHash-style challenger, not a tested implementation choice. Provider licences and dependency suitability were not established; no adoption approval follows from the research shortlist.

## Acceptance criteria

| #148 criterion | Status | Basis |
|---|---|---|
| Algorithm choice, calibration method and documented blind spots. | **Met — research decision.** | Modality-specific baseline and challenger choices, separate decision policies, labelled assessment design, proposed gates and method-specific failure modes are documented. Numeric operating thresholds remain unapproved. |
| Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts. | **Met — inconclusive empirical result.** | Commit-pinned behaviour and historical measurements are distinguished from unrun experiments, with explicit limits and named follow-ups. |

The scope item **“Measure false positives and negatives on labelled transformations” is not empirically met**. No such current assessment was available or authorized to run. This note satisfies the issue’s allowance for an inconclusive research result; it does not satisfy H36’s implementation acceptance requirement for measured enforcement thresholds.

## Sources

All sources below were fetched in this research run, with coverage noted.

- R05 #148, parent #109, H16 #124, H36 #141 — fetched issue bodies or relevant parent excerpts; scope, dependencies, invariants and acceptance.
- `dfd4595:src/ildivino/{hashing,build,holdout}.py`, `dfd4595:tests/test_build.py`, `dfd4595:docs/audits/{family_precision,dataset_quality}.md` — fetched commit-pinned implementation, tests and measurements; line ranges cited above.
- [NIST FIPS 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) — fetched landing page; secure hash standard. [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) — fetched RFC text; canonical JSON.
- [Broder, 1997](https://www.cs.princeton.edu/courses/archive/spr05/cos598E/bib/broder97resemblance.pdf) and [Charikar, 2002](https://www.cs.princeton.edu/courses/archive/spr04/cos598B/bib/CharikarEstim.pdf) — fetched PDF extracts; resemblance, containment and random-hyperplane similarity.
- [datasketch MinHash LSH](https://ekzhu.com/datasketch/lsh.html) — fetched implementation documentation; banding and candidate probabilities. [FineWeb](https://arxiv.org/html/2406.17557v1) — fetched paper HTML; parameters and counterevidence to global deduplication.
- [Krawetz](https://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html), [McKeown and Buchanan](https://arxiv.org/html/2212.08035v1), [Meta PDQ](https://raw.githubusercontent.com/facebook/ThreatExchange/main/pdq/README.md) — fetched algorithm description, empirical paper HTML and reference README respectively; image-hash behaviour and candidate settings.
- [SemDeDup](https://arxiv.org/abs/2303.09540), [D4](https://arxiv.org/abs/2308.12284) — fetched abstracts; semantic redundancy and selection evidence.
- [Lee et al.](https://aclanthology.org/2022.acl-long.577/), [Kandpal et al.](https://arxiv.org/abs/2202.06539), [Yang et al.](https://arxiv.org/abs/2311.04850) — fetched publisher/arXiv abstracts; memorization, privacy and transformed contamination.

## Implications for Il-Divino

| Finding | Consuming work package | Status at `dfd4595` |
|---|---|---|
| Full artifact digests, visual/text evidence and complete-linkage family cohesion provide a reusable baseline. | H16 | **Implemented in the principal**, not established as a shared provider contract. |
| Holdout propagation and digest guards exist; mandatory protection across every learning path requires separate evidence. | H16 | **Partially implemented; end-to-end coverage not statically checkable.** |
| Known lineage and content-only disguised examples require independent challenges. | H16 | **Deferred** to protected-path verification. |
| Historical precision and family sizes cannot establish current detection characteristics. | H36 | **Deferred** to labelled assessment; empirical effectiveness not statically checkable. |
| Versioned provider comparisons and calibrated discovery versus enforcement decisions are required. | H36 | **Deferred**; no current threshold authorization established. |

## Deliberate non-claims

This note does not claim that `ds_webui_20261229_14` is contamination-free, that every historical visual candidate was a duplicate, that every exact visible-text match identifies the same design, or that reduced family size proves improved recall. It does not claim that PDQ, MinHash, SimHash or embeddings outperform the current implementation on UI data. It does not authorize automatic deletion, cross-principal fingerprint lookup or universal numerical thresholds.
