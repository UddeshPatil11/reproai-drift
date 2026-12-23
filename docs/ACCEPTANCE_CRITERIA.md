# Acceptance criteria and verification strategy

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

All cases below are planned. None is a measured result. The [PRD](PRD.md) defines priorities. A1–A10 are P0 gates. A11 is the P1 submission target.

## P0 checks

| ID | Requirement and method | Pass condition |
| --- | --- | --- |
| A1 | R1, R3 — Pytest enumeration | For each n from 1 to 6, produce exactly 2^n distinct assignments, two fresh executions each including controls, at most 128 executions for six keys. Unchanged keys stay fixed. Reject zero, seven, duplicate, coupled or unsupported differences before launch. |
| A2 | R2 — control integration | G target or guard failure, missing control evidence or wrong F signature stops before any other configuration and records INCONCLUSIVE. Exact F failure with a stable failing guard proceeds and displays that guard separately. |
| A3 | R3, R4 — classification | One successful run alone never verifies a repair. Two independent all-pass runs verify it. Two matching target passes with a failed guard reject it by guard name. Distinguish inherited failures from new regressions. Assert distinct trial identities and fresh scratch state. |
| A4 | R5, R6 — exporter in Docker | Match the independent oracle below for all 16 assignments and 32 trials. Show each minimal repair against its one-key reversal. Label starting baseline and direction for both lists. |
| A5 | R5, R6 — algorithm tables | From G, if A and B together reproduce regardless of C, return only AB. From F, if only A, BC and ABC succeed, return A and BC. If only A and ABC succeed, return only A even though every immediate subset of ABC fails. Letters denote sets of switched keys. |
| A6 | R2–R6, N4 — fault injection | Separately inject disagreement, timeout, missing check, unrelated failure, malformed report and crash in a non-control assignment. Each marks that assignment INCONCLUSIVE with a reason and the run UNRESOLVED. Show coverage below 100% and neither exhaustive list. Preserve independently verified repairs without minimality labels. |
| A7 | R7, N4 — storage and replay | Recompute both lists from SQLite without launching trials. Independently rerun offline and compare every normalized check. Alter one check in a test copy and locate its assignment and check name. Preserve the original. Missing image or revoked approval prevents execution. Interrupt a run and restart to verify partial evidence, unresolved status and owned-container cleanup. |
| A8 | R8, N1, N4 — manual local workflow | With network disconnected and API keys absent after setup, start the exporter, inspect progress, compare controls and repairs, identify the rejected guard, reopen after restart and replay. A concurrent start cannot launch a second worker. |
| A9 | N2, N3 — API and Docker integration | Invalid Host, cross-origin mutation, missing token, unknown ID, command, path, image or environment override yields zero launches. Inspect actual Docker settings against every N3 restriction. Force timeout and oversized output, verify bounded diagnostics and zero leftover owned containers. Confirm a synthetic secret sentinel is absent from trial environment, logs, UI and SQLite. |
| A10 | N4, N5 — repeatability | Three fresh complete exporter investigations give identical normalized outcomes and ordered lists. Reverse non-control order in a separate test and get the same result. Record machine, Docker version, image identity and each wall time. Report each miss of the proposed 120-second warm-image target for review. Repeatability is mandatory even if the timing target changes. |

## Independent exporter oracle

Use the [Understand fixture](PROBLEM.md) with four switches from F toward G. Define S as skip on error enabled, C as compression disabled, W as new writer disabled and M as compatibility enabled. Check actual records independently of the exit status.

| Changes from F | Expected target | Expected records guard | Assignment count |
| --- | --- | --- | --- |
| None | Intended encoding error | Pass via fallback | 1 |
| S alone | Pass | Fail, records missing | 1 |
| Any set containing C, W or M | Pass | Pass | 14 |

The minimal repairs are C, W and M individually. From G, only reversing all four settings reproduces the signature. The guard result on F is fixture-specific. A2 separately exercises a failing F guard.

## A11 — P1 DriftBench breadth

Target 8–12 approved scenarios in total. Candidate cases for the first eight are the exporter, a two-key trigger with an irrelevant flag, a single-key boundary, unequal-size incomparable repairs, non-monotone success, a failing F guard restored by a second change, a six-key interaction and an unrelated error that blocks completeness. Each needs a distinct behavioral oracle, versioned inputs, expected controls, guard outcomes, expected minimal sets or unresolved reason, and a recorded comparison with execution. Count a case only after independent replay matches its expected normalized observations. Report attempted, matched, failed and unrun cases separately. Unit tables alone do not count.

## Evidence and release decision

Run Pytest unit and API checks in GitHub Actions on changes. Exercise real Docker controls, containment and replay on a documented Docker-capable host. Record skipped checks as unverified. Build the TypeScript UI and retain a manual workflow checklist. For each gate record revision, command or steps, expected versus actual outcome and sanitized evidence location. Keep expected data independent of the search implementation.

P0 sign-off requires all mandatory checks, setup documentation and independently reproducible evidence. Review timing misses explicitly. Report P1 breadth separately and request human review for any shortfall. No synthetic expected value may be reported as an observation.
