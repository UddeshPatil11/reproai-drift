# ReproAI Drift · local configuration debugging

**A checkout can report success without collecting payment.** ReproAI Drift changes configuration flags in isolation, measures the target and payment guards independently, and returns every inclusion-minimal repair verified in the tested space. The developer chooses which behavior to keep.

![Checkout with two verified alternatives and one rejected workaround](evidence/release-S008/02-frontier.png)

**S012 validation.** Candidate `b21a2b5` passed 51 Python tests and both Chrome demonstrations. The mobile check accounts for scrollbar space. See the [validation record](evidence/codex-sessions/S012.md), [visible replay](evidence/release-S012/visible/verification.json) and [headless replay](evidence/release-S012/headless/verification.json). The [earlier clean-clone review](evidence/codex-sessions/S008.md) covers the original release.

## Review in three steps

1. Inspect the [rejected workaround](evidence/release-S008/03-false-fix.png). Ignoring the mismatch suppresses the error. The ledger still fails the one-capture and correct-total checks. Turning off the coupon or turning off express checkout independently restores correct payment.
2. Check the stored evidence without Docker or third-party packages. From the root, run `py -3.12 -I scripts/review_evidence.py`. The separate implementation checks configuration assignments, repeated observations, both minimal families and comparison exports. See the [review scope](docs/SECURITY_REVIEW.md).
3. For live execution, follow [Windows setup](README.md#windows-setup) and the [demo guide](docs/DEMO.md). Run `.\.venv\Scripts\python.exe -m scripts.demo --show`. The flow performs 16 original and 16 fresh replay trials, tests the workaround and compares results. The benchmark tab shows saved measurements. It does not rerun the suites.

## What was measured

| Evidence | Scope | Result |
| --- | --- | --- |
| [Checkout parent](evidence/demo-S007/parent.json) and [replay](evidence/demo-S007/child.json) | Eight configurations per investigation | Two minimal repairs, one rejected workaround, zero normalized replay differences |
| [Payment suite](docs/BENCHMARK_REPORT.md) | Ten synthetic cases, two sweeps, 216 trials | 15/16 exact repair families on scorable runs. Four expected unresolved cases and one unexpected timeout across all 20 investigations |
| [Allocation suite](docs/RELIABILITY.md) | Three synthetic cases with four to six factors, two sweeps, 448 trials | 6/6 exact repair families, 40/40 expected alternatives across repeats, zero timeouts |

The two suites query shared observations to compare configuration diff, single-factor probing, delta debugging and exhaustive search. This favors exhaustive enumeration on complete-family metrics. It also makes its higher query cost visible. The six-factor scenario took 149.078 and 152.735 seconds. These are single-host experiments, not estimates of production performance.

## How the system works

DriftScan compares two snapshots. CausalLab first confirms a working control and the exact failing signature. It runs fresh containers for both attempts at every assignment. GuardCheck labels target and regression outcomes separately. Repair Frontier checks all proper subsets in both directions. Incomplete coverage withholds exhaustive claims. BugDNA stores evidence and compares replays by configuration, attempt and check.

The local UI uses React, TypeScript and Tailwind. A single FastAPI process owns the SQLite history and serial worker. Only the approved checkout can run from the dashboard. All fixtures are synthetic. No paid key, remote execution, automatic code changes or runtime AI is required.

## Evidence map

- [Release history and implemented API](docs/RELEASE.md) · [Security and reproducibility review](docs/SECURITY_REVIEW.md)
- [S006 JSON](evidence/driftbench-S006.json) · [S006 CSV](evidence/driftbench-S006.csv) · [S007 JSON](evidence/driftbench-S007.json) · [S007 CSV](evidence/driftbench-S007.csv)
- [Independent checker](scripts/review_evidence.py) · [Demo artifact hashes](evidence/demo-S007/verification.json) · [Session records](evidence/codex-sessions)

This package is prepared for local review. No external submission or public deployment is implied.
