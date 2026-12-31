# Contributing to Il-Conduttore

Thanks for considering a contribution. This project is small and early; the fastest way to
be useful is a focused pull request that respects the boundaries in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Set up

```bash
uv run pytest -q
uv run ruff check src tests
uv run ruff format --check src tests
```

Python 3.12+ with [`uv`](https://docs.astral.sh/uv/). No runtime dependencies are expected
beyond the standard library; adding one needs a reason in the pull request.

## Ground rules

- **Keep the core principal-independent.** `src/il_conduttore/` must not import or encode
  one principal's domain logic. Principal behaviour arrives through manifests in
  `principals/<principal>/` and explicit adapter names.
- **Respect the one-way dependency direction.** Control contracts never import execution or
  principal code; `tests/test_architecture.py` enforces the module boundaries.
- **Records are immutable.** Corrections create a new identifier with `supersedes`; never
  mutate existing records. Any behaviour change must come with the contract and version
  implications spelled out.
- **No network or real compute in tests.** Executors are deterministic simulated executors;
  tests must stay offline and fast.

## Pull requests

- One concern per pull request, with a motivation that references a research note or a
  documented decision where one exists.
- Add or update tests for behaviour changes; run the three commands above before opening it.
- Keep the diff scoped: unrelated formatting or doc rewrites belong in their own pull
  request.
- Describe the evidence you ran (commands and results) in the pull request body.
- Architecture or contract changes need a short design note in `docs/` or an issue
  discussion first, so the boundary question is answered before the code lands.

## Commit messages

Conventional commits are preferred (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`), with
a short imperative subject line.

## Reporting

- Bugs and proposals: the issue templates.
- Security problems: privately, per [`SECURITY.md`](SECURITY.md). Never in a public issue.
- Conduct concerns: see [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## Licence

By contributing you agree that your contributions are licensed under the Apache License 2.0,
as described in [`LICENSE`](LICENSE).
