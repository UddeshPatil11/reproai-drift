# S006 · DriftBench synthetic evaluation

**Scope.** Ten controlled synthetic payment scenarios, each evaluated twice on one Windows host with Docker Desktop. This measures behavior within small, specified binary spaces. It does not estimate production accuracy, reliability or performance.

## Results

ReproAI returned both exact families on 15 of 16 scorable scenario runs (93.75%). Its remaining run withheld both lists after a timeout. It identified 27 of 30 expected minimal repairs (90%). Every executing strategy rejected the single symptom-masking assignment in both sweeps. These strategies share the same guard observations, so this test does not isolate any advantage in guard quality.

| Method | Exact triggers | Exact repairs | Minimal repairs recovered | False fixes rejected | False verified / returned | Inconclusive / queried | Trials | Summed trial seconds |
| --- | --- | --- | --- | --- | --- | --- | ---: | ---: |
| Diff | 8/16 | 0/16 | 0/30 | 0/2 | N/A | N/A | 0 | 0 |
| OFAT | 8/16 | 11/16 | 25/30 | 2/2 | 0/29 | 5/108 | 216 | 536.548 |
| ddmin | 10/16 | 6/16 | 16/30 | 2/2 | 0/20 | 5/99 | 198 | 509.117 |
| ReproAI | 15/16 | 15/16 | 27/30 | 2/2 | 0/27 | 5/108 | 216 | 536.548 |

The observed row-level inconclusive rates were 4.63% for OFAT and ReproAI and 5.05% for ddmin. The false-verification rate was 0% for each executing method in this suite. A verified assignment must succeed on both attempts and pass both guards. A correct but non-minimal repair counts against exact-set accuracy, not as a false verification.

## Independent oracle

[Expected outcomes](../benchmarks/expected.json) were specified before collection. The [collector](../benchmarks/collect.py) never reads the oracle. The [scorer](../benchmarks/evaluate.py) checks each target, exact signature, guard and fault against the expected sequence and validates the recorded classifications separately. The family labels are hand-authored, never inferred from engine output.

Masks are decimal integers. Bit i switches sorted key i to its opposite baseline value. Row masks and repairs start at failing F. Triggers start at working G. Each listed mask is one entire change set. In the row strings, position zero is F. F indicates the intended failure, V an all-pass repair, R a clean target with broken guards, X an unrelated failure and U a disagreement.

| Scenario | Controlled mechanism | Expected rows | Triggers | Repairs | Seconds 1 / 2 |
| --- | --- | --- | --- | --- | --- |
| single | Missing discount | FV | 1 | 1 | 4.406 / 5.000 |
| pair | Price and shipping interaction | FVVV | 3 | 1, 2 | 9.531 / 10.500 |
| triple | Price, region and shipping interaction | FVVVVVVV | 7 | 1, 2, 4 | 16.828 / 19.390 |
| timezone | 23:30 UTC crosses midnight at UTC+02. Receipt format is irrelevant | FVFV | 1 | 1 | 8.625 / 11.313 |
| independent | Fee and tax can each break capture | FFFV | 1, 2 | 3 | 9.672 / 9.515 |
| checkout | Ignoring a mismatch skips payment | FVVVRVVV | 7 | 1, 2 | 17.703 / 23.859 |
| parity | Odd count of active discounts succeeds | FVVFVFFV | 1, 2, 4 | 1, 2, 4 | 282.563 / 17.375 |
| fallback | Direct path or both fallback switches | FVFVFVVV | 3, 5 | 1, 6 | 27.250 / 19.797 |
| unrelated | Separate price-feed error at mask 1 | FXVV | withheld | withheld | 11.750 / 10.110 |
| unstable | Mask 1 passes then fails by trial ordinal | FUVV | withheld | withheld | 10.641 / 10.859 |

The timezone case uses a fixed offset and instant, not a live timezone database. Instability is deliberately injected and repeatable. The final two cases have no defined exhaustive truth families. They are excluded from exact-family and repair-recall denominators, but included in costs, inconclusive rates and false-verification checks. An unexpected timeout on a scorable case remains a miss. Exact accuracy requires equality of the entire family in each direction. Recall pools intersections over the 30 expected repairs. False verification counts returned repairs outside oracle V rows across all cases. Pure diff has no experimental verdict.

## Execution and comparisons

Two serial sweeps used the pinned local Python image, one fresh non-root network-disabled read-only container per trial, guard checks on both outcomes, two attempts per configuration and identical resource limits. The cap for each method per scenario is twice the binary space, including both controls. Each observation is queried at most once per method. The physical collection executed **216 trials across 108 assignments**. The 20 measured investigation wall durations summed to **536.687 seconds**. No runtime AI was used.

The comparisons reuse recorded paired observations. Each method selects masks without consulting the expected labels. Trial counts and durations are attributed from its distinct queries, including shared baseline trials. These are counterfactual query costs, not independent wall-clock timings of four applications. Do not sum across methods. Pure diff needs neither control execution nor guard checks. Repetition measures stability, not additional independent problem instances.

- **Diff** proposes all differing keys as one trigger hypothesis and makes no repair claims. It can match the oracle by coincidence.
- **OFAT** probes each single change from each control. It reports only singleton successes or reproductions. With at most three keys the union covers every assignment, so it spends as much as exhaustive search here. It does not combine observations into larger alternatives.
- **ddmin** starts with the full delta separately for reproduction and repair. It tries contiguous partitions then complements with increasing granularity, sharing a cache across directions. It seeks one 1-minimal result per predicate. Unresolved observations cannot satisfy a predicate and limit minimality claims. It found only the direct repair in fallback.
- **ReproAI** compares all proper subsets, allowing incomparable repairs of different sizes. It publishes exhaustive results only for complete matrices. Its advantage on this metric reflects a design goal that the partial baselines do not share. In fallback it found the direct repair and the two-key fallback.

## Failures and reproducibility

19/20 matrices matched the independent row oracle. Nine of ten scenario pairs repeated every normalized outcome. Four planned unresolved investigations correctly withheld both lists. The fifth, parity sweep 1, lost mask 1 to a timeout and had 7/8 coverage. Its two mask-1 elapsed values were 87.875 and 162.188 seconds. The wall measurements include host scheduling and Docker management. They exceed nominal operation deadlines and the cause was not established. Do not use this run to infer a latency guarantee.

Parity sweep 2 completed. A [separate diagnostic repeat](../evidence/parity-S006.json) took 18.250 seconds and matched its 16 trial outcomes. It does not replace sweep 1 or affect any primary metric.

The reviewed checkout run [091e16d5](../evidence/checkout-091e16d5.json) was independently [replayed](../evidence/replay-S006.json) with 16 fresh trial identities. No normalized difference was detected. Unsigned digests detect inconsistencies against a trusted reference, not authorship.

## Reproduction

See [startup instructions](../README.md). Use an idle local Docker host. From the repository root run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m benchmarks.collect
$matrix = Get-ChildItem artifacts/matrices-*.jsonl | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe -m benchmarks.evaluate $matrix.FullName
```

The evaluator writes [JSON observations and comparisons](../evidence/driftbench-S006.json) and [CSV method rows](../evidence/driftbench-S006.csv). Run in a separate working copy to preserve the published snapshots. To rescore the published data without new Docker execution, run the scoring regression test in backend/tests/test_replay.py. The DriftBench dashboard reads these saved artifacts. It does not launch benchmarks.
