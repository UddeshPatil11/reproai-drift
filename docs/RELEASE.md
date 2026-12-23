# S008 release crosswalk

ReproAI Drift is a local, synthetic demonstration of counterfactual configuration debugging. It answers two questions from the same matrix. Which minimal changes from a working baseline reproduce the target failure? Which minimal changes from failure restore the target and every required guard?

## History and review

The original documents are preserved as dated-by-stage design records. Their pending-review statements describe the time of writing. S008 adds navigation notices and records earlier untracked material in the current history. No commits were backdated or rewritten.

| Evidence | Git history | Decision and status |
| --- | --- | --- |
| [Understand](PROBLEM.md), [S001](../evidence/codex-sessions/S001.md) | d081677, 41452a6 | Approved with corrections recorded in [S002](../evidence/codex-sessions/S002.md). A stable failing guard on F is allowed. |
| [Requirements](PRD.md), [schedule](ROADMAP.md), [criteria](ACCEPTANCE_CRITERIA.md) | Added to Git during S008 | PLAN proposals. No separate sign-off is inferred. |
| [Architecture](ARCHITECTURE.md), [API](API_SPEC.md), [threat model](THREAT_MODEL.md), [ADR](decisions/001-core-architecture.md), [S003](../evidence/codex-sessions/S003.md) | Added to Git during S008 | DESIGN proposals. Human authorization for S004 established the bounded checkout slice. |
| [S004](../evidence/codex-sessions/S004.md) | 91e0967 | Conditional approval of the CLI and three-factor checkout. |
| [S005](../evidence/codex-sessions/S005.md) | d8563b6 | Human approval of the local application, followed by a manually reviewed checkout. |
| [S006](../evidence/codex-sessions/S006.md) | f31b7bb | Approved replay and ten-scenario comparison. |
| [S007](../evidence/codex-sessions/S007.md) | af41ae7 | Approved reliability work, three additional scenarios and demo. |
| S008 | Current release records | Human review pending. No external publication or submission is implied. |

## Implemented behavior

- **A1–A4.** One approved checkout is executable through the API. It replaces the proposed exporter. Three independent flags give eight assignments and sixteen fresh trial executions. G requires all passes. F requires the intended failure and stable recorded guards. Masks 1 and 2 repair the checkout. Mask 4 suppresses the symptom and fails both payment guards. The earlier 32-trial exporter target does not describe the shipped fixture.
- **A5–A6.** Exhaustive results require conclusive coverage. The two baseline roles, partial evidence and non-monotone subset rules are in [CausalLab](../backend/app/causallab.py), [GuardCheck](../backend/app/guardcheck.py) and [Repair Frontier](../backend/app/frontier.py). Partial results do not establish minimality.
- **A7–A9.** One FastAPI process serves the built UI on the same loopback origin. SQLite stores runs, per-trial observations, snapshots, completion digests, replay links and provenance. Verdicts are stored in the terminal result and checked on complete export and replay. Interrupted work becomes UNRESOLVED. Possible leftover containers require confirmed absence before admission resumes. No arbitrary project or evidence uploads execute.
- **A10.** The 120-second figure was an exporter planning target. The [checkout demo](DEMO.md) and [measured runtimes](RELIABILITY.md) cover different workloads. No universal latency promise or completed reverse-order exporter test is claimed.
- **A11.** The initial target was 8–12 scenarios. S006 delivered ten, followed by the authorized S007 extension to thirteen across two suites. The additional scenarios are CLI benchmarks and dashboard evidence, not remotely selectable workloads. Keep suite denominators separate.
- **Deferred.** Runtime AI, untrusted workloads, production diagnosis and automatic patch application remain outside this release.

## API and evidence differences

The current implementation is [main.py](../backend/app/main.py), [contracts.py](../backend/app/contracts.py) and [store.py](../backend/app/store.py). The design spec is not an exact wire reference. All paths below follow /api/v1.

| Request | Actual result |
| --- | --- |
| GET /session with bootstrap header | In-memory token for the local UI |
| GET /health, /fixtures, /runs | Service status, approved checkout and local history |
| POST /runs | Strict checkout ID only. Returns 202 with id and Location. |
| GET /runs/{id} | RUNNING or terminal record with live trials and nullable result. Terminal states are COMPLETE, INCONCLUSIVE and UNRESOLVED. |
| GET /runs/{id}/bugdna | Terminal evidence attachment. Complete records require verification. |
| POST /runs/{id}/replays | Empty JSON object. Requires a compatible verified local parent. Returns a new child ID. |
| GET /runs/{id}/comparison | MATCH, DIVERGED or INCONCLUSIVE with per-mask differences. |
| GET /benchmarks/{format}, /benchmarks/wide/{format} | Recorded S006 and S007 evaluations in json or csv. |

Session bootstrap needs the custom header. Other API requests require the token. POST requires the exact local origin. The hardcoded normal origin is http://127.0.0.1:8765. The isolated demo configures a separate temporary loopback origin. HTTP errors use FastAPI detail fields. Read-only file verification does not launch containers.

## Evaluation boundaries

Read the [original measurements](BENCHMARK_REPORT.md) and [wide evaluation](RELIABILITY.md) alongside the data. Baselines use paired queries over already measured Docker outcomes. Summed query times are not independent application timings. Recorded data is unsigned. Recompute or compare with trusted published digests before relying on it. The repository does not establish production performance, multi-host portability or independent human certification.
