# Il-Conduttore — Programme Issue Map

> **Archive note:** this map is preserved from the private phase of the 1 January 2027
> implementation programme. Programme identifiers come from the private-phase programme;
> issue numbers and board references are historical and no longer linked. The mapping
> below is kept intact.

Mapping of every Il-Conduttore-scoped item in the [1 January 2027 implementation programme](../assessments/2027-01-01_implementation_programme.md) to its GitHub issue and project board entry. Source wording, acceptance criteria and dependencies are reproduced in each issue body; where the programme and the repository differ, the repository and project board are authoritative.

- **Repository:** `Il-Conduttore` (default branch `master`); the repository was
  private when this map was generated.
- **Project board:** Il Conduttore — harness board; it was private during the programme.
- **Master plan:** [`docs/MASTER_PLAN.md`](../MASTER_PLAN.md)
- **Assessment:** [`docs/assessments/2027-01-01_independent_assessment.md`](../assessments/2027-01-01_independent_assessment.md)
- **Generated:** 2027-01-01 from the programme tables and the created GitHub issues

## Counts

| Group | Programme IDs | Issues |
|---|---|---:|
| Release-gate parent issues | G1, G4, G5, G6 | 4 |
| Governance (`GOV-101`–`GOV-110`) | GOV-101–GOV-110 | 10 |
| Contracts — foundation (`CON-101`–`CON-110`) | CON-101–CON-110 | 10 |
| Contracts — ledger, security and execution (`CON-401`–`CON-446`) | CON-401–CON-446 | 46 |
| Contracts — extension and plugin (`CON-501`–`CON-503`) | CON-501–CON-503 | 3 |
| Contracts — CI and release engineering (`CON-701`–`CON-708`) | CON-701–CON-708 | 8 |
| Integration — ledger and harness integration (`INT-501`–`INT-540`) | INT-501–INT-540 | 40 |
| Integration — evaluation, operations and deployment (`INT-601`–`INT-632`) | INT-601–INT-632 | 32 |
| Integration — cross-repository release engineering (`INT-701`–`INT-705`) | INT-701–INT-705 | 5 |
| **Total** | | **158** |

Roll-up by prefix: CON (contracts) = 67, GOV (governance) = 10, INT (integration) = 77, GATE (release-gate epics G1, G4, G5, G6) = 4; CI items (CON-701–708, INT-701–705) = 13.

Project field distribution: priority — p0 77, p1 80, p2 1, p3 0; kind — epic 4, task 154; human dependency required on 67 issues, none on 91; all items Status = Todo.

## Release-gate parent issues

The four release gates that Il-Conduttore owns are tracked as `type:epic` issues with their child work packages attached as native GitHub sub-issues and blocking relationships (`blocked by`) recorded where the programme lists dependencies.

| Gate | Issue | Title | Area | Phase | Human deps |
|---|---|---|---|---|---|
| `G1` | #1 | Release gate G1 — Engineering baseline acceptance | Governance | Phase 1 – Baseline | H01, H02, H03, H23 |
| `G4` | #3 | Release gate G4 — Harness qualification | Execution | Phase 4 – Harness qualification | H05, H13, H17, H19, H22 |
| `G5` | #4 | Release gate G5 — Private-beta acceptance | Integration | Phase 5 – Integration & deployment | H02, H03, H09, H10, H11, H12, H13, H16, H18, H21, H22 |
| `G6` | #2 | Release gate G6 — Production qualification | Operations | Phase 6 – Production | H09, H12, H13, H14, H17, H18, H19, H20, H21, H22 |

## Governance (`GOV-101`–`GOV-110`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `GOV-101` | #5 | Establish cross-repository programme board | task | `priority:p0` | Phase 1 – Baseline | H01 | None |
| `GOV-102` | #6 | Publish technical assessments | task | `priority:p0` | Phase 1 – Baseline | H23 | GOV-101 |
| `GOV-103` | #7 | Inventory existing roadmap and issues | task | `priority:p0` | Phase 1 – Baseline | None | GOV-101 |
| `GOV-104` | #8 | Define initial product scope | task | `priority:p0` | Phase 1 – Baseline | H02 | None |
| `GOV-105` | #11 | Resolve compute-provider policy | task | `priority:p0` | Phase 1 – Baseline | H03 | None |
| `GOV-106` | #10 | Define release gate ownership | task | `priority:p1` | Phase 1 – Baseline | H02 | GOV-104 |
| `GOV-107` | #9 | Establish experiment evidence policy | task | `priority:p0` | Phase 1 – Baseline | None | GOV-105 |
| `GOV-108` | #12 | Establish public/private disclosure policy | task | `priority:p0` | Phase 1 – Baseline | H23 | None |
| `GOV-109` | #13 | Create programme risk register | task | `priority:p1` | Phase 1 – Baseline | None | GOV-103 |
| `GOV-110` | #14 | Define change and release approval process | task | `priority:p1` | Phase 1 – Baseline | H02 | GOV-106 |

## Contracts — foundation (`CON-101`–`CON-110`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `CON-101` | #16 | Map harness architecture | task | `priority:p0` | Phase 1 – Baseline | None | None |
| `CON-102` | #15 | Establish harness test baseline | task | `priority:p0` | Phase 1 – Baseline | None | CON-101 |
| `CON-103` | #17 | Inventory principal contracts | task | `priority:p0` | Phase 1 – Baseline | None | CON-101 |
| `CON-104` | #19 | Audit migration adapters | task | `priority:p0` | Phase 1 – Baseline | None | CON-103 |
| `CON-105` | #18 | Audit authorization enforcement | task | `priority:p0` | Phase 1 – Baseline | None | CON-101 |
| `CON-106` | #20 | Audit execution lifecycle | task | `priority:p1` | Phase 1 – Baseline | None | CON-101 |
| `CON-107` | #22 | Audit persistence and event handling | task | `priority:p1` | Phase 1 – Baseline | None | CON-101 |
| `CON-108` | #21 | Audit model-provider integration | task | `priority:p1` | Phase 1 – Baseline | None | CON-101 |
| `CON-109` | #23 | Audit runtime observability | task | `priority:p1` | Phase 1 – Baseline | None | CON-101 |
| `CON-110` | #24 | Audit deployment readiness | task | `priority:p1` | Phase 1 – Baseline | None | CON-102 |

## Contracts — ledger, security and execution (`CON-401`–`CON-446`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `CON-401` | #25 | Formalize principal manifest requirements | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-103 |
| `CON-402` | #26 | Enforce manifest version compatibility | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-401 |
| `CON-403` | #27 | Validate model capabilities | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-401 |
| `CON-404` | #28 | Verify migration adapter semantics | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-104, CON-402 |
| `CON-405` | #29 | Prevent migration permission escalation | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-404 |
| `CON-406` | #30 | Establish principal isolation guarantees | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-401 |
| `CON-407` | #33 | Qualify non-design principal | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-401 |
| `CON-408` | #31 | Publish supported contract matrix | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-402, CON-403, CON-404, CON-405, CON-406, CON-407 |
| `CON-409` | #32 | Formalize execution state transitions | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-106 |
| `CON-410` | #34 | Enforce terminal-state invariants | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-409 |
| `CON-411` | #35 | Implement propagation of cancellation | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-409 |
| `CON-412` | #36 | Handle cancellation races | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-411 |
| `CON-413` | #37 | Enforce task time limits | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-409 |
| `CON-414` | #38 | Enforce token budgets | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-409 |
| `CON-415` | #39 | Enforce financial budgets | task | `priority:p0` | Phase 4 – Harness qualification | H22 | CON-409 |
| `CON-416` | #40 | Detect repeated execution loops | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-409 |
| `CON-417` | #41 | Require verified task completion | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-409 |
| `CON-418` | #45 | Qualify lifecycle under concurrency | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-410, CON-411, CON-412, CON-413, CON-414, CON-415, CON-416, CON-417 |
| `CON-419` | #42 | Establish harness threat model | task | `priority:p0` | Phase 4 – Harness qualification | H13 | CON-105 |
| `CON-420` | #43 | Centralize capability authorization | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-419 |
| `CON-421` | #44 | Validate tool arguments independently | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-420 |
| `CON-422` | #46 | Enforce filesystem boundaries | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-420 |
| `CON-423` | #47 | Enforce network capabilities | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-420 |
| `CON-424` | #48 | Protect runtime credentials | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-420 |
| `CON-425` | #50 | Scope human approval tokens | task | `priority:p0` | Phase 4 – Harness qualification | H13 | CON-420 |
| `CON-426` | #49 | Preserve instruction authority | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-420 |
| `CON-427` | #51 | Isolate execution workspaces | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-422 |
| `CON-428` | #52 | Establish generated-code sandbox | task | `priority:p0` | Phase 4 – Harness qualification | H13 | CON-419 |
| `CON-429` | #53 | Exercise adversarial tool scenarios | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-421, CON-422, CON-423, CON-424, CON-425, CON-426, CON-427, CON-428 |
| `CON-430` | #54 | Conduct independent security review | task | `priority:p0` | Phase 4 – Harness qualification | H19 | CON-429 |
| `CON-431` | #55 | Classify operation retry safety | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-106 |
| `CON-432` | #56 | Introduce bounded retry policy | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-431 |
| `CON-433` | #57 | Protect persistent operation idempotency | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-431 |
| `CON-434` | #58 | Reconcile ambiguous operation outcomes | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-433 |
| `CON-435` | #59 | Establish durable execution records | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-107 |
| `CON-436` | #60 | Verify process restart recovery | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-435 |
| `CON-437` | #61 | Verify partial artifact recovery | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-435 |
| `CON-438` | #62 | Test provider failure handling | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-108, CON-432 |
| `CON-439` | #63 | Define authoritative context retention | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-101 |
| `CON-440` | #64 | Test context compression integrity | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-439 |
| `CON-441` | #65 | Detect stale authorization context | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-425, CON-440 |
| `CON-442` | #66 | Implement structured execution tracing | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-109 |
| `CON-443` | #67 | Implement trace redaction | task | `priority:p0` | Phase 4 – Harness qualification | H17 | CON-424, CON-442 |
| `CON-444` | #68 | Measure execution resource usage | task | `priority:p1` | Phase 4 – Harness qualification | None | CON-442 |
| `CON-445` | #69 | Qualify real model-provider adapter | task | `priority:p0` | Phase 4 – Harness qualification | H05 | CON-108, CON-417 |
| `CON-446` | #70 | Publish harness qualification report | task | `priority:p0` | Phase 4 – Harness qualification | None | CON-408, CON-418, CON-430, CON-434, CON-436, CON-437, CON-438, CON-440, CON-441, CON-442, CON-443, CON-444, CON-445 |

## Contracts — extension and plugin (`CON-501`–`CON-503`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `CON-501` | #71 | Implement approved model artifact adapter | task | `priority:p1` | Phase 5 – Integration & deployment | None | CON-403, `DIV-501` (Il-Divino) |
| `CON-502` | #72 | Define web-interface principal | task | `priority:p1` | Phase 5 – Integration & deployment | H02 | CON-401, GOV-104 |
| `CON-503` | #73 | Connect domain verification adapter | task | `priority:p1` | Phase 5 – Integration & deployment | None | CON-502, `DIV-502` (Il-Divino) |

## Contracts — CI and release engineering (`CON-701`–`CON-708`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `CON-701` | #149 | Establish pull-request verification | task | `priority:p1` | Cross-cutting | None | None |
| `CON-702` | #150 | Automate manifest compatibility checks | task | `priority:p1` | Cross-cutting | None | None |
| `CON-703` | #151 | Automate authorization regression checks | task | `priority:p0` | Cross-cutting | None | None |
| `CON-704` | #152 | Automate lifecycle regression checks | task | `priority:p1` | Cross-cutting | None | None |
| `CON-705` | #153 | Automate persistence compatibility checks | task | `priority:p1` | Cross-cutting | None | None |
| `CON-706` | #154 | Automate context integrity checks | task | `priority:p1` | Cross-cutting | None | None |
| `CON-707` | #155 | Automate secret-exposure checks | task | `priority:p0` | Cross-cutting | H13 | None |
| `CON-708` | #156 | Establish private release qualification | task | `priority:p0` | Cross-cutting | H12 | None |

## Integration — ledger and harness integration (`INT-501`–`INT-540`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `INT-501` | #74 | Establish cross-repository compatibility checks | task | `priority:p1` | Phase 5 – Integration & deployment | None | CON-501, CON-503 |
| `INT-502` | #75 | Define integrated release manifest | task | `priority:p0` | Phase 5 – Integration & deployment | None | INT-501 |
| `INT-503` | #76 | Evaluate supported serving providers | task | `priority:p1` | Phase 5 – Integration & deployment | H11 | GOV-105 |
| `INT-504` | #77 | Approve production inference route | task | `priority:p0` | Phase 5 – Integration & deployment | H03, H11 | INT-503 |
| `INT-505` | #79 | Provision isolated inference environment | task | `priority:p0` | Phase 5 – Integration & deployment | H12 | INT-504 |
| `INT-506` | #80 | Deploy approved model candidate | task | `priority:p0` | Phase 5 – Integration & deployment | H11, H12 | INT-505, `G3` (Il-Divino gate) |
| `INT-507` | #81 | Verify serving-template compatibility | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-506 |
| `INT-508` | #82 | Evaluate served model quality | task | `priority:p1` | Phase 5 – Integration & deployment | H09 | INT-507 |
| `INT-509` | #83 | Establish capacity and concurrency limits | task | `priority:p1` | Phase 5 – Integration & deployment | H22 | INT-506 |
| `INT-510` | #84 | Implement inference failure handling | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-506, CON-438 |
| `INT-511` | #85 | Implement authenticated task submission | task | `priority:p0` | Phase 5 – Integration & deployment | H12 | CON-502 |
| `INT-512` | #86 | Implement task status delivery | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-511, CON-409 |
| `INT-513` | #87 | Implement generated artifact collection | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-511 |
| `INT-514` | #88 | Integrate isolated browser preview | task | `priority:p0` | Phase 5 – Integration & deployment | None | INT-513, CON-428 |
| `INT-515` | #89 | Integrate functional verification | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-514, CON-503 |
| `INT-516` | #90 | Integrate responsive verification | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-514, `DIV-308` (Il-Divino) |
| `INT-517` | #91 | Integrate accessibility verification | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-514, `DIV-309` (Il-Divino) |
| `INT-518` | #92 | Implement bounded corrective refinement | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-515, INT-516, INT-517, CON-416 |
| `INT-519` | #93 | Deliver final source and evidence | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-518 |
| `INT-520` | #94 | Expose cancellation and failure reporting | task | `priority:p0` | Phase 5 – Integration & deployment | None | INT-512, CON-411 |
| `INT-521` | #95 | Define staging infrastructure | task | `priority:p1` | Phase 5 – Integration & deployment | H12 | INT-504 |
| `INT-522` | #96 | Provision durable task storage | task | `priority:p1` | Phase 5 – Integration & deployment | H12 | INT-521 |
| `INT-523` | #97 | Provision artifact storage | task | `priority:p1` | Phase 5 – Integration & deployment | H12 | INT-521 |
| `INT-524` | #98 | Deploy bounded worker pool | task | `priority:p1` | Phase 5 – Integration & deployment | H12 | INT-522 |
| `INT-525` | #99 | Configure isolated preview delivery | task | `priority:p0` | Phase 5 – Integration & deployment | H16 | INT-514 |
| `INT-526` | #100 | Configure domain and TLS | task | `priority:p1` | Phase 5 – Integration & deployment | H16 | INT-521 |
| `INT-527` | #101 | Establish environment secret management | task | `priority:p0` | Phase 5 – Integration & deployment | H12 | INT-521 |
| `INT-528` | #102 | Configure deployment observability | task | `priority:p1` | Phase 5 – Integration & deployment | None | CON-444, INT-521 |
| `INT-529` | #103 | Establish backup and restore procedure | task | `priority:p1` | Phase 5 – Integration & deployment | H21 | INT-522, INT-523 |
| `INT-530` | #104 | Automate immutable release deployment | task | `priority:p0` | Phase 5 – Integration & deployment | None | INT-502, INT-521 |
| `INT-531` | #105 | Implement deployment rollback | task | `priority:p0` | Phase 5 – Integration & deployment | None | INT-530 |
| `INT-532` | #106 | Validate staging environment isolation | task | `priority:p0` | Phase 5 – Integration & deployment | H13 | INT-527 |
| `INT-533` | #107 | Establish integrated acceptance scenarios | task | `priority:p1` | Phase 5 – Integration & deployment | H02 | INT-501 |
| `INT-534` | #108 | Qualify direct original-model workflow | task | `priority:p1` | Phase 5 – Integration & deployment | H09 | INT-533, `DIV-324` (Il-Divino) |
| `INT-535` | #109 | Qualify direct trained-model workflow | task | `priority:p1` | Phase 5 – Integration & deployment | H09 | INT-508, INT-533 |
| `INT-536` | #110 | Qualify original-model harness workflow | task | `priority:p1` | Phase 5 – Integration & deployment | H09 | G4, INT-534 |
| `INT-537` | #111 | Qualify trained-model harness workflow | task | `priority:p1` | Phase 5 – Integration & deployment | H09 | G4, INT-519, INT-535 |
| `INT-538` | #112 | Compare four execution configurations | task | `priority:p1` | Phase 5 – Integration & deployment | None | INT-534, INT-535, INT-536, INT-537 |
| `INT-539` | #113 | Execute deployment rollback drill | task | `priority:p0` | Phase 5 – Integration & deployment | H21 | INT-531 |
| `INT-540` | #114 | Conduct private-beta readiness review | task | `priority:p0` | Phase 5 – Integration & deployment | H18, H21 | INT-538, INT-539, INT-532 |

## Integration — evaluation, operations and deployment (`INT-601`–`INT-632`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `INT-601` | #115 | Establish private-beta cohort | task | `priority:p1` | Phase 6 – Production | H18 | G5 |
| `INT-602` | #116 | Define user feedback collection | task | `priority:p1` | Phase 6 – Production | H17 | INT-601 |
| `INT-603` | #117 | Collect representative task outcomes | task | `priority:p1` | Phase 6 – Production | H18 | INT-602 |
| `INT-604` | #118 | Measure first-pass success | task | `priority:p1` | Phase 6 – Production | None | INT-603 |
| `INT-605` | #119 | Measure refinement effectiveness | task | `priority:p1` | Phase 6 – Production | None | INT-603 |
| `INT-606` | #120 | Analyze user intervention frequency | task | `priority:p1` | Phase 6 – Production | None | INT-603 |
| `INT-607` | #121 | Identify recurring design failures | task | `priority:p1` | Phase 6 – Production | H14 | INT-603 |
| `INT-608` | #122 | Produce private-beta outcome report | task | `priority:p1` | Phase 6 – Production | None | INT-604, INT-605, INT-606, INT-607 |
| `INT-609` | #123 | Define service-level objectives | task | `priority:p1` | Phase 6 – Production | H22 | G5 |
| `INT-610` | #124 | Establish service-level monitoring | task | `priority:p1` | Phase 6 – Production | None | INT-609 |
| `INT-611` | #125 | Test capacity under authorized workloads | task | `priority:p1` | Phase 6 – Production | H09, H22 | INT-609 |
| `INT-612` | #126 | Test provider outage response | task | `priority:p1` | Phase 6 – Production | None | INT-510 |
| `INT-613` | #127 | Exercise worker failure recovery | task | `priority:p1` | Phase 6 – Production | None | INT-524 |
| `INT-614` | #128 | Exercise backup restoration | task | `priority:p1` | Phase 6 – Production | H21 | INT-529 |
| `INT-615` | #129 | Define incident classification | task | `priority:p1` | Phase 6 – Production | H21 | G5 |
| `INT-616` | #130 | Establish cost circuit breakers | task | `priority:p1` | Phase 6 – Production | H22 | INT-609 |
| `INT-617` | #131 | Conduct operational readiness exercise | task | `priority:p1` | Phase 6 – Production | H21 | INT-612, INT-613, INT-614, INT-615, INT-616 |
| `INT-618` | #132 | Establish retention and deletion policy | task | `priority:p0` | Phase 6 – Production | H17 | G5 |
| `INT-619` | #133 | Implement artifact lifecycle enforcement | task | `priority:p1` | Phase 6 – Production | None | INT-618 |
| `INT-620` | #134 | Validate tenant and user isolation | task | `priority:p0` | Phase 6 – Production | None | INT-511 |
| `INT-621` | #135 | Validate training-data reuse controls | task | `priority:p0` | Phase 6 – Production | H17 | INT-618 |
| `INT-622` | #136 | Conduct deployment security assessment | task | `priority:p0` | Phase 6 – Production | H19 | INT-620 |
| `INT-623` | #139 | Remediate security findings | task | `priority:p0` | Phase 6 – Production | None | INT-622 |
| `INT-624` | #140 | Review production access permissions | task | `priority:p0` | Phase 6 – Production | H13 | INT-623 |
| `INT-625` | #141 | Measure cost per successful task | task | `priority:p1` | Phase 6 – Production | None | INT-608 |
| `INT-626` | #142 | Compare approved alternatives | task | `priority:p2` | Phase 6 – Production | H09 | INT-625 |
| `INT-627` | #143 | Establish sustainable operating limits | task | `priority:p1` | Phase 6 – Production | H22 | INT-626 |
| `INT-628` | #144 | Produce production readiness report | task | `priority:p0` | Phase 6 – Production | None | INT-617, INT-624, INT-627 |
| `INT-629` | #145 | Approve production release candidate | task | `priority:p0` | Phase 6 – Production | H20 | INT-628 |
| `INT-630` | #146 | Execute controlled production rollout | task | `priority:p0` | Phase 6 – Production | H12, H20 | INT-629 |
| `INT-631` | #147 | Verify production deployment | task | `priority:p0` | Phase 6 – Production | H21 | INT-630 |
| `INT-632` | #148 | Conduct post-release review | task | `priority:p1` | Phase 6 – Production | H20 | INT-631 |

## Integration — cross-repository release engineering (`INT-701`–`INT-705`)

| Programme ID | Issue | Title | Kind | Priority | Phase | Human dependency | Depends on |
|---|---|---|---|---|---|---|---|
| `INT-701` | #157 | Establish contract compatibility matrix | task | `priority:p1` | Cross-cutting | None | None |
| `INT-702` | #158 | Establish immutable release manifest validation | task | `priority:p0` | Cross-cutting | None | None |
| `INT-703` | #159 | Automate staging deployment qualification | task | `priority:p0` | Cross-cutting | H12 | None |
| `INT-704` | #160 | Automate rollback qualification | task | `priority:p0` | Cross-cutting | H21 | None |
| `INT-705` | #161 | Establish promotion approval controls | task | `priority:p0` | Cross-cutting | H20 | None |

## Notes

- Issue numbers are in creation order; G1 is #1. All issues carry canonical labels (`area:*`, `type:*`, `priority:*`, and `human:required` where a human dependency is listed).
- Project fields set on every issue: Status = Todo, Priority, Area, Kind, Phase, Human dependency (Required where a human dependency is listed, otherwise None).
- Cross-repository dependencies on Il-Divino programme IDs (`DIV-*`) and the Il-Divino-owned gate `G3` are listed in each issue's `## Dependencies` section and referenced in the table above; they are tracked on the Il-Divino repository/project, not on this board.
