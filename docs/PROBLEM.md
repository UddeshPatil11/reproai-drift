# ReproAI Drift — Understand stage

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

**Status — Proposed for approval.** This is a design and test plan for one developer over 5–7 days. All thresholds are proposed targets. No benchmark or user validation has been performed.

### Evidence status

- **Confirmed constraints** come from [AGENTS.md](../AGENTS.md) and the project brief. These include the stack, delivery window, six-change limit, offline operation and execution restrictions.
- **Derived facts** are mathematical consequences of the proposed binary search space and valid controls.
- **Unverified assumptions** include user demand, fixture representativeness, guard adequacy and runtime. The example and acceptance gates describe expected results only.

## 1. Problem statement and motivation

After a configuration change, a previously passing operation fails. Reverting every change restores the old behavior but can discard a feature the developer wants to keep. Even a single change can make the error disappear by skipping the affected operation. Which changes restore the operation while preserving required behavior, and what evidence distinguishes them?

**Repair Frontier** should show every inclusion-minimal verified repair within a small, declared search space, alongside tempting fixes that failed a required check. A developer should be able to inspect the experiments behind each choice before changing anything.

The value hypothesis is that seeing alternatives and explicit regressions improves decisions over reading a configuration diff alone. The biggest uncertainty is whether developers have reliable checks for the behavior they need to preserve. A useful first validation is to give a developer the example below and ask them to choose a repair and explain why skipping a failed write is unsafe without coaching.

## 2. Target users and primary use cases

| User | Situation | Decision supported |
| --- | --- | --- |
| Primary — application developer | A local failure appeared after several flag changes | Choose a small rollback that keeps a desired feature |
| Secondary — test engineer | A workaround clears an error but may bypass a workflow | Inspect failed requirements and replay the evidence |
| Secondary — maintainer | Two settings appear to interact | Compare matched runs differing in one setting and record the conditions under which the outcome changes |

## 3. Product differentiation and limitations

The proposed distinction is the evidence behind each alternative. DriftScan identifies what differs. CausalLab tests what happens when a specific difference is reversed under otherwise matched conditions. GuardCheck rejects regressions before Repair Frontier selects minimal alternatives. BugDNA preserves the observations for replay. This is a product hypothesis. No comparison with competitors has been verified.

The proposed first release demonstrates these workflows on a bundled, trusted workload. It cannot diagnose arbitrary repositories, production incidents, intermittent distributed failures, or changes in code and infrastructure. That limits immediate user utility. A second independently authored workload would be the next test of generality.

## 4. MVP requirements

1. A trusted scenario defines a fixed program, data, target check, at least one required check, and two configurations. The failing configuration F must reproduce a specific failure signature while meeting the requirements. The reference G must pass everything. Return INCONCLUSIVE with a diagnostic if either control fails validation.
2. Accept 1–6 differing keys. Each key independently takes its F or G value. Hold everything else fixed. Require every combination to be meaningful for the scenario. Independent control allows interactions in outcomes. Coupled settings must be grouped into one switch or excluded before admission.
3. For each subset S of keys, start from F and replace exactly S with G values. Run the two controls first, then remaining subsets by size and stable key order. Reuse control observations within this investigation. Use fresh isolated state for each trial and evaluate every check, even after a failed assertion.
4. Run each configuration twice. Compare structured outcomes including target status, failure identifier and per-requirement verdicts in stable order. Exclude timestamps, durations and incidental log text. An unrelated failure signature, mismatch, missing check, malformed report, timeout, unexpected crash or runner error yields INCONCLUSIVE with a reason. Two agreeing trials can detect some instability but cannot prove determinism.
5. A repair requires two matching target passes and all required checks passing. Record a target pass with failed requirements as a rejected workaround, naming each failed check. A valid target failure remains unsuccessful. Never count an execution error as evidence of a regression or a fix.
6. Publish a complete frontier only when every configuration has conclusive evidence. Keep successful S exactly when no **proper subset** of S succeeds. Compare all subsets because success need not be monotone. If evidence is missing, show partial observations and withhold the frontier. A valid G guarantees at least one repair in a complete search.

For causal evidence, show a pair of trials with all other keys fixed. For each key in a minimal repair S, compare S with S minus that key. State which check changed. A key may preserve a requirement without affecting the original failure. These conclusions apply only to the tested program, data and settings. They do not identify a unique internal cause or guarantee untested functionality.

### Separating failure isolation from repair discovery

Use the same observations to answer two questions. Label the starting configuration and direction of change in each result.

- **What reproduces the target failure?** Starting from G, apply subsets of F values. Keep each subset that reproduces the exact target signature when no proper subset does. Show guard outcomes separately so a regression cannot masquerade as the target failure. Withhold a complete list if the matrix is incomplete.
- **What restores required behavior?** Starting from F, apply subsets of G values and use the repair rule above. A change that merely hides the signature can appear in the first analysis yet fail repair validation.

BugDNA should let a reviewer recompute both lists from saved observations and independently rerun the approved fixture using the recorded inputs, check definitions and pinned image. Preserve the original investigation. Report any differences by configuration and check. If the required fixture or image is unavailable, report replay as unavailable.

### Proposed DriftBench test scenario — export regression

A small deterministic exporter reports an encoding error when compression and a new writer are enabled without compatibility mode. By default, a fallback still writes the correct records while reporting the error, so F passes the output guard. When “skip on encoding error” is enabled, the exporter suppresses that error and returns a clean status without producing a file. The flag has no effect on successful writes. The target checks clean completion. A separate requirement reads the output and verifies the expected records. The example is synthetic and defines expected behavior for tests.

| Setting | F | G |
| --- | --- | --- |
| Skip on encoding error | off | on |
| Compression | on | off |
| New writer | on | off |
| Compatibility mode | off | on |

The four differing keys give 16 configurations. Changing only “skip on encoding error” must be rejected for missing records. Expected minimal repairs are switching off compression, switching off the new writer, or enabling compatibility mode. Keeping the new writer and compression makes compatibility mode the natural choice.

## 5. MVP acceptance criteria

These are proposed pass/fail checks for implementation review. Use Pytest for critical engine tests and GitHub Actions for automated checks. Preserve actual results separately from expected outcomes.

| Gate | Required evidence |
| --- | --- |
| Input and controls | Reject zero or seven differences, duplicate keys and unsupported values before launch. Wrong failure signature, failing reference or failed baseline requirement stops the search |
| Failure isolation | From G, the export signature appears only when all four settings return to F, since skipping suppresses the error. In a separate three-key test where A and B together trigger the signature regardless of C, report only the pair A and B |
| Counterfactual evidence | For each minimal repair, show the outcome with each changed key individually reverted. In the export fixture, toggling compatibility mode alone clears the target failure with records intact. Skipping the write alone clears the target but fails the output guard |
| Coverage | For each n from 1 through 6, verify exactly 2^n distinct configurations and two trials each on a complete run. Six keys produce 128 trials with no extra control executions |
| Repair Frontier | Four-key export demo produces 32 trials, exactly the three expected singleton repairs and the named rejection for skipping the write. No strict supersets appear |
| Interaction and minimality | With a test table where only A, BC and ABC succeed, return A and BC. ABC must be excluded. In a separate table where only A and ABC succeed, exclude ABC even though every immediate subset fails |
| Repeatability | Three fresh complete demo investigations produce identical normalized matrices and ordered frontiers. Recompute from saved observations with the same result |
| Independent replay | Rerun a saved demo offline and match both minimal lists and every normalized check. Test the comparison with one deliberately altered check in a copy and identify its configuration and check name without changing the original |
| Failure handling | Inject an unrelated failure signature, a mismatch, timeout, malformed output and crash separately. Each yields INCONCLUSIVE with a reason and no published frontier. Restart preserves that status |
| Local operation and safety | Complete the demo offline after setup with no API keys. Reject unknown scenarios, command, path and image overrides and unauthorized requests with zero launches. Inspect container settings and verify timeout cleanup |
| User workflow | From the UI, start a run, inspect both controls, compare repairs, explain a rejected workaround by check name and reopen the evidence after restart |
| Runtime target | On a documented development machine with image cached, aim for the four-key demo in 120 seconds or less in each of three runs. Record actual elapsed times. Report a miss explicitly and revisit scope before claiming readiness |

## 6. Technical feasibility and key risks

**Established by counting.** Each of n binary choices doubles the configuration count. This bounds the search, but does not establish elapsed time or delivery feasibility.

**Planning assessment.** A 5–7 day solo MVP appears plausible if one approved fixture suffices and local Docker startup is fast enough. Both assumptions need testing. The following choices are proposals for review.

- **Exhaustive search over heuristic planning.** Six binary differences give at most 64 configurations and 128 trials including controls. This handles interactions and supports completeness. A seventh difference doubles the work. Reject it explicitly. Restricting values to the controls excludes novel settings and some useful workarounds.
- **Inclusion minimality over a single cheapest fix.** A two-key repair can preserve a preferred setting that a one-key repair removes. Keep both when neither contains the other. Sort by size and key name for display. Change count is no measure of business cost.
- **One local runner.** Python 3.12, FastAPI and Pydantic own validation, enumeration and verdicts. A single serial worker invokes a pinned Docker image per trial. SQLite stores immutable run inputs, scenario and image identity, normalized observations and rejection reasons. React with Vite, TypeScript and Tailwind CSS presents controls, progress, repairs and comparisons. Serial execution simplifies isolation but container startup may dominate.
- **Bounded trust.** Serve UI and API on loopback from one origin. Validate Host, Origin and a session token for mutations. Accept only explicitly approved local fixture IDs and validated finite choices. Never accept commands, scripts, image names, paths, arbitrary environment variables, remote URLs or uploaded tests. Treat external content as untrusted data. Never forward credentials or API keys. Use fixed argument arrays and a fixed entrypoint. Run non-root with networking disabled, no host mounts or Docker socket, dropped capabilities, a read-only root and bounded temporary storage, CPU, memory, processes, output and runtime. Clean up on timeout. The host runner retains sensitive Docker access. See [Docker Engine security](https://docs.docker.com/engine/security/). Untrusted workloads remain out of scope.
- **Local evidence.** Assume Docker is running and the image and dependencies are already installed. Require no runtime downloads, external services, paid keys or telemetry. Persist only allowlisted scenario values and bounded diagnostic fields. Exclude secrets and raw environment dumps.
- **Defer AI.** Enumeration already determines every trial. Any future model output must pass schema validation and may only suggest hypotheses or experiment order. It must never supply executable input, decide verdicts or silently prune the search.

### Main risks and early checks

| Assumption or risk | How to test or contain it |
| --- | --- |
| Weak checks reward bypassing work | Verify output independently and include a deliberately misleading clean exit |
| Hidden state changes results | Fix inputs, seed, locale and image identity. Replay in reverse order in tests and compare verdicts |
| Invalid combinations mislead users | Review the fixture matrix up front. Mark unexpected invalid combinations incomplete |
| Startup cost exceeds the demo budget | Time a local sample on day one and record machine details. Keep the demo at four keys if needed and retain six-key correctness tests |
| Interrupted jobs leave stale results | Persist trial progress, mark interrupted runs incomplete on restart and clean up only owned containers |
| A synthetic demo overstates usefulness | Label it clearly and defer claims about real-world adoption or generality |

## 7. Explicit non-goals

- Executing arbitrary repositories, remote code or unapproved projects.
- Discovering values outside the two controls, searching more than six differences or changing source code.
- Applying fixes automatically, ranking business cost or claiming a unique root cause.
- Diagnosing flaky distributed systems or guaranteeing behavior beyond the declared guards.
- AI planning in the MVP, hosted services, parallel execution and multi-user collaboration.
- Broad benchmark claims from a single synthetic DriftBench fixture.

## Human review

Pending. Review whether a single approved fixture is sufficient, whether both controls must pass every guard, and whether two matching trials plus a complete matrix are appropriate for publishing a frontier. No implementation decision or test result is recorded as approved.
