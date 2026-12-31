# Security Policy

## Supported versions

Il-Conduttore is pre-1.0 (`0.1.x`). Only the latest commit on `master` receives security
fixes.

## Reporting a vulnerability

**Do not open a public issue for a security problem.**

Use GitHub's private vulnerability reporting: go to the repository's **Security** tab and
choose **Report a vulnerability**. The report stays private between you and the maintainer
until a fix is published.

Please include:

- the affected version or commit, and the module or contract involved;
- a minimal reproduction (a failing test or short script is ideal);
- the impact you believe it has, and any deployment profile it assumes.

You can expect an acknowledgement within a few days. Please allow time for a fix before
disclosing publicly.

## Scope

Security-relevant areas of this repository are the control-plane contracts and their
guarantees, as listed in [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md):

- store integrity: safe identifiers, path containment, content addressing, immutability
  (`Conflict` on overwrite) and canonical JSON;
- principal isolation: data stays in principal-scoped subtrees and crosses into `shared/`
  only through an explicit release;
- authority boundaries: privileged actions never import principal-supplied code, and
  capability/permission checks cannot be bypassed through a manifest;
- release and promotion paths: a recorded decision cannot be forged or skipped;
- extension handling: declared adapters only, unsupported parameters rejected.

The threat model states explicitly which claims are **not** supported. Reports that assume
an unsupported deployment profile are still welcome, but say so in the report.

## Out of scope

- Vulnerabilities in third-party tools used to develop the project (report those upstream).
- Findings that require the repository's own test fixtures to be modified to trigger.
- Anything needing a live service, credentials or network access — this package is
  stdlib-only and offline.

## What we will not do

We will never ask you to send credentials, tokens or private data in an issue, a pull
request or a test case. Redact them before reporting.
