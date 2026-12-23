# Seven-day implementation roadmap

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

Proposed for one developer after Design review. Days are work estimates, not elapsed history. Assume local Python 3.12, Node tooling, Docker and an approved fixture image can be prepared on day one. Offline use begins after setup. GitHub Actions is a verification channel only.

## Dependencies and daily exit checks

| Day | Depends on | Work and exit check |
| --- | --- | --- |
| 1 | Approved scope and design | Define exporter inputs, signature, independent output guard and expected matrix before running it. Establish Pytest and GitHub Actions checks. Exercise an isolated trial, inspect limits and measure startup. Stop execution work if containment fails. |
| 2 | Safe runner and expected matrix | Implement DriftScan, control validation, normalized outcomes and GuardCheck. Exercise G, F, a failing F guard, missing evidence and the skipped write. Pass A1–A3 on focused tests. |
| 3 | Stable observations | Enumerate configurations, compute both directions and record BugDNA observations in SQLite. Run the exporter end to end through the engine. Check A4–A6 and verify that a partial matrix cannot publish exhaustive lists. |
| 4 | Persisted investigation | Connect a minimal FastAPI workflow and one React view. Start, poll, inspect, reopen and replay the exporter offline. Demonstrate the false fix and alternative repairs in the UI. This is the vertical slice checkpoint. |
| 5 | Working slice | Test offline replay, restart, invalid input, containment and cleanup. Run the repeatability and timing protocol. Fix P0 defects before expanding. Record actual A1–A10 evidence and any gaps. |
| 6 | P0 passes | Reuse the fixture harness for seven additional small scenarios toward eight total. Write independent expectations first. Run in batches and investigate discrepancies. If P0 slips, spend this day on P0 and record the revised scenario forecast. |
| 7 | Available validated fixtures | Rerun release checks, reconcile expected and observed evidence, verify setup instructions and record limitations. Attempt scenarios 9–12 only with spare capacity. Polish the dashboard only after evidence review and the eight-scenario target. |

## Scope and risk decisions

- The critical path is safe execution → valid controls → conclusive observations → both minimal lists → saved evidence → local inspection and replay. No dashboard work should block this path.
- The exporter needs 32 trial launches under the proposed two-run convention. At 120 seconds the total budget averages 3.75 seconds per launch including orchestration. Measure early. If startup dominates, investigate image size and fixed overhead. Preserve fresh state and both confirmations.
- Seven extra scenarios in one day is ambitious. Prefer small two- or three-key cases with shared infrastructure and distinct checks. At three keys, seven complete cases add 112 launches per suite pass. This is arithmetic, not a throughput estimate. Escalate a forecast shortfall for human review rather than counting cosmetic variants.
- Hidden state, weak guards and Docker availability threaten confidence. Use reverse-order checks, an independent output assertion and explicit unavailable states. Do not fall back to host execution.
- At each checkpoint record genuine incremental commits, actual commands, environment, outcomes, open issues and review decisions. Record model and effort only when available. Missing evidence stays unverified. Major changes require approval.

[Requirements](PRD.md) · [Test and release gates](ACCEPTANCE_CRITERIA.md)
