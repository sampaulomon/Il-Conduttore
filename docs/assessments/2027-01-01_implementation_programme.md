> **Provenance** — *Il-Divino & Il-Conduttore — Implementation Programme*, 1 January 2027.
>
> This is the point-in-time implementation programme produced before a source audit. Where it differs from the current repository, the repository code, tests, issues and the GitHub project board are authoritative. The Il-Conduttore programme index is [`docs/MASTER_PLAN.md`](../MASTER_PLAN.md); per-item issue numbers are in [`docs/roadmap/programme_issue_map.md`](../roadmap/programme_issue_map.md).
>
> The original text is preserved verbatim below, including its drafting-session preamble.

---

I can draft the implementation plan, but I cannot dispatch $$MDL1$$ or write to GitHub from this session. The agent execution and repository tools are unavailable. **Neither repository nor GitHub Projects has been modified.**

{{I have prepared the implementation plan and an agent handoff below.|I have prepared the implementation plan and an agent handoff below, structured so that the agent can publish the assessment, create individually trackable GitHub issues, populate GitHub Projects, establish dependencies, and identify precisely where human intervention is required.}}

# Il-Divino & Il-Conduttore — Implementation Programme

**Programme:** Research to Production  
**Target:** First independently evaluated, privately deployable release  
**Repositories:**

- `Il-Divino`
- `Il-Conduttore`

**Planning status:** Proposed — pending repository audit  
**Release strategy:** Evidence-gated progression  
**Delivery model:** Parallel development with explicit dependency gates

---

# 1. Programme objectives

{{The programme has four measurable outcomes.|The programme has four measurable outcomes, each of which must be independently demonstrable before the combined system can be considered production-qualified.}}

1. **{{Trustworthy training data.|Trustworthy training data with reproducible acquisition, verified usage permissions, deterministic processing, independent evaluation, and demonstrated split integrity.}}**
2. **{{A demonstrably improved model.|A demonstrably improved model that outperforms its original baseline on a frozen, independently evaluated collection of web-interface generation tasks.}}**
3. **{{A reliable agent harness.|A reliable agent harness that executes tasks safely, predictably, economically, and independently of any particular model or principal.}}**
4. **{{A deployable integrated product.|A deployable integrated product that generates, renders, verifies, and delivers working web interfaces through an authenticated, observable, and recoverable service.}}**

## 1.1 Definition of done

The programme is complete when an authorized user can submit a previously unseen design brief and receive:

- Working, responsive source code.
- An isolated interface preview.
- Functional and accessibility verification.
- Explicitly reported limitations.
- A reproducible execution record.
- Resource and cost accounting.
- A result produced by an approved model and harness release.

The system must additionally demonstrate that it can reject unauthorized operations, recover from failures, and roll back to a known-good release.

---

# 2. GitHub organisation and project structure

## 2.1 Recommended project

Create one **private, cross-repository GitHub Project**:

**Il-Divino × Il-Conduttore — Research to Production**

{{Use one programme board with two repository backlogs.|Use one programme board with two repository backlogs so that cross-repository dependencies remain visible without duplicating issues or creating two independent sources of programme status.}}

Individual issues should reside in the repository responsible for implementing the work.

### Repository ownership

| Prefix | Repository | Responsibility |
|---|---|---|
| `DIV` | Il-Divino | Research, data, models, training and evaluation |
| `CON` | Il-Conduttore | Harness, orchestration, security and execution |
| `INT` | Il-Conduttore | Private integration and deployment |
| `GOV` | Il-Conduttore | Cross-project governance and release decisions |

Public-facing Il-Divino issues must remain independently understandable and actionable without access to the private repository.

:::warning Repository confidentiality
The complete combined assessment should live in the private repository. Publish a standalone Il-Divino assessment in the public repository, excluding private harness internals, unpublished security findings, credentials, infrastructure details and confidential operational information.
:::

## 2.2 Documentation destinations

These are proposed paths, subject to reconciliation with existing documentation conventions.

:::tree Il-Divino
- docs/
  - assessments/
    - technical_assessment_2027-01.md
  - roadmap/
    - research_to_production.md
    - release_criteria.md
    - evaluation_plan.md
    - dataset_quality_plan.md
:::

:::tree Il-Conduttore
- docs/
  - assessments/
    - technical_assessment_2027-01.md
    - integrated_system_assessment_2027-01.md
  - roadmap/
    - research_to_production.md
    - programme_dependencies.md
    - release_criteria.md
    - deployment_plan.md
    - security_qualification.md
:::

{{Keep operational tracking in GitHub Projects.|Keep operational tracking in GitHub Projects, while repository documentation records architecture, decisions, acceptance criteria and release procedures rather than maintaining a second manually synchronized backlog.}}

## 2.3 GitHub Project fields

| Field | Type | Values |
|---|---|---|
| Programme ID | Text | Stable identifier, e.g. `DIV-201` |
| Status | Single select | Intake, Ready, In progress, Human blocked, Dependency blocked, Review, Verification, Done, Deferred |
| Phase | Single select | P1–P6 |
| Workstream | Single select | Governance, Data, Research, Evaluation, Training, Harness, Security, Integration, Infrastructure, Operations |
| Priority | Single select | P0, P1, P2, P3 |
| Execution | Single select | Agent, Human, Hybrid |
| Human dependency | Text | Human decision identifier or None |
| Human status | Single select | Not required, Required, Requested, Approved, Rejected |
| Risk | Single select | Critical, High, Moderate, Low |
| Evidence | Text | Link to test report, artifact or decision |
| Release gate | Single select | G1–G6 |
| Effort | Single select | XS, S, M, L, XL |
| Target iteration | Iteration | Programme iteration |
| Owner | Assignees | Responsible individual or authorized account |
| Target date | Date | Agreed delivery date |

Use native GitHub issue dependency relationships for blocking relationships wherever supported.

Avoid maintaining dependency identifiers exclusively in free-text project fields.

## 2.4 Recommended project views

| View | Purpose |
|---|---|
| Programme overview | All work grouped by phase |
| Current iteration | Active and immediately actionable work |
| Human inbox | Items requiring decisions, credentials or manual action |
| Critical path | P0 work and unresolved predecessors |
| Il-Divino | Public model-development backlog |
| Il-Conduttore | Private harness backlog |
| Security qualification | Security and isolation findings |
| Research and evaluation | Data, benchmarking and model experiments |
| Deployment readiness | Infrastructure and operational acceptance |
| Release gates | Evidence and approval status |
| Deferred work | Explicitly postponed improvements |

**Recommendation:** Make the Human inbox and Critical path the primary management views.

---

# 3. Human dependency register

{{Human dependencies should be explicit issues, not comments buried in implementation tasks.|Human dependencies should be explicit issues, not comments buried in implementation tasks, so that agents can continue independent work while genuinely blocked activities are routed to the appropriate decision-maker.}}

The following register defines the human actions referenced throughout the programme.

| ID | Human responsibility | Required outcome | Accountable role |
|---|---|---|---|
| H01 | Approve repository and project access | Appropriate write permissions and project ownership | Repository owner |
| H02 | Confirm product scope | Approved initial product and success criteria | Product owner |
| H03 | Approve compute policy | Unambiguous permitted execution environments | Technical owner |
| H04 | Approve data licensing | Accepted source and usage policy | Owner/legal reviewer |
| H05 | Configure judge access | Approved credentials and usage budget | Infrastructure owner |
| H06 | Recruit design reviewers | Independent reviewers available | Product owner |
| H07 | Approve evaluation protocol | Frozen benchmark and promotion criteria | Research owner |
| H08 | Provision Colab compute | Authorized remote GPU environment | Compute owner |
| H09 | Authorize training expenditure | Explicit training budget and limits | Budget owner |
| H10 | Approve model licensing | Distribution and serving rights established | Owner/legal reviewer |
| H11 | Select inference infrastructure | Approved serving provider and architecture | Technical owner |
| H12 | Provide deployment credentials | Scoped infrastructure access | Infrastructure owner |
| H13 | Approve security boundaries | Accepted permissions and threat model | Security owner |
| H14 | Review model quality | Independent human evaluation completed | Design reviewers |
| H15 | Approve model promotion | Candidate accepted or rejected | Research owner |
| H16 | Configure deployment domain | DNS, TLS and environment ownership | Infrastructure owner |
| H17 | Approve privacy and retention | Accepted handling of user data | Product/privacy owner |
| H18 | Approve private-beta access | Named users and permitted scope | Product owner |
| H19 | Perform external security review | Independent security assessment | Security reviewer |
| H20 | Authorize production release | Explicit go/no-go decision | Product owner |
| H21 | Approve incident procedures | Named responders and escalation process | Operations owner |
| H22 | Approve operating economics | Cost ceiling and service objectives | Budget owner |
| H23 | Approve public documentation | Confirm public/private disclosure boundary | Repository owner |
| H24 | Approve research exceptions | Recorded decision on disputed or deferred findings | Research owner |

### Dependency semantics

| Marker | Meaning |
|---|---|
| `—` | No anticipated human dependency beyond normal review |
| `Hxx` | Human action required before the relevant operation or acceptance |
| Multiple IDs | All applicable decisions are required |
| `Gx` | Previous release gate must pass |
| Issue ID | Specified issue must be completed |

**No human dependency means autonomous implementation is permitted within the agent's existing authority. It does not grant additional permissions.**

Human dependencies should be raised as soon as they become known, not when the engineering work reaches the final blocked step.

---

# 4. Programme architecture and critical path

```mermaid
flowchart TD
    A[Phase 1: Engineering baseline] --> B[Phase 2: Dataset integrity]
    A --> C[Phase 3: Evaluation preparation]
    A --> D[Phase 4: Harness qualification]
    A --> E[Serving and infrastructure decisions]

    B --> F[Approved training dataset]
    C --> G[Frozen benchmark]
    F --> H[Remote training qualification]
    G --> I[Model baseline]
    H --> J[Controlled fine-tuning]
    I --> J
    J --> K[Model promotion decision]

    D --> L[Qualified harness]
    K --> M[Phase 5: Integrated deployment]
    L --> M
    E --> M

    M --> N[Private beta]
    N --> O[Phase 6: Production qualification]
    O --> P{Release decision}
    P -->|Approved| Q[Production]
    P -->|Rejected| R[Corrective work]
```

{{Phases are evidence gates, not sequential work queues.|Phases are evidence gates, not sequential work queues. Benchmark preparation, harness qualification, infrastructure investigation and dataset auditing should proceed concurrently wherever their actual dependencies permit.}}

---

# 5. Phase 1 — Establish engineering truth

**Milestone:** M1 — Verified Engineering Baseline  
**Release gate:** G1  
**Primary objective:** Replace architectural assumptions with observed implementation evidence.

## 5.1 Governance and repository assessment

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| GOV-101 | Establish cross-repository programme board | Project, fields, views and permissions configured | — | H01 |
| GOV-102 | Publish technical assessments | Reviewed documentation in both repositories | GOV-101 | H23 |
| GOV-103 | Inventory existing roadmap and issues | Existing work mapped to programme IDs without duplicates | GOV-101 | — |
| GOV-104 | Define initial product scope | Written first-release capabilities and exclusions | — | H02 |
| GOV-105 | Resolve compute-provider policy | Single authoritative allowlist covering training, evaluation and serving | — | H03 |
| GOV-106 | Define release gate ownership | Named decision-makers and evidence requirements | GOV-104 | H02 |
| GOV-107 | Establish experiment evidence policy | Compliant evidence criteria and quarantine rules documented | GOV-105 | — |
| GOV-108 | Establish public/private disclosure policy | Approved publication and cross-linking rules | — | H23 |
| GOV-109 | Create programme risk register | Risks assigned owners, mitigation and closure evidence | GOV-103 | — |
| GOV-110 | Define change and release approval process | Documented approval boundaries and release responsibilities | GOV-106 | H02 |

## 5.2 Il-Divino baseline

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-101 | Map implemented pipeline components | Source-backed architecture and command inventory | — | — |
| DIV-102 | Establish static and unit-test baseline | Recorded lint and test outcomes, including skipped checks | DIV-101 | — |
| DIV-103 | Audit ledger integrity implementation | Verification results and failure-mode coverage | DIV-101 | — |
| DIV-104 | Inventory existing datasets and exports | Dataset versions, hashes, counts and provenance coverage | DIV-101 | — |
| DIV-105 | Audit existing experiment evidence | Every experiment classified by compliance and reproducibility | GOV-107 | — |
| DIV-106 | Audit research-to-training mappings | Coverage report and unresolved findings inventory | DIV-101 | — |
| DIV-107 | Audit model and training dependencies | Compatibility matrix and known conflicts | DIV-101 | — |
| DIV-108 | Audit evaluation infrastructure | Existing metrics, prompts, baselines and evidence mapped | DIV-101 | — |
| DIV-109 | Verify public-only installation boundary | Public workflow can be understood without private dependencies | DIV-101 | — |
| DIV-110 | Identify CI and packaging gaps | Supported checks, missing checks and release artifacts documented | DIV-102 | — |

## 5.3 Il-Conduttore baseline

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| CON-101 | Map harness architecture | Source-backed component and dependency inventory | — | — |
| CON-102 | Establish harness test baseline | Recorded test outcomes and skipped coverage | CON-101 | — |
| CON-103 | Inventory principal contracts | All active manifests and contract versions mapped | CON-101 | — |
| CON-104 | Audit migration adapters | Compatibility matrix and unsupported legacy paths | CON-103 | — |
| CON-105 | Audit authorization enforcement | Every tool execution path and authority boundary identified | CON-101 | — |
| CON-106 | Audit execution lifecycle | State transitions, cancellation and recovery behavior documented | CON-101 | — |
| CON-107 | Audit persistence and event handling | Durability, isolation and replay characteristics recorded | CON-101 | — |
| CON-108 | Audit model-provider integration | Supported providers, capabilities and authentication boundaries | CON-101 | — |
| CON-109 | Audit runtime observability | Existing events, metrics and diagnostic capabilities catalogued | CON-101 | — |
| CON-110 | Audit deployment readiness | Packaging, configuration and infrastructure gaps identified | CON-102 | — |

### Implementation requirements

The baseline audit must explicitly distinguish:

- Implemented and verified.
- Implemented but unverified.
- Partially implemented.
- Documented but not implemented.
- Missing.
- Obsolete.
- Blocked by external dependencies.

Existing functionality must not be unnecessarily rebuilt simply because it appears in this proposed plan.

### G1 — Engineering baseline acceptance

- [ ] Both repositories inspected independently.
- [ ] Existing verification results recorded.
- [ ] Outstanding defects mapped to issues.
- [ ] Compute policy reconciled.
- [ ] Experimental evidence classified.
- [ ] Public/private boundary approved.
- [ ] Initial release objective agreed.
- [ ] Existing work reconciled against the new backlog.

**Gate owner:** Technical owner  
**Human dependencies:** H01, H02, H03, H23

---

# 6. Phase 2 — Prove dataset integrity

**Milestone:** M2 — Trusted Training Dataset  
**Release gate:** G2  
**Primary objective:** Establish a reproducible, legally supportable and experimentally trustworthy dataset.

## 6.1 Provenance and licensing

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-201 | Define record-level provenance contract | Required source, revision, retrieval and hash fields validated | DIV-104 | — |
| DIV-202 | Establish source-license allowlist | Approved usage categories and exclusion rules | DIV-201 | H04 |
| DIV-203 | Enforce unknown-license exclusion | Unknown and incompatible records rejected deterministically | DIV-202 | — |
| DIV-204 | Inventory embedded asset rights | Fonts, images, icons and external dependencies classified | DIV-201 | H04 |
| DIV-205 | Implement provenance completeness checks | Missing mandatory provenance prevents admission | DIV-201 | — |
| DIV-206 | Establish source revocation workflow | Affected dataset versions and descendants identifiable | DIV-205 | — |
| DIV-207 | Detect sensitive training content | Defined exclusions for credentials, personal data and private content | DIV-201 | H17 |
| DIV-208 | Produce dataset licensing report | Accepted, rejected and unresolved records summarized | DIV-203–207 | H04 |

## 6.2 Deduplication and split integrity

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-209 | Implement exact-content deduplication | Identical records grouped consistently | DIV-104 | — |
| DIV-210 | Implement normalized HTML similarity | Incidental changes do not defeat duplicate detection | DIV-209 | — |
| DIV-211 | Detect shared template structures | Structurally related pages grouped into families | DIV-210 | — |
| DIV-212 | Measure screenshot similarity | Visual near-duplicate candidates identified and reviewed | DIV-216 | — |
| DIV-213 | Construct source-family split policy | Related records assigned to the same split | DIV-211, DIV-212 | — |
| DIV-214 | Audit benchmark contamination | Confirmed training/evaluation overlaps excluded | DIV-213, DIV-304 | — |
| DIV-215 | Publish split integrity report | Overlap counts, similarity thresholds and manual exceptions recorded | DIV-214 | H07 |

## 6.3 Rendering determinism and isolation

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-216 | Pin rendering environment | Browser, viewport, fonts, locale and capture settings recorded | DIV-101 | — |
| DIV-217 | Control rendering readiness | Stable capture behavior for fonts, assets and dynamic content | DIV-216 | — |
| DIV-218 | Classify rendering failures | Blank pages, crashes, timeouts and asset failures distinguished | DIV-216 | — |
| DIV-219 | Establish isolated rendering policy | Approved worker privileges and network restrictions | DIV-101 | H13 |
| DIV-220 | Enforce renderer network restrictions | Unauthorized local and external destinations blocked | DIV-219 | — |
| DIV-221 | Enforce resource limits | Hostile pages cannot indefinitely consume worker resources | DIV-219 | — |
| DIV-222 | Verify rendering reproducibility | Repeated approved fixtures meet documented consistency tolerances | DIV-217 | — |
| DIV-223 | Test hostile HTML handling | Isolation and cleanup evidence for malicious fixtures | DIV-220, DIV-221 | — |

## 6.4 Research, signals and annotation

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-224 | Validate research-map completeness | Every applicable note represented exactly once | DIV-106 | — |
| DIV-225 | Define signal applicability metadata | Signal rationale, exceptions and applicable domains documented | DIV-224 | — |
| DIV-226 | Add signal boundary regression coverage | Threshold and exception cases produce expected results | DIV-225 | — |
| DIV-227 | Establish rubric version compatibility | Changed evaluation semantics invalidate incompatible annotations | DIV-106 | — |
| DIV-228 | Harden judge input handling | Embedded page instructions cannot override evaluation policy | DIV-108 | — |
| DIV-229 | Validate structured judge responses | Malformed and inconsistent judgments rejected explicitly | DIV-228 | — |
| DIV-230 | Track annotation lineage | Judge, rubric, prompt and artifact revisions preserved | DIV-227 | — |
| DIV-231 | Verify fail-closed annotation mode | Required annotation builds fail when coverage is unavailable | DIV-229, DIV-230 | — |
| DIV-232 | Calibrate design signals with humans | Agreement, disagreement and unsupported heuristics reported | DIV-306, DIV-225 | H06, H14 |
| DIV-233 | Resolve disputed research findings | Each unresolved finding implemented, deferred or excluded with rationale | DIV-224 | H24 |

## 6.5 Dataset construction and export

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-234 | Validate deterministic dataset builds | Identical semantic inputs produce equivalent versioned outputs | DIV-104 | — |
| DIV-235 | Validate training record schemas | Invalid records cannot enter structured exports | DIV-234 | — |
| DIV-236 | Measure token and context suitability | Truncation risks and unsupported record lengths quantified | DIV-235 | — |
| DIV-237 | Ensure atomic dataset publication | Interrupted builds cannot appear complete | DIV-234 | — |
| DIV-238 | Generate dataset diversity report | Category, style, source-family and viewport distributions available | DIV-213 | — |
| DIV-239 | Execute approved research-to-data rebuild | Canonical pipeline produces traceable dataset and exports | DIV-208, DIV-215, DIV-223, DIV-231, DIV-233, DIV-237 | H05 |
| DIV-240 | Publish approved dataset candidate | Quality report, metadata, hashes and ledger evidence retained | DIV-236, DIV-238, DIV-239 | H04 |

### Required dataset quality report

The release artifact must include:

| Category | Required measurement |
|---|---|
| Acquisition | Total collected and rejected records |
| Licensing | Accepted, denied and unresolved records |
| Provenance | Mandatory field coverage |
| Rendering | Successful and failed render classifications |
| Diversity | Source-family and design-category distribution |
| Duplication | Exact, structural and visual duplication |
| Leakage | Cross-split and benchmark contamination |
| Annotation | Current, deferred and invalid judgments |
| Tokenization | Length distribution and truncation |
| Reproducibility | Research, rubric and output hashes |
| Export | Record counts and schema validity |

:::important Research freshness
Any completion of applicable training-data research must trigger the documented research-to-data refinement workflow. This programme does not authorize training on an outdated dataset. Harness-only platform research remains outside that trigger.
:::

### G2 — Dataset acceptance

- [ ] Required provenance fields are complete.
- [ ] Training use is approved for admitted records.
- [ ] Unknown or prohibited licenses are excluded.
- [ ] Confirmed benchmark leakage is zero.
- [ ] Rendering isolation passes hostile-input tests.
- [ ] Rendering configuration is reproducible.
- [ ] Required annotation coverage is complete.
- [ ] Dataset exports are schema-valid.
- [ ] Research snapshot is current.
- [ ] Ledger integrity is verified.
- [ ] Dataset report is approved.

**Gate owner:** Research owner  
**Human dependencies:** H04, H05, H07, H13, H17, H24

---

# 7. Phase 3 — Prove model and training viability

**Milestone:** M3 — Qualified Model Candidate  
**Release gate:** G3  
**Primary objective:** Establish whether fine-tuning produces meaningful improvements.

## 7.1 Benchmark construction

Benchmark preparation can begin immediately after the existing evaluation implementation is understood.

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-301 | Define benchmark capabilities | Required task families and product behaviors documented | GOV-104 | H02 |
| DIV-302 | Define independent scoring dimensions | Visual, functional, responsive and accessibility dimensions separated | DIV-301 | H07 |
| DIV-303 | Author held-out evaluation prompts | Diverse prompts with explicit observable requirements | DIV-301 | — |
| DIV-304 | Freeze benchmark candidate | Immutable prompts, task identifiers and source provenance | DIV-303 | H07 |
| DIV-305 | Define blind evaluation protocol | Randomization, tie handling and identity concealment specified | DIV-302 | H07 |
| DIV-306 | Assemble human calibration panel | Reviewers and calibration examples available | DIV-305 | H06 |
| DIV-307 | Implement functional evaluation | Generated interfaces tested against task-specific requirements | DIV-303 | — |
| DIV-308 | Implement responsive evaluation | Required viewport behavior and overflow failures measured | DIV-303 | — |
| DIV-309 | Implement accessibility evaluation | Critical requirements checked and independently reviewable | DIV-303 | — |
| DIV-310 | Implement paired statistical analysis | Preference, uncertainty and task-level comparisons reported | DIV-305 | — |
| DIV-311 | Establish model memorization checks | Candidate output similarity to training records reported | DIV-213 | — |
| DIV-312 | Publish benchmark protocol | Frozen procedures, exclusions and scoring definitions retained | DIV-304, DIV-307–311 | H07 |

### Initial benchmark composition

| Task family | Proposed prompts |
|---|---:|
| Marketing and landing pages | 20 |
| Administrative dashboards | 20 |
| Forms and transactional flows | 15 |
| Data-heavy interfaces | 15 |
| Mobile-first applications | 15 |
| Editorial layouts | 10 |
| E-commerce | 15 |
| Existing-brand constraints | 10 |
| Accessibility-sensitive tasks | 10 |
| Interface modification | 10 |
| Adversarial and unusual requirements | 10 |
| **Total** | **150** |

This is an initial proposed benchmark. The necessary sample size should ultimately be determined by the improvement the project needs to detect.

## 7.2 Training environment qualification

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-313 | Define supported training environment | Approved GPU, runtime and dependency requirements | GOV-105 | H03 |
| DIV-314 | Resolve Unsloth dependency compatibility | Supported dependency combination or explicitly qualified exception | DIV-107, DIV-313 | — |
| DIV-315 | Validate generated text training drivers | Correct model, dataset and training configuration exported | DIV-314 | — |
| DIV-316 | Validate generated vision training drivers | Correct multimodal configuration and preprocessing exported | DIV-314 | — |
| DIV-317 | Verify tokenizer and chat templates | Intended model formatting and supervised labels established | DIV-236 | — |
| DIV-318 | Validate training data masking | Assistant targets and ignored tokens independently inspected | DIV-317 | — |
| DIV-319 | Provision remote training environment | Approved GPU available with recorded environment | DIV-313 | H08 |
| DIV-320 | Execute remote lifecycle smoke test | Load, forward, backward, optimizer and save succeed | G2, DIV-315, DIV-318, DIV-319 | H09 |
| DIV-321 | Verify clean checkpoint reload | Saved candidate reloads in fresh authorized environment | DIV-320 | H08 |
| DIV-322 | Publish remote compatibility evidence | Hardware, revisions, package versions and outcomes documented | DIV-321 | — |

## 7.3 Model baselines and experiments

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-323 | Establish approved external baseline | Frozen evaluation outputs from approved generation route | DIV-312, GOV-105 | H05 |
| DIV-324 | Establish original-model baseline | Untuned model evaluated under authorized conditions | DIV-312, DIV-319 | H08, H09 |
| DIV-325 | Establish improved prompting baseline | Controlled prompt-only comparison recorded | DIV-324 | H09 |
| DIV-326 | Register controlled fine-tuning experiment | Hypothesis, configuration and promotion criteria frozen | G2, DIV-322, DIV-324 | H07 |
| DIV-327 | Execute first controlled SFT run | Compliant artifact and complete experiment metadata generated | DIV-326 | H08, H09 |
| DIV-328 | Validate trained artifact integrity | Checkpoint, tokenizer and revision consistency verified | DIV-327 | — |
| DIV-329 | Evaluate candidate on frozen benchmark | Identical evaluation conditions and complete output retention | DIV-328, DIV-312 | H08, H09 |
| DIV-330 | Conduct blind human comparison | Independent judgments collected against original baseline | DIV-329 | H14 |
| DIV-331 | Analyze improvement and regression | Paired metrics, uncertainty and failure analysis published | DIV-330 | — |
| DIV-332 | Publish model card and limitations | Intended use, evaluation, provenance and limitations documented | DIV-331 | H10 |
| DIV-333 | Decide model promotion | Explicit promote, reject or investigate decision retained | DIV-332 | H15 |

## 7.4 Subsequent controlled experiments

These are separate, conditional issues. They must not be bundled into the first experiment.

| ID | Experiment | Question | Human |
|---|---|---|---|
| DIV-334 | Dataset volume comparison | Does additional data improve generation? | H09 |
| DIV-335 | Quality-filtering ablation | Does quality-based selection improve results? | H09 |
| DIV-336 | Signal contribution ablation | Which research-driven signals produce measurable improvement? | H09 |
| DIV-337 | Training hyperparameter comparison | Can training efficiency improve without quality loss? | H09 |
| DIV-338 | Vision-assisted training comparison | Does visual input materially improve target capabilities? | H08, H09 |
| DIV-339 | Larger-model comparison | Is additional scale economically justified? | H08, H09 |
| DIV-340 | Approved quantization comparison | Does the served representation preserve quality? | H03, H09 |

Each experiment requires a preregistered hypothesis, controlled variable, dataset version, baseline, permitted execution environment, budget and promotion criterion.

A failed hypothesis is a valid experiment result.

## 7.5 Proposed model promotion thresholds

These require human approval before the benchmark is frozen.

| Metric | Proposed minimum |
|---|---:|
| Valid renderable output | 98% |
| Critical interaction correctness | 95% |
| Explicit prompt-requirement satisfaction | 90% |
| Severe responsive-layout failures | ≤5% |
| Critical accessibility failures on designated cases | 0 |
| Confirmed training/test contamination | 0 |
| Human preference against original baseline | 60% |
| Preference confidence interval lower bound | >50% |
| Unapproved external dependencies | 0 |
| Compliant experiment evidence | 100% |

A model should not pass based on a composite score that conceals a critical functional or security regression.

### G3 — Model qualification

- [ ] Frozen benchmark and scoring protocol approved.
- [ ] Original-model baseline available.
- [ ] Training environment supports the complete lifecycle.
- [ ] Training evidence complies with compute policy.
- [ ] Candidate artifact reloads independently.
- [ ] Human evaluation complete.
- [ ] Improvement demonstrated against the original model.
- [ ] Material regressions resolved or explicitly rejected.
- [ ] Distribution and serving rights confirmed.
- [ ] Model promotion decision recorded.

**Gate owner:** Research owner  
**Human dependencies:** H03, H05–H10, H14, H15

---

# 8. Phase 4 — Qualify Il-Conduttore

**Milestone:** M4 — Qualified Agent Runtime  
**Release gate:** G4  
**Primary objective:** Establish that the harness can execute reliably and safely without depending on model quality.

## 8.1 Principal contracts and portability

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| CON-401 | Formalize principal manifest requirements | Required capabilities, resources and policies validated | CON-103 | — |
| CON-402 | Enforce manifest version compatibility | Unsupported versions rejected before execution | CON-401 | — |
| CON-403 | Validate model capabilities | Unsupported modalities and features fail explicitly | CON-401 | — |
| CON-404 | Verify migration adapter semantics | Historical manifests retain intended behavior | CON-104, CON-402 | — |
| CON-405 | Prevent migration permission escalation | Migration cannot expand authority implicitly | CON-404 | — |
| CON-406 | Establish principal isolation guarantees | Session data and capabilities cannot cross principals | CON-401 | — |
| CON-407 | Qualify non-design principal | Independent domain executes without core runtime modification | CON-401 | — |
| CON-408 | Publish supported contract matrix | Supported principal and runtime versions documented | CON-402–407 | — |

## 8.2 Execution lifecycle

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| CON-409 | Formalize execution state transitions | Valid and invalid state transitions covered | CON-106 | — |
| CON-410 | Enforce terminal-state invariants | Completed or cancelled sessions cannot resume silently | CON-409 | — |
| CON-411 | Implement propagation of cancellation | Active and pending operations receive cancellation correctly | CON-409 | — |
| CON-412 | Handle cancellation races | Concurrent completion and cancellation resolve consistently | CON-411 | — |
| CON-413 | Enforce task time limits | Timed-out sessions terminate with explicit outcomes | CON-409 | — |
| CON-414 | Enforce token budgets | Model execution cannot exceed configured allowance unnoticed | CON-409 | — |
| CON-415 | Enforce financial budgets | Cost-controlled operations fail closed at defined limits | CON-409 | H22 |
| CON-416 | Detect repeated execution loops | Unproductive repeated actions terminate predictably | CON-409 | — |
| CON-417 | Require verified task completion | Failed acceptance criteria cannot become successful status | CON-409 | — |
| CON-418 | Qualify lifecycle under concurrency | Concurrent tasks preserve independent lifecycle and budgets | CON-410–417 | — |

## 8.3 Tool execution and security

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| CON-419 | Establish harness threat model | Assets, attack surfaces and trust boundaries approved | CON-105 | H13 |
| CON-420 | Centralize capability authorization | Tool execution cannot bypass authorization | CON-419 | — |
| CON-421 | Validate tool arguments independently | Invalid or excessive operations rejected | CON-420 | — |
| CON-422 | Enforce filesystem boundaries | Traversal, symlink escape and unauthorized mutation denied | CON-420 | — |
| CON-423 | Enforce network capabilities | Unauthorized destinations and redirect escapes blocked | CON-420 | — |
| CON-424 | Protect runtime credentials | Secrets absent from ordinary model context and logs | CON-420 | — |
| CON-425 | Scope human approval tokens | Approvals bind to exact operations and cannot be replayed | CON-420 | H13 |
| CON-426 | Preserve instruction authority | Retrieved content cannot grant capabilities or override policy | CON-420 | — |
| CON-427 | Isolate execution workspaces | Cross-session access tested and prevented | CON-422 | — |
| CON-428 | Establish generated-code sandbox | Generated code cannot access control-plane resources | CON-419 | H13 |
| CON-429 | Exercise adversarial tool scenarios | Malicious operation test suite passes | CON-421–428 | — |
| CON-430 | Conduct independent security review | Findings classified, remediated and retested | CON-429 | H19 |

## 8.4 Recovery and persistence

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| CON-431 | Classify operation retry safety | Read-only, idempotent and consequential operations distinguished | CON-106 | — |
| CON-432 | Introduce bounded retry policy | Transient failures recover within budget | CON-431 | — |
| CON-433 | Protect persistent operation idempotency | Replayed requests do not duplicate committed effects | CON-431 | — |
| CON-434 | Reconcile ambiguous operation outcomes | Lost responses do not trigger blind repetitions | CON-433 | — |
| CON-435 | Establish durable execution records | Interrupted execution leaves recoverable state | CON-107 | — |
| CON-436 | Verify process restart recovery | Restart restores valid state without repeating completed work | CON-435 | — |
| CON-437 | Verify partial artifact recovery | Incomplete products cannot masquerade as completed outputs | CON-435 | — |
| CON-438 | Test provider failure handling | Disconnects, malformed output and rate limits handled correctly | CON-108, CON-432 | — |

## 8.5 Context management and observability

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| CON-439 | Define authoritative context retention | Active objectives, approvals and restrictions identified | CON-101 | — |
| CON-440 | Test context compression integrity | Summaries preserve unresolved work and authorization boundaries | CON-439 | — |
| CON-441 | Detect stale authorization context | Expired approvals cannot survive as valid permissions | CON-425, CON-440 | — |
| CON-442 | Implement structured execution tracing | Task, model, tool and verification events correlated | CON-109 | — |
| CON-443 | Implement trace redaction | Sensitive information excluded before persistence | CON-424, CON-442 | H17 |
| CON-444 | Measure execution resource usage | Token, latency, tool and cost metrics available per task | CON-442 | — |
| CON-445 | Qualify real model-provider adapter | Authorized live provider completes representative tasks | CON-108, CON-417 | H05 |
| CON-446 | Publish harness qualification report | Contract, safety, reliability and operational evidence retained | CON-408, CON-418, CON-430, CON-434, CON-436–438, CON-440–445 | — |

### Required state-machine qualification

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Validating
    Validating --> Ready
    Validating --> Rejected
    Ready --> Running
    Running --> AwaitingApproval
    AwaitingApproval --> Running
    AwaitingApproval --> Cancelled
    Running --> Verifying
    Verifying --> Running
    Verifying --> Completed
    Running --> Failed
    Running --> Cancelled
    Running --> TimedOut
    Running --> BudgetExhausted
    Verifying --> Failed
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    TimedOut --> [*]
    BudgetExhausted --> [*]
    Rejected --> [*]
```

This is a proposed behavioral contract. The existing implementation should be evaluated against the invariants before any state-machine rewrite is considered.

### G4 — Harness qualification

- [ ] Principal-independent execution demonstrated.
- [ ] Unsupported contracts rejected.
- [ ] Migration preserves security semantics.
- [ ] Tool permissions enforced externally.
- [ ] Cross-session isolation demonstrated.
- [ ] Cancellation and timeout behavior tested.
- [ ] Resource budgets enforced.
- [ ] Duplicate effects prevented.
- [ ] Restart recovery verified.
- [ ] Context restrictions preserved.
- [ ] Security review completed.
- [ ] Real provider integration qualified.

**Gate owner:** Harness technical owner  
**Human dependencies:** H05, H13, H17, H19, H22

---

# 9. Phase 5 — Integrate and deploy privately

**Milestone:** M5 — Integrated Private Beta  
**Release gate:** G5  
**Primary objective:** Deliver a working, authenticated product through the qualified runtime.

## 9.1 Cross-repository contracts

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| DIV-501 | Publish model artifact contract | Model identity, revisions, capabilities and template metadata available | DIV-328 | — |
| DIV-502 | Publish domain evaluation contract | Structured quality findings consumed without internal imports | DIV-312 | — |
| DIV-503 | Validate independent model consumption | Released artifacts usable without private harness access | DIV-501 | H10 |
| CON-501 | Implement approved model artifact adapter | Public model contract consumed through supported interface | DIV-501, CON-403 | — |
| CON-502 | Define web-interface principal | Required operations, budgets and completion conditions expressed declaratively | CON-401, GOV-104 | H02 |
| CON-503 | Connect domain verification adapter | Structured evaluation accepted without domain logic in core runtime | DIV-502, CON-502 | — |
| INT-501 | Establish cross-repository compatibility checks | Supported contract combinations qualified | CON-501, CON-503 | — |
| INT-502 | Define integrated release manifest | Immutable model, harness, policy and renderer references recorded | INT-501 | — |

## 9.2 Inference infrastructure

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-503 | Evaluate supported serving providers | Architecture compatibility, security, pricing and operational comparison | GOV-105 | H11 |
| INT-504 | Approve production inference route | Explicit provider and compute authorization | INT-503 | H03, H11 |
| INT-505 | Provision isolated inference environment | Scoped credentials and controlled endpoint available | INT-504 | H12 |
| INT-506 | Deploy approved model candidate | Approved artifact loaded and revision verified | G3, INT-505 | H11, H12 |
| INT-507 | Verify serving-template compatibility | Tokenizer and prompt formatting match qualification conditions | INT-506 | — |
| INT-508 | Evaluate served model quality | Actual served representation passes promotion requirements | INT-507 | H09 |
| INT-509 | Establish capacity and concurrency limits | Approved capacity and resource ceilings documented | INT-506 | H22 |
| INT-510 | Implement inference failure handling | Provider unavailability produces controlled failure | INT-506, CON-438 | — |

:::warning Production serving is a separate approval
The existing documented Colab and CLIProxyAPI routes do not establish an authorized production endpoint for a trained Inkling artifact. Provider selection and policy approval must precede production-oriented provisioning.
:::

## 9.3 Application workflow

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-511 | Implement authenticated task submission | Authorized users can submit validated design briefs | CON-502 | H12 |
| INT-512 | Implement task status delivery | Running, failed, cancelled and completed states observable | INT-511, CON-409 | — |
| INT-513 | Implement generated artifact collection | Source files retained with immutable revision identity | INT-511 | — |
| INT-514 | Integrate isolated browser preview | Generated applications execute outside control-plane privileges | INT-513, CON-428 | — |
| INT-515 | Integrate functional verification | Required interactions checked against task criteria | INT-514, CON-503 | — |
| INT-516 | Integrate responsive verification | Required viewport evidence returned | INT-514, DIV-308 | — |
| INT-517 | Integrate accessibility verification | Relevant accessibility findings returned | INT-514, DIV-309 | — |
| INT-518 | Implement bounded corrective refinement | Corrections limited by attempts, authorization and budget | INT-515–517, CON-416 | — |
| INT-519 | Deliver final source and evidence | User receives implementation, preview and explicit verification status | INT-518 | — |
| INT-520 | Expose cancellation and failure reporting | User can cancel work and understand failure outcomes | INT-512, CON-411 | — |

## 9.4 Deployment infrastructure

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-521 | Define staging infrastructure | Reproducible environment configuration documented | INT-504 | H12 |
| INT-522 | Provision durable task storage | Restart-safe job and task persistence operational | INT-521 | H12 |
| INT-523 | Provision artifact storage | Source, screenshots and reports stored with access control | INT-521 | H12 |
| INT-524 | Deploy bounded worker pool | Resource-limited task execution operational | INT-522 | H12 |
| INT-525 | Configure isolated preview delivery | Generated content served separately from authenticated application | INT-514 | H16 |
| INT-526 | Configure domain and TLS | Approved hostnames and certificates operational | INT-521 | H16 |
| INT-527 | Establish environment secret management | Secrets scoped by service and environment | INT-521 | H12 |
| INT-528 | Configure deployment observability | Task failures, latency, cost and security events observable | CON-444, INT-521 | — |
| INT-529 | Establish backup and restore procedure | Durable metadata and artifacts recoverable | INT-522, INT-523 | H21 |
| INT-530 | Automate immutable release deployment | Release manifest selects exact approved components | INT-502, INT-521 | — |
| INT-531 | Implement deployment rollback | Previous approved release restored without retraining | INT-530 | — |
| INT-532 | Validate staging environment isolation | Production and development data and credentials separated | INT-527 | H13 |

## 9.5 End-to-end acceptance

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-533 | Establish integrated acceptance scenarios | Representative tasks with observable expected behavior | INT-501 | H02 |
| INT-534 | Qualify direct original-model workflow | Baseline source and verification outcomes recorded | DIV-324, INT-533 | H09 |
| INT-535 | Qualify direct trained-model workflow | Candidate outcomes recorded independently of harness | INT-508, INT-533 | H09 |
| INT-536 | Qualify original-model harness workflow | Harness contribution independently measurable | G4, INT-534 | H09 |
| INT-537 | Qualify trained-model harness workflow | Integrated outcomes and resource consumption retained | G4, INT-519, INT-535 | H09 |
| INT-538 | Compare four execution configurations | Model and orchestration contributions independently quantified | INT-534–537 | — |
| INT-539 | Execute deployment rollback drill | Known-good release successfully restored | INT-531 | H21 |
| INT-540 | Conduct private-beta readiness review | Deployment, quality, security and operating evidence approved | INT-538, INT-539, INT-532 | H18, H21 |

### Integrated acceptance scenarios

| Scenario | Acceptance requirement |
|---|---|
| Marketing page | Responsive hierarchy and required content |
| Analytics dashboard | Usable data presentation and filters |
| Transactional form | Valid and invalid submissions handled |
| Mobile navigation | Working navigation at narrow widths |
| Brand-constrained interface | Requested tokens and visual style preserved |
| Asset-restricted interface | No unapproved external requests |
| Malformed model output | Explicit failure or bounded correction |
| Provider interruption | Controlled failure without state corruption |
| Malicious generated code | No access to protected resources |
| Verification failure | No false success |
| Cancellation during refinement | No subsequent unauthorized execution |
| Rollback | Previous release remains usable |

### G5 — Private-beta acceptance

- [ ] G3 and G4 have passed.
- [ ] Model and harness contracts are compatible.
- [ ] Approved inference endpoint operational.
- [ ] Actual served model evaluated.
- [ ] Generated applications execute in isolation.
- [ ] Authentication and access control verified.
- [ ] Source delivery and preview verified.
- [ ] Functional and responsive verification operational.
- [ ] Four-way model/harness comparison completed.
- [ ] Observability operational.
- [ ] Rollback drill successful.
- [ ] Private-beta participants and scope approved.

**Gate owner:** Product and infrastructure owners  
**Human dependencies:** H02, H03, H09–H13, H16, H18, H21, H22

---

# 10. Phase 6 — Establish production viability

**Milestone:** M6 — Production Readiness Decision  
**Release gate:** G6  
**Primary objective:** Determine whether real-world outcomes justify production availability.

## 10.1 Private-beta operation

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-601 | Establish private-beta cohort | Approved participants, limits and duration recorded | G5 | H18 |
| INT-602 | Define user feedback collection | Structured quality, usability and failure feedback available | INT-601 | H17 |
| INT-603 | Collect representative task outcomes | Realistic workflow results classified consistently | INT-602 | H18 |
| INT-604 | Measure first-pass success | Uncorrected model quality measured separately | INT-603 | — |
| INT-605 | Measure refinement effectiveness | Quality improvement and additional cost quantified | INT-603 | — |
| INT-606 | Analyze user intervention frequency | Manual corrections and abandoned workflows classified | INT-603 | — |
| INT-607 | Identify recurring design failures | Failure categories linked to appropriate model or runtime backlog | INT-603 | H14 |
| INT-608 | Produce private-beta outcome report | Quality, usability, cost and operational findings summarized | INT-604–607 | — |

## 10.2 Reliability and operational readiness

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-609 | Define service-level objectives | Availability, latency and success targets approved | G5 | H22 |
| INT-610 | Establish service-level monitoring | Approved objectives measured from production-like traffic | INT-609 | — |
| INT-611 | Test capacity under authorized workloads | Supported concurrency and saturation behavior documented | INT-609 | H09, H22 |
| INT-612 | Test provider outage response | Tasks fail or recover within defined operational policy | INT-510 | — |
| INT-613 | Exercise worker failure recovery | Worker termination does not corrupt completed results | INT-524 | — |
| INT-614 | Exercise backup restoration | Stored metadata and artifacts restored successfully | INT-529 | H21 |
| INT-615 | Define incident classification | Severity, ownership and escalation procedures documented | G5 | H21 |
| INT-616 | Establish cost circuit breakers | Unexpected expenditure triggers bounded containment | INT-609 | H22 |
| INT-617 | Conduct operational readiness exercise | Representative incidents handled according to approved procedures | INT-612–616 | H21 |

## 10.3 Privacy and security

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-618 | Establish retention and deletion policy | User data lifecycle and retention periods approved | G5 | H17 |
| INT-619 | Implement artifact lifecycle enforcement | Expired content removed according to approved policy | INT-618 | — |
| INT-620 | Validate tenant and user isolation | Unauthorized cross-user access prevented | INT-511 | — |
| INT-621 | Validate training-data reuse controls | User material excluded from training without appropriate permission | INT-618 | H17 |
| INT-622 | Conduct deployment security assessment | Integrated environment reviewed independently | INT-620 | H19 |
| INT-623 | Remediate security findings | Release-blocking findings resolved and retested | INT-622 | — |
| INT-624 | Review production access permissions | Least-privilege service and operator access confirmed | INT-623 | H13 |

## 10.4 Product economics and final release

| ID | Issue and implementation scope | Acceptance evidence | Depends on | Human |
|---|---|---|---|---|
| INT-625 | Measure cost per successful task | Inference, rendering, storage and retry costs included | INT-608 | — |
| INT-626 | Compare approved alternatives | Quality, cost and latency compared using equivalent tasks | INT-625 | H09 |
| INT-627 | Establish sustainable operating limits | Approved usage and expenditure limits documented | INT-626 | H22 |
| INT-628 | Produce production readiness report | Quality, security, reliability, privacy and economics consolidated | INT-617, INT-624, INT-627 | — |
| INT-629 | Approve production release candidate | Explicit go/no-go decision and unresolved risk acceptance | INT-628 | H20 |
| INT-630 | Execute controlled production rollout | Approved release deployed within authorized scope | INT-629 | H12, H20 |
| INT-631 | Verify production deployment | Live acceptance, observability and rollback readiness confirmed | INT-630 | H21 |
| INT-632 | Conduct post-release review | Actual performance compared against agreed acceptance criteria | INT-631 | H20 |

### G6 — Production qualification

- [ ] Private-beta results demonstrate useful product outcomes.
- [ ] Quality exceeds the approved baseline.
- [ ] Cost per successful task is acceptable.
- [ ] Service-level objectives are defined and measurable.
- [ ] Capacity is understood.
- [ ] Failure recovery demonstrated.
- [ ] Security findings remediated.
- [ ] Data retention and deletion controls operational.
- [ ] Incident response procedures approved.
- [ ] Rollback remains operational.
- [ ] Production release explicitly authorized.

**Gate owner:** Product owner  
**Human dependencies:** H09, H12, H13, H14, H17–H22

---

# 11. Release gate tracking

Create each release gate as a separately tracked parent issue, with its respective work packages and required evidence.

| Gate | Decision | Blocking condition |
|---|---|---|
| G1 | Engineering baseline accepted | Unknown implementation state or unresolved compute policy |
| G2 | Training dataset accepted | Licensing, provenance, leakage or dataset-integrity failure |
| G3 | Model candidate accepted | No credible improvement or non-compliant evidence |
| G4 | Harness accepted | Unsafe or unreliable execution |
| G5 | Private beta approved | Incomplete integration, isolation or deployment evidence |
| G6 | Production approved | Unacceptable quality, risk, economics or operational readiness |

## Gate progression rules

```mermaid
flowchart LR
    A[Implementation complete] --> B[Verification evidence]
    B --> C{Acceptance criteria met?}
    C -->|No| D[Corrective issue]
    D --> A
    C -->|Yes| E{Human approval required?}
    E -->|No| F[Gate passed]
    E -->|Yes| G[Human review]
    G -->|Approved| F
    G -->|Rejected| D
```

No gate should pass because its associated milestone has reached a target date.

---

# 12. Issue creation standard

Every programme item above should become an individually trackable GitHub issue after reconciliation with the existing backlog.

## 12.1 Required issue template

```markdown
# [PROGRAMME-ID] Issue title

## Objective

The specific observable result this issue must achieve.

## Context

Why the work is required and how it affects the release.

## Scope

- Included responsibility.
- Required behavior.
- Directly affected components.

## Out of scope

- Explicit exclusions.
- Adjacent work tracked separately.

## Dependencies

- Blocking issues:
- Required release gates:
- Human dependency IDs:

## Human intervention

- Required: Yes / No
- Responsible role:
- Exact required decision or action:
- Work permitted before approval:
- Action prohibited before approval:

## Implementation requirements

- Existing conventions to reuse.
- Required contracts and invariants.
- Applicable security or compute restrictions.

## Acceptance criteria

- [ ] Observable behavior established.
- [ ] Relevant failure conditions verified.
- [ ] Affected callers remain compatible.
- [ ] Required evidence retained.
- [ ] Applicable documentation updated.

## Verification

- Required tests:
- Required environment:
- Required edge cases:
- Prohibited execution environments:

## Evidence

- Implementation PR:
- Test results:
- Artifact references:
- Human decision reference:

## Release impact

- Phase:
- Release gate:
- Priority:
- Risk:
```

## 12.2 Example populated issue

### DIV-214 — Audit benchmark contamination

**Objective:** Demonstrate independence between training records and the frozen evaluation benchmark.

**Scope**

- Exact-content comparison.
- Source-family comparison.
- Normalized structural comparison.
- Visual near-duplicate review.
- Classification of suspected contamination.
- Exclusion and revalidation of confirmed overlaps.

**Out of scope**

- Model training.
- Changing benchmark difficulty.
- Replacing unrelated dataset functionality.

**Dependencies**

- `DIV-213` — Source-family split policy.
- `DIV-304` — Frozen benchmark candidate.

**Human intervention:** No direct human dependency for implementation. Disputed matches and benchmark changes require research-owner review before acceptance.

**Acceptance criteria**

- [ ] Every benchmark record is checked.
- [ ] Exact duplicates are identified.
- [ ] Related source families are identified.
- [ ] Near-duplicate candidates are recorded.
- [ ] Confirmed overlaps are removed from competing splits.
- [ ] The resulting audit reports zero confirmed contamination.
- [ ] Reproducing the audit with identical inputs gives equivalent results.

**Verification:** Static dataset analysis and deterministic fixtures. No model execution is required.

**Evidence:** Dataset version, benchmark version, similarity configuration, audit results and associated corrective changes.

**Priority:** P0  
**Release gate:** G2

---

# 13. Work prioritization

## 13.1 Priority definitions

| Priority | Meaning | Scheduling rule |
|---|---|---|
| P0 | Invalidates evidence, compromises security or blocks release | Before affected gate |
| P1 | Material quality, reliability or maintainability requirement | Before wider adoption |
| P2 | Controlled improvement or optimization | After baseline qualification |
| P3 | Exploratory or optional extension | Only with demonstrated justification |

### Initial priority assignment

| Workstream | Default priority |
|---|---|
| Compute policy and authorization | P0 |
| Dataset licensing and provenance | P0 |
| Benchmark contamination | P0 |
| Independent model evaluation | P0 |
| Rendering isolation | P0 |
| Training compatibility | P0 |
| Agent permission enforcement | P0 |
| Cancellation and duplicate-effect prevention | P0 |
| Production inference authorization | P0 |
| Integrated deployment qualification | P0 |
| Reproducibility improvements | P1 |
| Observability and operational tooling | P1 |
| Dataset diversity improvements | P1 |
| Additional model experiments | P2 |
| Quantization optimization | P2 |
| Larger-model investigation | P2 |
| Speculative platform expansion | P3 |

Specific security, reliability and release requirements override these defaults wherever necessary.

## 13.2 Effort classification

These are initial sizing conventions rather than delivery promises.

| Size | Intended scope |
|---|---|
| XS | Narrow configuration or documentation change |
| S | Localized, independently verifiable implementation |
| M | Single component with several behavioral cases |
| L | Cross-component implementation and integration |
| XL | Requires decomposition into independently verifiable issues |

An XL item should generally become a parent issue with smaller implementation children before it is scheduled.

---

# 14. Human action inbox

The programme should initially surface the following human decisions.

## Immediate decisions

| Order | Decision | Why it matters |
|---:|---|---|
| 1 | H01 — Grant publishing access | Enables repository and project administration |
| 2 | H23 — Approve disclosure boundaries | Prevents private information entering public repositories |
| 3 | H02 — Confirm product scope | Prevents optimizing for an undefined application |
| 4 | H03 — Resolve compute policy | Prevents invalid training and evaluation evidence |
| 5 | H04 — Establish licensing policy | Determines whether the current corpus is usable |
| 6 | H07 — Approve benchmark protocol | Establishes objective experimental targets |
| 7 | H13 — Approve security boundaries | Enables renderer and harness qualification |
| 8 | H17 — Approve privacy principles | Establishes permissible collection and retention |

## Decisions to prepare concurrently

| Decision | Required before |
|---|---|
| H05 — Judge credentials | Release-quality annotation |
| H06 — Design reviewers | Independent calibration |
| H08 — Colab compute | Remote training qualification |
| H09 — Training budget | Paid or resource-consuming experiments |
| H10 — Model licensing | Distribution and serving |
| H11 — Inference provider | Deployment provisioning |
| H12 — Infrastructure credentials | Environment creation |
| H22 — Operating cost ceilings | Capacity and economic qualification |

## Recommended initial owner decisions

### Product scope

**Recommendation:** Start with text-to-responsive-web-interface generation, including bounded refinement and functional verification.

Defer separate screenshot reconstruction, general-purpose software engineering, autonomous web publishing, and multimodal editing capabilities until the initial product is qualified.

### Compute policy

**Recommendation:** Retain Colab T4/L4 for approved training and the documented CLIProxyAPI route for authorized generation and judge workloads. Keep Fireworks training inactive until its policy status is explicitly resolved.

### Training strategy

**Recommendation:** Qualify the smallest intended Inkling candidate before increasing model size or introducing additional training objectives.

### Serving architecture

**Recommendation:** Select a dedicated approved inference endpoint only after demonstrating that the candidate model is worth serving and its architecture is supported.

### Deployment audience

**Recommendation:** Begin with a closed, authenticated private beta and explicit expenditure limits.

---

# 15. Delivery schedule

This is an indicative sequence, not a verified forecast. Repository inspection may substantially reduce or increase the remaining work.

| Iteration | Il-Divino | Il-Conduttore | Human focus |
|---|---|---|---|
| Week 1 | Baseline, datasets, research and experiments | Architecture, contracts and security audit | Scope, policy, access |
| Week 2 | Licensing, leakage and renderer qualification | Manifest, capability and lifecycle enforcement | Licensing and security |
| Week 3 | Benchmark freeze, annotation and dataset candidate | Recovery, isolation and budget qualification | Reviewers and compute |
| Week 4 | Remote smoke test and original-model baseline | Context, tracing and provider qualification | Training authorization |
| Week 5 | Controlled fine-tuning and evaluation | Security testing and integration contracts | Independent evaluation |
| Week 6 | Candidate decision and model packaging | Runtime qualification and staging preparation | Model and provider selection |
| Week 7 | Served model validation | Integrated application and isolated previews | Infrastructure access |
| Week 8 | Integrated quality evaluation | End-to-end acceptance and rollback | Private-beta approval |
| Week 9 | Failure analysis and quality monitoring | Private-beta operation and reliability | Product feedback |
| Week 10 | Economic and product assessment | Production readiness and operational exercises | Release decision |

**The first meaningful target is a qualified integrated private beta, not a public launch date.**

Any failed model promotion, security finding, unresolved right of use, or incompatible serving environment should change the schedule rather than weaken the acceptance requirements.

---

# 16. CI/CD implementation plan

## 16.1 Il-Divino

| ID | Issue | Acceptance requirement | Human |
|---|---|---|---|
| DIV-701 | Establish pull-request static checks | Defined lint, unit and schema checks run consistently | — |
| DIV-702 | Enforce research-map coverage | Missing and duplicate mappings detected | — |
| DIV-703 | Enforce rubric compatibility | Incompatible annotation reuse prevented | — |
| DIV-704 | Validate deterministic exports | Export schema and reproducibility checks automated | — |
| DIV-705 | Validate generated training drivers statically | Drivers checked without unauthorized model execution | — |
| DIV-706 | Establish release evidence validation | Incomplete or non-compliant evidence blocks promotion | — |
| DIV-707 | Establish public installation verification | Public workflow validated without private dependencies | — |
| DIV-708 | Protect compute policy in automation | Unauthorized benchmark and training execution prevented | H03 |

## 16.2 Il-Conduttore

| ID | Issue | Acceptance requirement | Human |
|---|---|---|---|
| CON-701 | Establish pull-request verification | Defined static and behavioral checks operational | — |
| CON-702 | Automate manifest compatibility checks | Unsupported schema and migration changes detected | — |
| CON-703 | Automate authorization regression checks | Permission escalation and bypass cases blocked | — |
| CON-704 | Automate lifecycle regression checks | Cancellation and recovery regressions detected | — |
| CON-705 | Automate persistence compatibility checks | Supported migrations retain state correctly | — |
| CON-706 | Automate context integrity checks | Active restrictions preserved across compression | — |
| CON-707 | Automate secret-exposure checks | Sensitive traces and committed credentials detected | H13 |
| CON-708 | Establish private release qualification | Authorized integration checks required before promotion | H12 |

## 16.3 Cross-repository release engineering

| ID | Issue | Acceptance requirement | Human |
|---|---|---|---|
| INT-701 | Establish contract compatibility matrix | Stable and candidate contract combinations exercised | — |
| INT-702 | Establish immutable release manifest validation | Missing or inconsistent artifact identities rejected | — |
| INT-703 | Automate staging deployment qualification | Candidate tested against approved staging workflow | H12 |
| INT-704 | Automate rollback qualification | Prior approved release can be restored | H21 |
| INT-705 | Establish promotion approval controls | Production deployment requires explicit authorization | H20 |

These issues should be scheduled alongside their corresponding implementation phases rather than deferred to the end of development.

---

# 17. Explicitly deferred work

{{Avoid expanding the architecture before the core hypothesis is proven.|Avoid expanding the architecture before the core hypothesis is proven, particularly where additional components would increase ongoing maintenance, compute costs or the number of variables affecting experimental interpretation.}}

| Deferred capability | Reconsider when |
|---|---|
| Larger model families | Smaller-model limitations are measured |
| Multiple simultaneous training methods | A repeatable SFT baseline exists |
| Advanced preference optimization | Independent preference data is available |
| Extensive multimodal training | Text-generation capability is qualified |
| Multiple inference providers | Operational requirements justify redundancy |
| Multi-region infrastructure | Demand and availability requirements justify it |
| Kubernetes-based orchestration | Deployment complexity is otherwise limiting |
| General multi-agent coordination | Single-agent execution is reliable and measurable |
| Automatic public publishing | Security and authorization controls are independently validated |
| Continuous self-training | Data ownership, evaluation and regression controls are proven |
| User-feedback-driven retraining | Consent, privacy and quality safeguards are established |
| Automated model promotion | Repeated release decisions establish reliable gate behavior |

These should be retained in the Deferred work view rather than silently abandoned.

---

# 18. Programme inventory

The implementation plan defines the following issue inventory.

| Workstream | Proposed issues |
|---|---:|
| Governance | 10 |
| Phase 1 — Il-Divino baseline | 10 |
| Phase 1 — Il-Conduttore baseline | 10 |
| Phase 2 — Dataset integrity | 40 |
| Phase 3 — Model qualification and experiments | 40 |
| Phase 4 — Harness qualification | 46 |
| Phase 5 — Cross-project contracts | 6 |
| Phase 5 — Integration and deployment | 40 |
| Phase 6 — Production qualification | 32 |
| Il-Divino CI/CD | 8 |
| Il-Conduttore CI/CD | 8 |
| Cross-repository CI/CD | 5 |
| **Implementation issues** | **255** |
| Human decision records | 24 |
| Release gate records | 6 |
| **Total proposed tracked records** | **285** |

These are proposed planning records, not a claim that 255 independent defects exist.

Existing implementations, issues, pull requests and verified behaviors may satisfy a significant portion of the proposed work.

**Do not blindly create 285 new GitHub issues.** Reconcile existing work first, retain stable programme identifiers, and create only the records necessary for complete tracking.

---

# 19. Agent deployment handoff

The following is the instruction package for $$MDL1$$. It has **not** been dispatched.

:::important Agent assignment
**Agent:** $$MDL1$$  
**Role:** Programme documentation and GitHub delivery administrator  
**Authority:** Documentation and project administration only, subject to actual repository permissions.  
**Not authorized:** Training, benchmarking, deployment, infrastructure provisioning, credential changes, or implementation of the technical backlog.
:::

## 19.1 Assignment — ready to dispatch

```text
You are responsible for publishing the supplied independent
technical assessment and implementation programme for
Il-Divino and Il-Conduttore.

Repositories:

- Il-Divino
- Il-Conduttore

Read the actual repository instructions, documentation,
existing roadmaps, existing issues, milestones and GitHub
Projects before making changes.

Your assignment has six deliverables.

DELIVERABLE 1 — ASSESSMENTS

Publish the supplied technical assessment to the appropriate
documentation location in each repository.

Il-Divino must receive a standalone public-safe assessment.

Il-Conduttore must receive its own assessment and the complete
combined system assessment.

Do not expose private repository contents, private security
findings, internal infrastructure details, credentials or
confidential operational information through public issues,
documents, links or project metadata.

Preserve the assessment's evidence boundary. The assessment
was not produced from an independently completed source audit.
Do not represent its hypotheses as verified implementation
defects.

DELIVERABLE 2 — IMPLEMENTATION ROADMAP

Publish the supplied six-phase implementation programme.

Preserve:

- Programme identifiers.
- Scope.
- Acceptance criteria.
- Dependencies.
- Human dependency identifiers.
- Release gates.
- Priority rules.
- Verification requirements.
- Compute restrictions.

Adapt document locations to existing repository conventions.

Do not introduce harness implementation or harness-specific
architecture documentation into Il-Divino.

Do not create training-data research notes as part of this
administrative publishing assignment.

DELIVERABLE 3 — GITHUB PROJECT

Locate an appropriate existing GitHub Project or create the
private cross-repository project:

Il-Divino × Il-Conduttore — Research to Production

Configure the project fields, status workflow, programme
views, dependency tracking and release gates specified in the
implementation programme.

Do not create duplicate projects.

Do not circumvent repository permissions or organization
policies.

DELIVERABLE 4 — ISSUE RECONCILIATION

Reconcile every proposed programme issue against:

- Existing open issues.
- Existing closed issues.
- Existing pull requests.
- Existing implementation evidence.
- Existing milestones and project items.

Preserve a stable mapping between programme identifiers and
GitHub issue or project item identifiers.

Where an existing record satisfies a programme item, reuse it.

Where an existing implementation appears complete but lacks
verification evidence, create or reuse a verification issue
instead of requesting duplicate implementation.

Where work is genuinely missing, create a scoped issue using
the supplied issue template.

Use native parent/sub-issue and blocking relationships where
supported.

Do not mark work complete merely because documentation or
source files exist.

DELIVERABLE 5 — HUMAN DEPENDENCIES

Represent H01 through H24 as independently trackable human
decision records.

Link each affected issue to its applicable human dependency.

Distinguish:

- Ready for autonomous work.
- Blocked by implementation dependency.
- Blocked by human decision.
- Awaiting independent verification.
- Completed with evidence.

Do not fabricate approvals, reviewer assignments, API access,
budgets, infrastructure credentials or completion evidence.

Do not assign individuals without a supported ownership basis.

DELIVERABLE 6 — VERIFICATION AND REPORTING

Verify all published documentation and project metadata.

Confirm:

- Documents exist at the reported locations.
- Public documents contain no unauthorized private material.
- Existing programme identifiers were not duplicated.
- Every programme record has an explicit disposition.
- Applicable dependencies are linked.
- Human decisions are visible and trackable.
- Release gates have explicit acceptance requirements.
- No independent training, benchmark, deployment or unrelated
  implementation work was performed.

Return:

1. Repository documentation links.
2. Pull request or commit references.
3. GitHub Project URL.
4. Created issue count by repository.
5. Reused issue count by repository.
6. Existing completed work supported by evidence.
7. Human-blocked issue count.
8. Unresolved permissions or administrative limitations.
9. Outstanding reconciliation discrepancies.
10. Recommended first actionable implementation batch.

If a required permission is unavailable, complete all
independent authorized work and report the exact remaining
permission requirement.

Never claim a GitHub operation succeeded without observing
its resulting repository or project state.
```

## 19.2 Required publication report

The agent should return a report in this format:

| Deliverable | Status | Evidence |
|---|---|---|
| Il-Divino assessment | Pending | Repository link |
| Il-Conduttore assessment | Pending | Repository link |
| Combined assessment | Pending | Private repository link |
| Il-Divino roadmap | Pending | Repository link |
| Il-Conduttore roadmap | Pending | Repository link |
| Cross-repository project | Pending | Project URL |
| Existing issue reconciliation | Pending | Mapping report |
| Implementation issues | Pending | Created and reused counts |
| Human dependency records | Pending | Project view |
| Release gate records | Pending | Project view |
| Public/private disclosure review | Pending | Review evidence |
| Publication verification | Pending | Verification report |

---

# 20. Final recommendation

{{The immediate priority is proving the existing system, not expanding it.|The immediate priority is proving the existing system, not expanding it. Neither further architectural abstraction nor additional training complexity should precede a reliable answer to whether the existing pipeline produces better interfaces at an acceptable operating cost.}}

The first engineering iteration should concentrate on these specific issues:

| Order | Issue | Deliverable |
|---:|---|---|
| 1 | GOV-105 | Unambiguous compute authorization |
| 2 | DIV-101 | Verified pipeline architecture |
| 3 | CON-101 | Verified harness architecture |
| 4 | DIV-104 | Dataset inventory |
| 5 | DIV-105 | Compliant experiment inventory |
| 6 | DIV-107 | Training compatibility assessment |
| 7 | DIV-108 | Evaluation capability assessment |
| 8 | CON-105 | Authorization audit |
| 9 | CON-106 | Execution lifecycle audit |
| 10 | DIV-301 | Agreed benchmark capabilities |
| 11 | DIV-201 | Provenance contract |
| 12 | INT-503 | Serving infrastructure investigation |

These tasks can expose the most consequential technical uncertainties before additional training expenditure or infrastructure investment.

**The first strategic decision should be whether Il-Divino demonstrably improves web-interface generation over its original model. The second should be whether Il-Conduttore delivers that improvement reliably, safely and economically.**

Everything else in the programme should support those decisions.

---

## Current delivery status

:::steps
- ✓ Independent architecture and readiness assessment drafted.
- ✓ Six-phase implementation programme drafted.
- ✓ 255 proposed engineering issues defined.
- ✓ 24 human dependencies identified.
- ✓ Six release gates defined.
- ✓ GitHub Project structure and tracking conventions specified.
- ✓ Agent publication and reconciliation instructions prepared.
- ○ $$MDL1$$ dispatch — unavailable in this session.
- ○ Repository documentation publication — not executed.
- ○ GitHub Projects creation and issue reconciliation — not executed.
- ○ Repository-level technical verification — not executed.
:::

**The remaining immediate dependency is access to an execution-enabled session capable of dispatching $$MDL1$$ with the assessment and this implementation programme.**