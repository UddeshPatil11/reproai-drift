# ReproAI Drift — system design

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

Proposed for review. [ADR 001](decisions/001-core-architecture.md) reconciles the planning record. [Contracts](API_SPEC.md) and [security boundaries](THREAT_MODEL.md) define the interfaces. The first milestone is one real exporter investigation on a local machine without API keys.

## System boundary

```mermaid
flowchart LR
  UI[React results view] -->|same origin| API
  subgraph Host["Single Python 3.12 process"]
    API[FastAPI and Pydantic] --> Scan[DriftScan]
    Scan --> Lab[CausalLab serial worker]
    Lab --> Runner[Local Docker adapter]
    Lab --> Guard[GuardCheck]
    Guard --> RF[Repair Frontier]
    API --> DNA[BugDNA]
    Plan[Optional local planner] -. order only .-> Lab
  end
  Registry[Approved fixture registry] --> Scan
  Runner -->|create inspect start remove| Trial[Fresh isolated trial]
  Trial -->|bounded report| Guard
  Lab --> DB[(SQLite)]
  DNA --> DB
  DNA --> RF
  DNA --> File[Portable JSON]
  Bench[DriftBench test harness] --> Lab
  Bench --> Oracle[Independent expected outcomes]
```

One FastAPI process serves the built UI and owns one serial worker thread. Request handlers never wait for a full experiment. The worker opens its own SQLite connection. A transaction reserves the run before notification. No broker, distributed scheduling, separate AI service or live socket is needed. A single local instance holds an exclusive application lock before recovery.

## Proposed layout

```text
backend/
  app/
    main.py            lifecycle, loopback HTTP, static UI
    api.py             admission, reads, replay and download
    contracts.py       strict Pydantic models
    driftscan.py       registry validation and assignments
    causallab.py       control gates and serial orchestration
    runner.py          sole Docker adapter
    guardcheck.py      normalization and two-trial classification
    frontier.py        pure subset analysis in both directions
    store.py           SQLite transactions and recovery
    schema.sql         initial schema
    bugdna.py          export, recomputation and comparison
    planner.py         deferred optional ordering
  tests/               unit, API and Docker integration
frontend/
  src/
    App.tsx            selection, history and polling
    api.ts             typed fetch and error handling
    types.ts           API response types
    components/        Controls, Coverage, Alternatives, Evidence
benchmarks/
  exporter/            approved manifest, fixed data, image recipe and checks
  expected/            test-only oracles outside the trial image
  driftbench.py        scenario driver and comparator
```

Use React, Vite, TypeScript and Tailwind. Poll the active run once per second, stop at terminal state and reload history after restart. Render initial and changed values, guard names and matched evidence. Never infer verdicts in the browser.

## Experiment lifecycle

```mermaid
stateDiagram-v2
  [*] --> QUEUED: validate and reserve
  QUEUED --> CONTROLS: worker claims run
  CONTROLS --> INCONCLUSIVE: invalid control
  CONTROLS --> RUNNING: G and F valid
  RUNNING --> COMPLETE: full conclusive matrix
  RUNNING --> UNRESOLVED: gaps after sweep
  QUEUED --> UNRESOLVED: interruption
  CONTROLS --> UNRESOLVED: interruption
  RUNNING --> UNRESOLVED: interruption or unsafe runner
  COMPLETE --> [*]
  UNRESOLVED --> [*]
  INCONCLUSIVE --> [*]
```

1. **DriftScan** loads an approved manifest by ID. Require identical key sets, equal fixed inputs, and one to six independent binary differences. Check the declared independence constraint and validate all assignments against allowed combinations before launch. Reject coupled keys. A declaration cannot prove physical independence. Fixture review must establish it.
2. Sort differing keys lexically. Bit i selects G instead of F at key i, least significant first. Zero is F and U = 2^n − 1 is G. Snapshot the ordered keys, controls, limit profile, check definitions and immutable workload identities.
3. **CausalLab** runs G then F, twice each. Stop at the first invalid control. G requires all passes. F requires the exact target signature and complete stable guard observations. Failed F guards are allowed. Until both controls validate, show observations only. Never rerun controls as additional candidates.
4. Run remaining masks by population count then changed key names. Each pair uses two distinct containers and empty scratch directories with identical fixed data, seed, locale and clock inputs. No cache, retry-until-pass or separate screening. Continue after a local trial error if cleanup and containment are confirmed. Abort if execution is unsafe.
5. **GuardCheck** collects all guards independently of the target. A trusted fixture harness captures the expected domain exception, checks the actual output and emits one report. Harness exit zero means report delivery, not target success. A crash, nonzero harness exit, unrelated signature, missing or duplicate check, timeout, excess output or invalid report yields INCONCLUSIVE. Preserve only safe reason codes.
6. Compare the pair by target, signature and guard map sorted by ID. Ignore duration, container identity and timestamps. Any invalid trial or disagreement yields INCONCLUSIVE. Matching intended failures yield REPRODUCED. Matching target passes with failed guards yield REJECTED. Split failed guards into intersection with F failures (inherited) and difference (new). Two all-pass trials yield VERIFIED after controls validate. G participates as a repair.
7. Publish both lists only for COMPLETE. Count conclusive assignments separately from attempted assignments. An incomplete sweep retains verified observations without minimality claims. An interrupted pair cannot qualify. Terminal runs never resume in place.

## Repair Frontier and counterfactuals

Build two families from the same matrix. Repairs use masks with VERIFIED outcomes. Triggers use U XOR mask for each REPRODUCED row, expressing changes from G toward F. Guard failures alone never reproduce the signature.

For each family keep x exactly when no other member y satisfies (y AND x) = y. Compare all proper subsets, including non-adjacent ones. For example, if A and ABC alone succeed, ABC is excluded despite AB, AC and BC failing. At most 64 masks make pairwise checks practical. Sort survivors by cardinality then key names. For each member toggle each included bit back toward its starting baseline and link the two observed rows. Show which checks change. Necessity is conditional on the other settings, workload and tests.

## SQLite v1

Use foreign keys on every connection, short write transactions, a bounded busy timeout and user_version 1. UUIDs and UTC instants are TEXT. JSON fields are validated against [contracts](API_SPEC.md) on write and read. Store the database in a private application data directory.

| Table | Columns and constraints |
| --- | --- |
| runs | id TEXT PK, parent_id TEXT nullable FK runs.id, snapshot_json TEXT, n INTEGER CHECK 1–6, state TEXT constrained to diagram, reason TEXT nullable, created_at TEXT, ended_at TEXT nullable |
| assignments | run_id TEXT FK runs.id, mask INTEGER CHECK 0–63, ordinal INTEGER, PK (run_id, mask), UNIQUE (run_id, ordinal) |
| trials | id TEXT PK, run_id TEXT, mask INTEGER, attempt INTEGER CHECK IN (1,2), outcome_json TEXT, elapsed_ms INTEGER nonnegative, UNIQUE (run_id, mask, attempt), composite FK to assignments |
| active | slot INTEGER PK CHECK slot=1, run_id TEXT UNIQUE FK runs.id, trial_id TEXT nullable, container_name TEXT nullable |

All columns required unless marked nullable. Index runs by creation time and parent. Reserve slot, insert run and all 2^n assignments atomically with BEGIN IMMEDIATE. Enforce mask below 2^n and exact ordinal permutation in the application. A competing reservation rolls back. Persist a random trial ID and owned name before Docker creation. After cleanup, append the observation and clear that marker atomically. Never hold a transaction while Docker runs. On cleanup failure preserve the marker and block launches until reconciled.

Recompute classifications and lists from immutable trial rows on read under one consistent snapshot. Do not persist a second editable verdict. Finalize state and release slot together after coverage validation. On restart reconcile the marker against installation, run and trial labels, remove only a confirmed owned container and close stranded work as UNRESOLVED. Fail closed on uncertain ownership, unavailable storage or unknown schema. Preserve evidence, never silently reset the database.

## BugDNA and DriftBench

BugDNA exports a terminal run as versioned, self-contained observation JSON. A reviewer can recompute both lists from the snapshot and observations without Docker. Independent execution needs the matching approved fixture and pinned image. Replay creates a child run with fresh trials, preserving the parent. Compare by mask and check, including missing observations and changed list membership. No uploaded evidence can start execution.

DriftBench calls the same engine with an approved fixture ID. Keep expected behavior outside the engine and image. For the exporter, independently read and compare records with fixed expected data even when encoding fails. The fallback writes records while reporting the error. Skipping the write suppresses the error and breaks the guard. The [A4 oracle](ACCEPTANCE_CRITERIA.md) predicts 16 assignments, 32 trials, three singleton repairs, one rejected bypass and one four-key trigger. These are expectations only. Check every row, rerun and report mismatches before counting a scenario toward 8–12. Use Pytest and GitHub Actions for pure and API tests, plus real local Docker checks for isolation and replay.

## Optional planner

Deferred and off by default. After controls, a future local model may rank remaining mask IDs using only public key IDs and normalized control statuses. Validate a complete permutation under the Plan contract before scheduling. Record the accepted order. On timeout, malformed output or absence use canonical order. Never change controls, confirmation count, coverage, commands or verdicts. Replay uses recorded validated order without model access.
