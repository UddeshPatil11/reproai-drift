# ADR 001 — One local engine and one shared experiment matrix

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](../RELEASE.md).

**Status — Proposed for human review.** The request authorizes Design. [S002](../../evidence/codex-sessions/S002.md) still records PLAN review as pending. No separate approval is inferred.

## Reconciliation

| Question | Design position |
| --- | --- |
| Older [Understand](../PROBLEM.md) requires passing F guards | The human decision in S002 supersedes it. Require exact failure reproduction and stable recorded guard outcomes. Only G and successful repairs must pass every guard. |
| Two confirmations versus preliminary screen | Follow [A1–A4](../ACCEPTANCE_CRITERIA.md) provisionally. Two independent trials total per assignment. Both must pass for verification. An additional screen would require revising counts and timing. |
| Partial investigation | INCONCLUSIVE describes an uncertain assignment or invalid controls. UNRESOLVED describes interrupted or incomplete sweeps. Withhold both lists, retain individual evidence. |
| One scenario versus 8–12 | One exporter for P0. The larger suite is a P1 submission target. Require explicit approval of the concrete fixture and image before execution. |
| Timing and delivery | Day 4 is a planning checkpoint and 120 seconds a provisional measurement target. Neither is validated. |
| Portable evidence and optional AI | Export JSON for inspection. Execute only approved local fixtures. Design the planner interface now and defer model integration. |

## Decision and consequences

Adopt a modular FastAPI application with a serial worker, SQLite and a same-origin React UI. This keeps admission and recovery local at the cost of one active run and no transparent failover. Separate services and a queue add deployment work without a second consumer.

Use a fresh Docker container per trial. Reusing a process could reduce startup time but introduces shared state. Measure the actual cost before changing isolation. Require pinned inputs and an independent output guard.

Enumerate at most 64 masks and derive triggers and repairs from the same observations. Greedy elimination can miss incomparable alternatives. Exhaustive inclusion checks support non-monotone behavior within the approved domain. Neither check proves causality outside the fixture.

## First implementation task after review

Define the four-switch exporter manifest and independent expected table. Build and review the pinned local fixture. Through the constrained runner, exercise G, F and skip-only twice each. Assert the expected target and records guard separately, inspect containment and cleanup, and record actual timings. These six smoke trials are separate from a complete 32-trial investigation. Defer UI work until this contract is reliable.

See [architecture](../ARCHITECTURE.md), [API](../API_SPEC.md) and [threat model](../THREAT_MODEL.md).
