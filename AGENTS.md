# AGENTS.md — working in Il-Conduttore

Il-Conduttore is a principal-independent research harness. It owns the harness contracts,
architecture, principals, migration adapters, research notes, and harness tests. Principal
implementations live in their own repositories and are registered through manifests under
`principals/`.

## Commands

- `uv run pytest -q` — unit and architecture checks.
- `uv run ruff check src tests` — static checks.

## Code graph (CodeGraph)

This repository uses a local CodeGraph index in `.codegraph/` for code navigation.
`codegraph init -y .` builds it; the index database is local and git-ignored (only
`.codegraph/.gitignore` is meant to be tracked).

At the start of every session or task:

```bash
codegraph sync      # fold in edits since the last index
codegraph status    # files / nodes / edges, index health
```

Then use `codegraph context "<task>"` and `codegraph query <symbol>` before resorting to
`grep`. Run `codegraph sync` again after a pull, a branch switch, or large edits. If
indexing is blocked, run `codegraph unlock`; rebuild from scratch with `codegraph index`.

| Command | Use |
|---|---|
| `codegraph context "<task>"` | Relevant symbols, relationships and code blocks for a task |
| `codegraph query <symbol>` | Locate a symbol |
| `codegraph explore <area>` | Symbols and call paths for a region in one shot |
| `codegraph node <name\|file>` | Source with line numbers plus dependents |
| `codegraph callers <symbol>` / `callees <symbol>` | Direct call relationships |
| `codegraph impact <symbol>` | What a change touches; run before changing a shared symbol |
| `codegraph affected <files...>` | Test files implied by changed sources |
| `codegraph files` | Indexed file structure |

Rules:

- Use CodeGraph before grep when orienting in the codebase.
- Run `impact` and `callers` before changing a shared symbol.
- Run `affected` after edits to choose tests.
- Use the CLI as the integration here; `codegraph install` can also register MCP tools for
  supported agents.

## Layout and boundaries

- `src/il_conduttore/` — control-plane contracts and registries; no principal-specific
  domain logic.
- `principals/` — principal manifests, ontologies and policies.
- `docs/` — architecture, threat model, compatibility, baseline, migration, vertical slice;
  see `docs/README.md` for the annotated index.
- `docs/research/` — harness platform research notes, indexed in
  `docs/research/README.md`.
- `src/il_conduttore/migration.py` and `src/il_conduttore/baseline.py` contain adapters
  scoped to principal manifests.

Harness platform research lives in `docs/research/`; principal projects keep their own
research and training pipelines.
