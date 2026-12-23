# Local REST API and Pydantic contracts

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

Proposed v1. FastAPI serves the built UI and /api/v1 on one loopback origin. JSON uses UTF-8, snake_case and strict Pydantic v2 models. Forbid unknown fields, duplicate JSON keys, implicit scalar coercion and non-finite numbers. All fields required unless explicitly nullable. Validate path UUIDs and reject extra query parameters. Mutation bodies are JSON objects limited to 4 KiB. See [security](THREAT_MODEL.md).

## Models

Notation uses Python type names. ID is an ASCII lowercase identifier of 1–64 letters, digits or underscores beginning with a letter. Digest is sha256 followed by a colon and 64 lowercase hex digits. Time is UTC RFC 3339. Mask is an integer in [0, 2^n). Use strict booleans for the first fixture.

| Model | Fields |
| --- | --- |
| Session | token: str (ephemeral, never exported) |
| Start | fixture_id: ID |
| Fixture | fixture_id: ID, version: ID, f: dict[ID,bool], g: dict[ID,bool], keys: list[ID], target_id: ID, signature: ID, guards: list[ID] |
| Snapshot | fixture: Fixture, image_id: Digest, manifest_digest: Digest, data_digest: Digest, checks_digest: Digest, engine_version: ID, policy_version: ID, seed: int, locale: str, order: list[Mask] |
| Report | target: PASS or FAIL, signature: ID or null, guards: dict[ID, PASS or FAIL] |
| Outcome | Discriminated union of {kind: REPORT, report: Report} and {kind: ERROR, reason: TrialError} |
| Trial | id: UUID, mask: Mask, attempt: 1 or 2, outcome: Outcome, elapsed_ms: nonnegative int |
| Row | mask: Mask, verdict: PENDING, OBSERVED, REPRODUCED, VERIFIED, REJECTED or INCONCLUSIVE, reason: Reason or null, trials: list[Trial], inherited: list[ID], newly_failed: list[ID] |
| Alternative | changes: list[ID], mask: Mask, reversals: dict[ID,Mask] |
| Lists | triggers_from_g: list[Alternative], repairs_from_f: list[Alternative] |
| Summary | id: UUID, parent_id: UUID or null, fixture_id: ID, state: RunState, reason: Reason or null, created_at: Time, ended_at: Time or null, attempted: int, conclusive: int, expected: int |
| Investigation | summary: Summary, snapshot: Snapshot, rows: list[Row], lists: Lists or null |
| Difference | mask: Mask, field: TARGET, SIGNATURE, GUARD, VERDICT, TRIGGER, REPAIR or MISSING, guard_id: ID or null, attempt: 1, 2 or null, before: ID or uppercase verdict or null, after: same |
| Comparison | parent_id: UUID, child_id: UUID, differences: list[Difference] |
| BugDNA | schema_version: literal 1, investigation: Investigation |
| Plan | order: list[Mask] (internal only, deferred) |
| Problem | code: ErrorCode, request_id: UUID |

RunState follows the [lifecycle diagram](ARCHITECTURE.md). TrialError is TIMEOUT, CRASH, OUTPUT_LIMIT, INVALID_REPORT, MISSING_CHECK, UNRELATED_FAILURE or RUNNER_ERROR. Reason includes TrialError plus MISMATCH, INVALID_G, INVALID_F, INCOMPLETE, INTERRUPTED and CLEANUP_FAILED. ErrorCode values are in the error table.

### Cross-field checks

- Registry only supplies Fixture and Snapshot. Require 1–6 sorted distinct differing keys, identical configuration domains, at least one and at most 16 unique guard IDs, and exact reviewed fixture values. Snapshot order starts with U then zero and visits each mask once. Optional Plan must permute only non-controls.
- PASS requires null signature. FAIL requires the registered signature. Convert unrelated signatures to a safe error code. Require precisely the declared guards. No raw output in errors.
- Rows cover all masks once. Match trial masks to parent row, unique IDs and attempt numbers. PENDING means unfinished, OBSERVED means a control observation awaiting baseline validation. Terminal missing evidence is INCONCLUSIVE. Failed guard annotations use the stable F guard map when available. Before validation use empty annotations and display observed guard results.
- Expected equals 2^n. Attempted counts masks with any recorded trial. Conclusive counts classified pairs after control validation. Require 0 ≤ conclusive ≤ attempted ≤ expected. Lists are present exactly for COMPLETE with validated controls and conclusive = expected. Alternative masks always reference physical rows in F coordinates, even for triggers. Each reversal flips one listed bit.
- BugDNA includes all normalized trials, fixed input identities, order and derived findings. Recompute and compare derived fields before trusting an export. It contains no paths, tokens, scripts or images. Unavailable matching data prevents execution, not inspection.

## Routes relative to /api/v1

| Method and path | Input | Success |
| --- | --- | --- |
| GET /session | Same-origin browser bootstrap | 200 Session, no-store |
| GET /fixtures | None | 200 list[Fixture] approved locally |
| POST /runs | Start | 202 Summary and Location for polling |
| GET /runs | None | 200 list[Summary] newest first |
| GET /runs/{id} | None | 200 Investigation including partial evidence |
| GET /runs/{id}/bugdna | Terminal run | 200 BugDNA as application/json attachment with server-generated UUID filename |
| POST /runs/{id}/replays | Empty object, terminal parent | 202 child Summary and Location |
| GET /runs/{id}/comparison | Terminal replay child | 200 Comparison against parent |

For example, the proposed exporter request body is `{"fixture_id":"exporter"}`. No client-supplied mask, image, command or planner route. Compare normalized values by mask, attempt and guard ID. Use PRESENT and ABSENT for list membership. A missing row observation is a difference. Ignore wall time, UUIDs and timestamps. A comparison does not establish conclusive coverage.

## Error behavior

| HTTP | ErrorCode | Handling |
| ---|---|---|
| 400 / 413 / 415 / 422 | BAD_JSON / TOO_LARGE / MEDIA_TYPE / INVALID_INPUT | Reject before launch. Do not echo input. |
| 403 | FORBIDDEN | Invalid host, origin, token or revoked approval |
| 404 | NOT_FOUND | Unknown fixture or investigation |
| 409 | BUSY, NOT_TERMINAL, NOT_REPLAY or REPLAY_UNAVAILABLE | Refresh state or restore pinned approved dependencies |
| 503 | RUNNER_UNAVAILABLE or STORAGE_UNAVAILABLE | Fail closed before admission |
| 500 | INTERNAL | Safe request ID only, no traceback |

Do not retry a POST automatically after a lost response. Read history first. After 202, trial failures appear in the investigation resource. A successful GET carries no experimental verdict of its own.
