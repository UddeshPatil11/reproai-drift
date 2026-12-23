# S007 · Reliability and demonstration readiness

## Timeout diagnosis

The S006 parity sweep started at 15:24:02.101 UTC on 23 December 2026 and lasted 282.563 s. Mask 1 took 87.875 s and 162.188 s across two trials, the first classified TIMEOUT. The [filtered Windows power events](../evidence/standby-S007.json) show two Modern Standby intervals during that sweep.

| Enter UTC | Exit UTC | Duration |
| --- | --- | ---: |
| 15:24:05.871 | 15:25:34.592 | 88.721 s |
| 15:25:34.728 | 15:28:13.921 | 159.193 s |

Together the intervals span 247.914 s, close to the 250.063 s attributed to the two slow trials. This strongly implicates host standby. It cannot establish the specific Docker operation or explain the separate S004/S005 cold starts. Historical Docker events for the filtered window were empty. No old measurements were changed.

From a repository root on the same Windows host, the event check can be repeated while the log is retained.

```powershell
Get-WinEvent -FilterHashtable @{
  LogName = 'System'
  ProviderName = 'Microsoft-Windows-Kernel-Power'
  Id = 506,507
  StartTime = [datetime]'2026-12-23T15:23:00Z'
  EndTime = [datetime]'2026-12-23T15:30:00Z'
} | ForEach-Object {
  $_.TimeCreated.ToUniversalTime().ToString('o')
  $_.Message.Split([char]10)[0]
}
```

## Controls

- Record elapsed milliseconds for image verification, create, policy inspection, attached execution, exit-state inspection and removal. These include Docker CLI startup and scheduling. Trial totals include setup and teardown. Forced timeout and output-limit tests use stricter budgets.
- Keep five-second management calls and ten-second execution limits. Recheck monotonic elapsed time after a successful return. Late completion cannot qualify as success. Cleanup uncertainty still stops the sweep. These are evidence acceptance limits, not a real-time guarantee that a suspended machine can kill work on schedule.
- On Windows request system availability only on the active sweep thread and restore its previous state on exit. The display can turn off. Explicit sleep, lid closure or platform policy may override the request. No power plan is edited. Each wide observation records whether the request succeeded.
- New checkout evidence records runtime identifiers, the Docker policy and phase measurements inside the investigation digest. A replay also binds the parent's UUID and checksum. The verifier cross-checks both trial representations, order, timestamps and derived verdicts. Exact S005 and S006 manifest digests retain compatibility for the pinned checkout. Digests are unsigned and require a trusted reference. They do not prove authorship.

## Independent synthetic allocation workloads

Each ordered flag switches from false in F to true in G. Masks are decimal. Repairs are relative to F, triggers relative to G. The separate [oracle](../benchmarks/wide_expected.json) lists all minimal families before collection. Each new workload is monotone, so expected passing rows are supersets of the listed minimal repairs. Tests independently check the complementary trigger families. The fixture never reads the oracle.

| Scenario | Factors | Contract | Expected minimal repairs | Expected minimal triggers |
| --- | ---: | --- | ---: | ---: |
| routes | 4 | Either depot and its paired carrier can fulfill the order | 2 | 4 |
| quorum | 5 | At least three replicas must approve a reservation | 10 | 10 |
| shards | 6 | Each of three mirrored partitions must contribute four units | 8 | 3 |

The guard names reuse the checkout vocabulary. Here they check one receipt and twelve total reserved units. There are no masking faults in this suite. The [S006 comparison](BENCHMARK_REPORT.md) covers masking, unrelated errors and non-monotonic behavior separately.

## Observed results

Each configuration ran twice per sweep, in fresh isolated containers. Both sweeps matched the row oracle and both expected families. All three repeated matrices matched by normalized trial outcomes. All six Windows idle-sleep requests succeeded. This is one host and three deliberately monotone synthetic scenarios. It does not establish production reliability or prove that standby mitigation alone caused the improvement.

| Scenario | Assignments per sweep | Trials across both | Sweep 1 seconds | Sweep 2 seconds |
| --- | ---: | ---: | ---: | ---: |
| routes | 16 | 64 | 50.203 | 48.985 |
| quorum | 32 | 128 | 65.172 | 91.500 |
| shards | 64 | 256 | 149.078 | 152.735 |

Total measured investigation wall time was 557.673 seconds. Across 448 trials there were zero timeouts and zero inconclusive configurations. The median trial took 1,172 ms, nearest-rank p95 took 1,750 ms and the maximum was 3,561 ms. Attached execution had the highest phase median (500 ms) and maximum (1,766 ms). Individual phase medians do not sum to a total median.

| Method | Exact trigger families | Exact repair families | Minimal repairs found | Trial queries | Attributed seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Diff | 0/6 | 0/6 | 0/40 | 0 | 0 |
| OFAT | 0/6 | 0/6 | 0/40 | 144 | 189.895 |
| ddmin | 0/6 | 0/6 | 6/40 | 208 | 266.978 |
| ReproAI | 6/6 | 6/6 | 40/40 | 448 | 557.441 |

Following S006, all methods query the same measured matrices. Costs sum distinct trial durations per method and are not independently timed application runs. Each scenario needs changes to multiple factors, so neither singleton probing nor a full-diff hypothesis returns an exact family. Delta debugging finds one valid repair per run. The exhaustive method recovers all alternatives at the highest cost. Forty repairs here means twenty distinct scenario-specific alternatives measured twice. The new suite cannot evaluate false-fix rejection.

See [complete measurements](../evidence/driftbench-S007.json) and [24 comparison records](../evidence/driftbench-S007.csv).

## Reproduce

Use an idle local engine. The collector writes a unique JSONL file. Evaluation regenerates the published S007 artifacts, so use a separate working copy for independent retesting.

```powershell
.\.venv\Scripts\python.exe -m benchmarks.collect --wide
$matrix = Get-ChildItem artifacts/wide-*.jsonl | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe -m benchmarks.evaluate --wide $matrix.FullName
.\.venv\Scripts\python.exe -m benchmarks.verify
```

The offline verifier checks the pinned harness, engine file hashes, independent labels, all trial identities, recomputed classifications and comparison rows, canonical evaluation checksum and CSV consistency. The JSON digest covers sorted compact UTF-8 JSON without the results_sha256 field. Source file digests normalize CRLF to LF. Like the checkout evidence, these hashes detect drift against retained references and do not authenticate a publisher.
