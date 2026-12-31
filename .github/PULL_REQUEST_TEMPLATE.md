## What and why

<!-- One or two sentences: what changes and which problem or contract it serves. -->

## Checks run

- [ ] `uv run ruff check src tests`
- [ ] `uv run ruff format --check src tests`
- [ ] `uv run pytest -q`

## Boundaries

- [ ] No principal-specific logic added to `src/il_conduttore/`.
- [ ] One-way import direction respected (control never imports execution or principal).
- [ ] Records stay immutable; corrections supersede rather than overwrite.
- [ ] No network access or real compute in tests.

## Contract and compatibility impact

<!-- Schema version change? Migration record? Capability entry? "None" is a fine answer. -->

## Evidence

<!-- Commands and results that show the change works. -->
