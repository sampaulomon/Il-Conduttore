# Cross-repository programme board — verification record

Programme ID `GOV-101` (issue #5). Human dependency H01 (Repository owner).

## Verified (2027-01-01, from this checkout)

- Project 5, "Il Conduttore — harness board", exists; 158 items listed
  (`gh project item-list 5 --owner <repository-owner> --limit 300`), matching the
  158 open issues and the 158 rows of `docs/roadmap/programme_issue_map.md`.
- Custom fields present: Status, Priority, Area, Kind, Phase, Human
  dependency (plus standard fields: Title, Assignees, Labels, Milestone,
  Repository, Reviewers, Parent issue, Sub-issues progress, Created, Updated,
  Closed).
- 4 project views exist (`views.totalCount = 4` via GraphQL); `docs/MASTER_PLAN.md`
  names them: All work, Roadmap board, Backlog, Release gates.
- Field distribution in the map: priority p0 77, p1 80, p2 1, p3 0; kind epic
  4, task 154; human dependency on 67, none on 91; all Status = Todo.

## Not verifiable from this checkout

Permissions / who holds write access and project ownership (H01). That is a
Repository-owner decision, not observable from repository files.

## Decision required

H01 (Repository owner) to confirm write permissions and project ownership on
#5. Until then the board is usable for tracking but not confirmed as
appropriately permissioned.
