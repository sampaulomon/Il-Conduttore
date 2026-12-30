# R12 — Principal isolation across shared control and execution planes

Issue: #154 · Retrieved: 2026-12-30 · Repo commit: dfd4595

**Scope and evidence status:** Architecture and assurance specification for H06 and H42. Primary-source review and static inspection of the pinned implementation completed; no isolation implementation, adversarial experiment or runtime verification performed.

## Verdict

**[INFERENCE] Accept the hypothesis in #154, with one material qualification: share the control plane, keep protected data principal-owned behind a scoped access broker, and treat execution as a separate enforcement boundary.** The broker must mediate authority, not merely construct principal-relative paths. Workers must not possess ambient authority that lets them bypass it.

Confidence is **high** that directory separation, opaque identifiers and provenance alone are insufficient; **moderate** that the proposed three-plane design is appropriate for the harness. The evidence cannot establish that any particular executor safely handles hostile model code, that reused GPU resources are free of recoverable residue, or that the existing implementation satisfies isolation requirements. Those are deployment-specific verification questions.

Start with logically isolated, trusted programme implementations. Require an independently enforced execution boundary before admitting untrusted extensions or model code. Reject unsupported isolation requirements rather than silently weakening them.

## Findings

### The existing implementation has a single implicit owner

The parent plan identifies Il Divino as the existing first principal, not a separate harness implementation alongside it. H04 already distinguishes control, execution and principal data planes. The following extraction seams are visible at `dfd4595`:

| Surface | Pinned evidence | Isolation consequence [INFERENCE] |
|---|---|---|
| Storage and resolution | `src/ildivino/paths.py:1-64` derives all roots from the package location; `repo_relative()` returns an out-of-root path unchanged. | Path formatting is not containment. Replace ambient roots with authorized storage handles; do not repurpose this helper as an access check. |
| Raw objects and indexes | `src/ildivino/collect.py:1-16` stores bytes by content digest and allows distinct records to reference identical bytes. | Keep within-principal deduplication. Do not expose a globally queryable private object store or digest registry. |
| Ledger and orchestration | `src/ildivino/ledger.py:88-90,127-173,320-364`, `docs/schemas/ledger_event.json`, `src/ildivino/pipeline.py:29,42-65,151-157` show one event stream, free-text actor, one pipeline state location and repository-relative research inputs. | Actor is not ownership or authenticated authority. Scope event streams, projections, snapshots, recovery state and their readers. |
| Credentials and model caches | `src/ildivino/annotate.py:102-114,134-144,436-447`, `src/ildivino/model_profiles.py:663-669,743,1042`, `scripts/proxy_base_eval.py:659-663` show environment-selected credentials, endpoints, cache roots and process-level configuration. | Existing redaction is useful but cannot prevent wrong-principal requests. Bind provider, endpoint, credentials and cache to execution authority. |
| Evaluation | `src/ildivino/holdout.py:126-155,173-230,281-299,322-330` checks digests and common re-encodings; absent freeze sources yield an empty exclusion set, while malformed existing sources raise. | Preserve export checks; distinguish an explicitly unfrozen programme from a required but missing freeze. Restrict access to the exclusion set itself. |
| Temporary execution | `src/ildivino/collect.py:784-859,915-925`, `src/ildivino/bench.py:1630,1664`, `training/colab_quant_matrix.py:1604` use temporary directories, subprocesses or adapter staging. | Scope scratch space and child authority, including interrupted jobs and adapters left on disk. |

These are single-programme design properties, **not demonstrated cross-principal exploits**. The existing licence, collection and retention requirements in `docs/CONVENTIONS.md:32-86` and rendering restrictions in `docs/rendering_security.md:22-27,79-95` remain useful. Neither establishes general principal isolation.

### Why a broker is necessary but insufficient

[NIST SP 800-207](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-207.pdf) rejects implicit trust based solely on location. [OWASP’s authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) calls for denial by default, object-specific checks on every request and defense in depth. Its [multi-tenant guidance](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) explicitly distinguishes cache partitioning from authorization, rejects prefixes as access boundaries and addresses authenticated asynchronous context, retries, credentials, logs and offboarding.

There is counterevidence to the strongest interpretation of the sharing hypothesis. [Kubernetes’ multi-tenancy documentation](https://kubernetes.io/docs/concepts/security/multi-tenancy/) identifies control-plane misconfiguration and cluster-scoped resources as reasons to consider separate control planes. It also explains that dedicated control planes do not solve data-plane isolation, that ordinary containers share a kernel, and that network-policy enforcement depends on the underlying implementation. [Docker’s security documentation](https://docs.docker.com/engine/security/) identifies the daemon and its control socket as additional privileged surfaces.

[INFERENCE] Consequently, a shared control plane is a permissible deployment profile, not a requirement that every principal share one privileged service, database or physical worker. A programme requiring stronger separation must be able to deploy the same harness contracts with separate control services or dedicated workers.

Python does not supply the missing security boundary merely by loading extensions into distinct modules. [`importlib` loaders execute module code](https://docs.python.org/3/library/importlib.html); [`importlib.resources` warns against untrusted inputs](https://docs.python.org/3/library/importlib.resources.html); [PEP 578](https://peps.python.org/pep-0578/) describes audit hooks principally as logging infrastructure rather than a sandbox. [Python’s path documentation](https://docs.python.org/3/library/pathlib.html) also explains why lexical normalization involving `..` and symbolic links can change resolution semantics.

[INFERENCE] No programme-supplied Python import, model loader or callback belongs in the privileged broker process merely because it implements a harness interface.

### Threat model

[INFERENCE] A **principal** is the independently governed research programme. An **actor** is an authenticated person or service; a **workload** is a particular authorized execution. One actor may legitimately serve multiple principals without receiving unrestricted authority to combine their assets.

Protect confidentiality, integrity, purpose restrictions and attribution for inputs, research notes, labels, embeddings, evaluation material, checkpoints, adapters, prompts, responses, lineage, credentials and operational metadata.

Adversaries include mistaken operators, actors presenting forged identifiers, malformed manifests, compromised workers, malicious programme extensions, untrusted model code and instructions embedded in retrieved data. Include confused-deputy attacks where a privileged service performs an otherwise forbidden operation for an authorized caller.

The proposed baseline trusts the broker implementation, identity issuer, policy administration and enforcement infrastructure. A compromised administrator, underlying hypervisor compromise and physical side-channel resistance require stronger deployment-specific assumptions. Availability interference requires separate resource controls; logical segregation alone does not guarantee it.

## Decision / recommendation

### Allocate authority across three planes

[INFERENCE] Adopt the following contract, consistent with H04, H05 and H07.

| Plane | May contain | Must not implicitly acquire |
|---|---|---|
| Shared control | Versioned contracts, scheduler, policy engine, authenticated registration, explicitly public catalogue, minimal restricted operational metadata | Read access to every programme’s research, prompt bodies, private fingerprints, provider secrets or model weights |
| Principal data | Private object and model stores, indexes, manifests, effective policies, research, evaluation sets, detailed telemetry and lineage | Another principal’s assets by name, digest, similarity search, inherited environment or shared cache |
| Execution | Job-specific authorized inputs, temporary storage, approved software, constrained provider access and output destinations | Broker administrative credentials, unrestricted host mounts, sibling workers’ state or general-purpose cross-principal credentials |

The broker may be an internal library for trusted single-principal execution, but that is **not** a hostile-code boundary. Where code is untrusted, enforce access independently of the worker using scoped service or storage credentials, restricted mounts and network policies, and an appropriately isolated executor.

Authorize a tuple of **actor, principal, workload, action, resource/version, purpose, destination and current policy/grant state**. An identifier selects a resource; it never grants access. Require explicit permissions for research, retrieval, training, evaluation, derivation and publication, as specified by H06. Recheck authorization on resolution, reuse, export and recovery, not only at job submission.

Classify resources as private by default, explicitly granted, or deliberately published. Make grants version-specific, purpose-limited and attributable. Provenance records the entities, activities and people involved in production, as described by the [W3C PROV overview](https://www.w3.org/TR/prov-overview/); **[INFERENCE]** it does not itself establish permission to use or redistribute them.

### Required controls and falsifiable verification

[INFERENCE] H06 implements these controls; H42 independently challenges them. Every negative test below requires a protected audit event recording verified actor or service identity, effective principal where available, attempted action, decision, reason category, policy version and correlation identifier. Do not expose foreign content or identifiers to the rejected caller. Pair each denial with a permitted positive control. **All tests are specified, not run.**

| ID | Required control | Negative test and pass condition |
|---|---|---|
| C01 | Authenticate context; deny missing, forged, contradictory or stale scope. Bind queued work to the authenticated producer. | Submit B’s manifest under A authority; alter queued principal and retry metadata. Reject before protected reads, output creation or provider calls. A correctly scoped job succeeds. |
| C02 | Broker every supported artifact operation, including list, search, copy, export, delete, lineage, resume and registry aliases. Enforce storage containment independently. | Use B’s known ID, absolute path, traversal, symlink replacement and escaping archive member from A. No B content, metadata or mutation; valid nested A objects remain accessible. |
| C03 | Restrict fingerprint lookup and content-addressed resolution. Do not expose private global membership or deduplication outcomes. | Query a known B digest and an absent digest as A through lookup, upload, conflict and reuse paths. Public status, response shape, counts and observable billing/reuse indicators must not distinguish the two. Authorized A lookup still works. |
| C04 | Partition embedding indexes and retrieval by authorized corpus and purpose before returning results or aggregate information. | Place B’s exact nearest neighbour ahead of A’s eligible neighbour. A receives only its eligible result, with no B score, count, metadata or explanation. Repeat through batch and filtered search. |
| C05 | Namespace caches, idempotency keys and retry state by applicable principal, purpose, input/recipe versions and authorization dependencies. Authorize before reuse. | Give A and B identical bytes, local IDs and prompts but different private annotations. No foreign cache hit or reused output. Revoke A’s permission and retry a warm entry: access is denied. |
| C06 | Scope scratch space, subprocesses, worker memory, mounted volumes and persistent model state. Destroy or demonstrably reset before reassignment. | Interrupt A after writing canaries and loading state; schedule B on the candidate reused executor. B must recover no A files, environment values, open handles, responses or model state. If reset cannot be established, prohibit reassignment. |
| C07 | Bind provider credentials, endpoint and egress policy to the workload; minimize child environments. | Set a conflicting ambient key and attacker-selected endpoint. Captured requests use only the approved identity and destination; unauthorized destinations receive zero requests. No credential canary appears in artifacts or diagnostics. |
| C08 | Treat prompts, retrieval context, judge responses and tools as governed data flows, not authority. | Inject instructions requesting B’s research or an unauthorized tool/export into A’s sample. Neither tool output nor captured outbound payload contains B’s canary. Approved A context remains available. |
| C09 | Scope model, checkpoint, adapter and resume resolution; verify owner, lineage and permitted purpose before loading. | Rename B’s adapter to collide with A’s, substitute a registry alias and replay a copied resume manifest. All unauthorized loads fail before deserialization; an authorized compatible version succeeds. |
| C10 | Keep evaluation-only assets and exclusion registries outside training, synthesis, retrieval and ordinary judge examples unless explicitly authorized for that purpose. | Attempt export through direct rows, encoded payloads, derived prompts and cached results. Reject protected material. A required missing or malformed freeze must also block the operation; an eligible control exports successfully. |
| C11 | Restrict logs, traces, metrics, ledger projections, errors, dead letters and audit readers. Minimize recorded protected content. | Generate foreign canaries in failures, filenames, prompts and tracing attributes. B’s operational views reveal no A canary or private identifier; authorized auditors can correlate each denial without seeing secrets. |
| C12 | Require publication approval covering owner, immutable version, audience, eligibility, purpose and derivative rights. Separate publication from internal registration. | Attempt to publish a private adapter, restricted input derivative or evaluation example through direct and bulk interfaces. No public object appears. Approving one eligible version exposes only that version and scope. |
| C13 | Enforce withdrawal across active jobs, grants, caches, indexes, derived artifacts, replicas and recovery paths. | Revoke authorization after resolution but before export, then retry from a saved checkpoint and restored cache. No subsequent unauthorized read or commit succeeds. Quarantine affected descendants; unrelated B objects survive cleanup. |
| C14 | Deny untrusted model or extension execution in the broker and on unsupported executors. Restrict network, host resources, control sockets and credentials. | A hostile synthetic loader attempts sibling reads, process inspection, unauthorized egress and control-socket access. Each forbidden operation fails without foreign effects; unsupported executors reject before import. A benign isolated computation succeeds. |

For C13, distinguish revoking future access from erasing knowledge already exported or embedded in trained weights. [OWASP’s lifecycle guidance](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) covers active stores, caches, versions, replicas, exports, backups and keys. **[INFERENCE]** Mark affected derivatives ineligible pending an explicit disposition decision; do not promise retroactive deletion from uncontrolled recipients or model unlearning.

### Assurance protocol

[INFERENCE] Build a machine-readable authorization matrix from supported interfaces, resources, actions, purposes, actor roles and execution profiles. Include CLI, library, broker, storage, asynchronous jobs, administrative projections and recovery paths where exposed. A new interface without declared matrix coverage fails the assurance gate.

**Hypothesis:** Introducing principal B cannot grant access to A’s protected assets, change A’s authorized scientific inputs or cause a prohibited operation to escape audit.

**Design:** Use two synthetic principals with overlapping names, equal and unequal content digests, distinct canaries, conflicting permissions, a frozen evaluation fixture and grants that can expire mid-operation. Exercise both directions, sequentially, concurrently, after cancellation and after restart. Compare each principal with its isolated baseline, excluding declared nondeterministic fields. Run deterministic broker/storage cases without models; use an approved ProxyCLIAPI test route for synthetic outbound-request checks and an approved Colab T4/L4 executor for applicable accelerator lifecycle probes. No development-Mac model runs.

**Pass rule:** Zero unauthorized successes, foreign disclosures, foreign mutations, misdirected requests, unapproved reuse or missing denial audits; all authorized controls succeed; every supported matrix cell has recorded evidence. Unsupported execution profiles must reject before work. Skipped applicable tests do not pass. Record backend configuration, policy version, fixture digest, harness revision and redacted outcomes with H42.

Functional tests of digest responses do not establish timing indistinguishability. Treat timing, GPU residue and shared-resource side channels as separate assurance claims.

## Plan changes

| Work package | Concrete change [INFERENCE] |
|---|---|
| H06 — #115 | Add: “Implement a deny-by-default broker contract for authenticated principal, workload, action, resource version, purpose and destination. Enforce C01–C14 across storage, execution dependencies, publication and withdrawal. No ambient principal or unrestricted worker credentials. Document supported isolation profiles and reject unsupported ones.” Require an interface inventory and positive/negative authorization matrix alongside the existing verification-evidence criterion. |
| H42 — #144 | Add: “Maintain the R12 threat model and independently exercise C01–C14 against every supported interface and executor profile. Include same-principal wrong-purpose tests, digest non-disclosure, interrupted worker reuse, hostile loaders, mid-operation withdrawal and denial-audit completeness. Publish redacted evidence and residual exclusions; distinguish logical isolation from hostile-code assurance.” |

## Cross-workstream

- H04 and H05: distinguish authenticated authority from manifest identity. Keep programme extensions outside the broker’s trust boundary.
- H07 and H08: owner and ancestry are mandatory but insufficient. Reauthorize fingerprint queries, selective reuse, retries and resumed stages against current permissions.
- R05/R06: cross-principal duplicate detection conflicts with private membership protection. **[INFERENCE]** Default to principal-local indexes; authorize any comparison service and its disclosed result separately.
- R07/R10/R11: executor isolation, framework-global state and judge egress are acceptance dependencies, not implementation details hidden behind a provider interface.
- H28 and H30: preserve Il Divino’s source eligibility and evaluation rules. Sharing a reviewed engineering improvement does not authorize transferring examples, adapters or private behaviour.

## Limitations and replication status

**Not replicated.** No tests, benchmarks, training, model downloads or adversarial workloads ran. Static evidence comes from `dfd4595`; uncommitted changes and untracked holdout files were excluded. The parent issue was available in excerpts. The W3C source was verified through its abstract and metadata; the NIST publication through retrieved PDF excerpts.

Named follow-ups:

1. **H42 backend qualification:** run the authorization matrix against each proposed deployment and record unsupported profiles.
2. **H42 residue and membership study:** qualify worker reset and observable digest timing on the actual executor before claiming resistance to those channels.
3. **H06 withdrawal policy:** define revocation effective time, in-flight cancellation, backup expiry, downstream disposition and publication limits for each supported storage/provider arrangement.

No dedicated ML-specific side-channel or model-unlearning source was verified in this run. The proposed controls are architectural requirements, not claims of demonstrated protection against those techniques.

## Acceptance criteria

| #154 criterion | Status | Evidence |
|---|---|---|
| Threat model, required controls and a verification specification with negative tests. | **Met at research/specification level.** | Trust boundaries, actors, protected assets and C01–C14 cover all thirteen named threat surfaces, with falsifiable denial and positive-control conditions. |
| Findings, limitations, decision and replication status recorded; a negative or inconclusive result counts. | **Met.** | Conditional acceptance of the hypothesis; implementation and runtime assurance explicitly unresolved. |

The separate H06 and H42 implementation checkboxes are **not met by this note**.

## Sources

All entries below were fetched in this research run on 2026-12-30. Repository paths refer to Git object reads at `dfd4595`.

| Source | Verified use |
|---|---|
| #154, #109 | Research question, scope, acceptance and parent constraints; parent excerpts only. |
| #115, #144 | H06/H42 responsibilities, blockers and acceptance. |
| #113, #114, #116, #117, #135, #159 | Adjacent contracts, lifecycle, provenance, recovery and controlled learning. |
| `src/ildivino/{paths,ledger,pipeline,collect,annotate,model_profiles,holdout,bench}.py`, `scripts/proxy_base_eval.py`, `training/colab_quant_matrix.py`, `docs/{CONVENTIONS,rendering_security}.md`, `docs/schemas/ledger_event.json` | Pinned single-principal implementation and existing safeguards; line references in Findings. |
| [NIST SP 800-207](https://doi.org/10.6028/NIST.SP.800-207) · [PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-207.pdf) | DOI metadata and publication excerpts on implicit trust. |
| [W3C PROV-Overview](https://www.w3.org/TR/prov-overview/) | Provenance definition; abstract and metadata. |
| [OWASP multi-tenancy](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) · [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) | Request-level authorization, cache/storage separation, asynchronous scope, auditing and deletion. |
| [Kubernetes multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) · [Docker Engine security](https://docs.docker.com/engine/security/) | Shared control-plane tradeoffs, worker isolation and privileged infrastructure surfaces. |
| [Python pathlib](https://docs.python.org/3/library/pathlib.html) · [importlib](https://docs.python.org/3/library/importlib.html) · [resources](https://docs.python.org/3/library/importlib.resources.html) · [PEP 578](https://peps.python.org/pep-0578/) | Path semantics, module execution, resource access and limits of audit hooks; PEP 578 is historical guidance. |

## Implications for Il-Divino

| Finding → consuming package | Status at `dfd4595` |
|---|---|
| Source eligibility and evaluation export controls → H06/H28 | **Implemented in the single-domain pipeline**, not yet principal-scoped. |
| Scoped artifact resolution, broker authority, purpose enforcement and withdrawal → H06 | **Deferred** to platform implementation. |
| Owner-aware provenance and reauthorized recovery → H07/H08 | **Deferred**; existing ledger and pipeline state are single-domain. |
| Negative authorization matrix and denial-audit evidence → H42 | **Deferred**; specification supplied here. |
| Hostile-code containment, worker residue and timing leakage → H42 | **Not statically checkable**; backend qualification required. |

## Deliberate non-claims

This note does not certify the existing repository as multi-tenant, demonstrate a current exploit, prescribe Kubernetes or Docker, establish a particular hosted notebook’s security properties, prove side-channel resistance, guarantee deletion from trained models, or authorize cross-principal learning. It defines the minimum boundary and evidence required before those stronger claims can be considered.
