# Il Divino visual hierarchy vertical slice (H29, #136)

Status: contract and deterministic fixture pipeline complete; no real model training or
benchmark has been executed (`training_executed=false`). The training recipe is a
registered contract/spec executed by a deterministic simulated executor clearly labelled
`simulated: true`.

## End-to-end investigation

The slice is implemented in `src/il_conduttore/training.py` as
`run_visual_hierarchy_slice(store, pid="il_divino")`. It uses the same generic H22, H23 and
H40 contracts as any other principal and requires **no principal-specific core change**:
`core.py`, `__init__.py` and principal data are untouched, and the slice runs unchanged for
another principal id.

The deterministic fixture pipeline records:

1. **Evidence annotation** (`evidence`) — intent, constraints, provenance and expert
   observations for visual hierarchy recognition and correction.
2. **Protected benchmark** (`benchmarks`) — held-out, controlled variations with
   legitimate disagreement, accessibility semantics as a protected behaviour and linked
   evidence ids.
3. **Adaptation recipe and checkpoint ancestry** (`recipes`, `checkpoints`, `runs`) — a
   qualified parameter-efficient recipe (objective, model/tokenizer revisions, trainable
   targets, masking, supervision accounting, optimiser, schedule, seeds, precision,
   effective data mix, environment, held-out safeguards, adapter) and a deterministic
   simulated checkpoint rooted at the foundation revision.
4. **Controlled comparison under equal budgets** (`experiments`, `trials`,
   `evaluations`) — unadapted baseline, frozen retrieval and parameter-efficient adaptation
   with equal arm budgets, declared variables, controls, seeds and held-out evaluation
   units. A primary comparison evaluates adaptation against the retrieval comparator.
5. **Conclusion and negative result retained** (`findings`) — disposition `negative`:
   retrieval is beneficial over the unmodified baseline, adaptation vs unmodified is
   inconclusive, and adaptation vs retrieval is detrimental under equal fixture budgets.
   Uncertainty intervals, limitations, fingerprints and remaining coupling are stored; the
   finding is immutable and retained.
6. **Recorded decision** (`decisions`, `capabilities`) — named capability gap
   (`missing_information`), excluded alternatives, cost/tradeoffs, retained behaviour,
   uncertainty, reconsideration conditions and a fully satisfactory non-training-only
   outcome choosing retrieval with no adaptation spend.

## Negative / inconclusive result

The fixture retains a valid negative/inconclusive result rather than only a success: the
adaptation variant does not reach the minimum useful effect against the unmodified
baseline (`inconclusive`) and underperforms retrieval under equal budgets (`detrimental`).
The recorded decision therefore chooses the non-training alternative (`non_training`,
`chosen_intervention=retrieval`). No production or confirmatory claim is made.

## Limitations and remaining coupling

- Deterministic fixture scores are not empirical model measurements; no model training,
  GPU run or human benchmark has been executed on this Mac (AGENTS.md compute policy).
- This is an exploratory investigation; a locked confirmatory evaluation with authorized
  held-out human judgements remains pending designer calibration/authorization.
- The fixture does not establish a real capability gap or preference for Il Divino;
  real execution belongs to the authorized execution boundary (e.g. matching compute and
  cost accounting under H39).

## Verification

`uv run pytest tests/test_training.py -q`

The tests cover recipe ancestry and resume compatibility, controlled experiment outcome
classification, adaptation-decision spend guard, non-training alternatives and the
vertical-slice investigation with its retained negative result and import boundary.
