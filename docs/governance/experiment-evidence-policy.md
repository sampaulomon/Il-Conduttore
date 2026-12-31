# Experiment evidence policy

Programme ID `GOV-107` (issue #9). No human dependency. Published as the
standing policy; deviations require a change record under
`change-and-release-approval.md`.

## Compliant evidence criteria

An experiment result is compliant only if all of the following are recorded:

1. **Inputs pinned** — dataset / prompt / baseline versions, and the exact
   configuration used, recorded with hashes where artefacts exist.
2. **Environment recorded** — compute provider under
   `compute-provider-policy.md`, and (for generation) that access was via
   ProxyCLIAPI through environment variables.
3. **Reproducibility** — the result can be regenerated from the recorded
   inputs and configuration, or the reason it cannot is stated.
4. **Classification** — evidence is classified Documented / [INFERENCE] /
   Unverified, following the terminology in
   `docs/assessments/2027-01-01_independent_assessment.md` §2.1. Unverified
   claims must not be presented as measured results.
5. **No prohibited compute** — results produced by training, quantization,
   local model downloads or local generation benchmarks are not compliant
   evidence for this programme.

## Quarantine rules

- Evidence failing any criterion above is **quarantined**: retained, labelled
  `quarantined`, and excluded from gate decisions, scope claims and release
  notes until re-produced under compliant conditions.
- Quarantine is lifted only by re-running under compliant conditions or by a
  recorded gate-owner decision accepting the limitation explicitly.
- Producing quarantined evidence is not itself a defect; using it as if
  compliant is. Findings from quarantined runs may be mapped to issues as
  hypotheses only.
- The assessment evidence boundary in
  `docs/assessments/2027-01-01_independent_assessment.md` (header:
  documentation-only, no independent code inspection or execution) is the
  reason this policy exists: prior claims must be re-verified, not inherited.
