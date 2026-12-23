# ReproAI Drift — Product requirements

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

PLAN draft for human review. The human decisions recorded in [S002](../evidence/codex-sessions/S002.md) supersede the pending review, baseline guard rule and single-fixture scope in [Understand](PROBLEM.md). [Engineering instructions](../AGENTS.md) apply throughout.

## User decision

A developer compares a working configuration G with a failing configuration F on the same program and data. They need to know which changes reproduce the intended failure, which alternatives restore the operation, and which apparent fixes sacrifice required behavior. A test engineer must be able to inspect and independently repeat the evidence. Explanations apply only to the tested settings, inputs and guards.

## P0 — required for a working MVP

| ID | Capability | Required behavior |
| --- | --- | --- |
| R1 | DriftBench and DriftScan | Select the approved synthetic exporter. Show both configurations and the 1–6 independently controllable differing keys. Admit only declared values and fixed workload versions. Reject coupled or invalid inputs before execution. |
| R2 | CausalLab | Check controls first. G must pass the target and every required guard. F must reproduce the exact intended signature. Record each F guard separately, including failures. A failed F guard alone never invalidates F. |
| R3 | Controlled experiments | Enumerate every subset S of keys switched from F to G. Use each control once in the matrix. Fix image, inputs, check versions, seed and locale. Run in fresh isolated state and collect all guards even after target failure. |
| R4 | GuardCheck | Apply the decision rules below. Display failed guard names and distinguish a newly broken guard from one already failing in F. Require every guard to pass for any repair. |
| R5 | Counterfactual investigation | Starting from G, find inclusion-minimal sets switched to F that reproduce the exact signature, irrespective of ordinary guard failures. Reuse the matrix by taking the complement of S. Show matched observations differing by one key. |
| R6 | Repair Frontier | Starting from F, retain verified repairs with no verified proper subset. Show each change, its reversal and the target and guard differences. Include larger incomparable alternatives. Order by size then stable key names. |
| R7 | BugDNA | Persist immutable inputs, control roles, fixture, image and check identities, per-trial observations, reasons and coverage in SQLite. Recompute both lists offline. Rerun separately against the approved pinned workload and report differences by configuration and check. Preserve the original. |
| R8 | Local workflow | Start an investigation, see progress and both controls, inspect alternatives and rejected fixes, reopen after restart and request replay from one local results view. Never apply changes. |

## Evidence rules

Proposed counting convention for review — two independent executions per configuration, including controls. For a repair both executions must independently confirm target and guard success. No preliminary screening run is counted separately. Never count a cached observation as a second confirmation. Compare structured check results and signature, excluding timing and incidental logs.

| Evidence | Classification |
| --- | --- |
| Two matching intended target failures with recorded guard verdicts | Target reproduced |
| Two matching target passes with every required guard passing | Verified repair after controls validate |
| Two matching target passes with a required guard failure | Rejected workaround |
| Unstable outcomes, timeout, unrelated failure, missing verdict, invalid report or infrastructure error | INCONCLUSIVE with reason |

An invalid or inconclusive control stops investigation. A missing guard verdict represents insufficient evidence, distinct from an observed failing assertion. For other incomplete runs, label the investigation UNRESOLVED and show observed results with conclusive count over expected count. Individual verified repairs may be shown without minimality claims. Publish both exhaustive lists only after every expected configuration is conclusive. Compare all proper subsets because adding changes can reverse success. A complete valid matrix always contains G as a successful configuration.

## Non-functional requirements

- **N1 — Local operation.** Python 3.12, FastAPI, Pydantic, SQLite, Docker and a locally bundled React, Vite, TypeScript and Tailwind UI. After setup with cached images, operate offline without credentials, paid APIs, telemetry or remote assets. No AI dependency or model verdicts.
- **N2 — Execution boundary.** Bind to loopback, validate Host, enforce same-origin access and require a session token for mutations. Resolve approved local IDs only. Reject executable input, arbitrary images, paths, environment overrides and unknown fields. Treat reports and saved data as untrusted. Revalidate approval on replay.
- **N3 — Containment.** Fixed argument list and entrypoint, no shell interpolation. No network, host mounts, Docker socket, privilege escalation or host secrets in trials. Run non-root with dropped capabilities, read-only root, bounded scratch, CPU, memory, processes, output and time. Fail closed if limits cannot be applied. Remove only owned containers. Store and display only allowlisted diagnostics.
- **N4 — Reliability.** One serial investigation at a time. Preserve completed observations across interruption. Mark interrupted work unresolved on restart. Missing pinned dependencies make replay unavailable. Never substitute a newer image.
- **N5 — Performance.** Proposed warm-image exporter target of 120 seconds per complete investigation on a documented machine. Measure separately from correctness. No runtime result is available.

## P1 — final submission target

Expand DriftBench to **8–12 total approved scenarios**, including the exporter. Cover distinct failure mechanisms, interactions, bypasses and evidence gaps with independently specified expected outcomes. Provide a per-scenario expected versus observed summary. This is a delivery target beyond the initial slice. Report any shortfall. Dashboard refinements come last.

General project ingestion, automated remediation, parallel workers, hosted execution and AI planning are outside this plan. See [roadmap](ROADMAP.md) and [acceptance gates](ACCEPTANCE_CRITERIA.md).
