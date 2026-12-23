from . import driftscan, frontier, guardcheck
from .contracts import Failure, Investigation


def investigate(run, case="checkout"):
    snapshot = driftscan.snapshot(case)
    keys = driftscan.compare(snapshot)
    full = (1 << len(keys)) - 1
    rows = []
    baseline_failed = set()

    def finish(state, reason=None):
        complete = state == "COMPLETE"
        valid = len(rows) >= 2 and rows[0].verdict == "VERIFIED" and rows[1].verdict == "REPRODUCED"
        if not valid:
            for index, row in enumerate(rows):
                if row.verdict != "INCONCLUSIVE":
                    rows[index] = row.model_copy(update={"verdict": "OBSERVED"})
        return Investigation(
            fixture=case, snapshot=snapshot, keys=keys, expected=full + 1, rows=rows,
            state=state, reason=reason,
            conclusive=sum(r.verdict in {"VERIFIED", "REPRODUCED", "REJECTED"}
                           for r in rows),
            repairs_from_f=frontier.alternatives(rows, keys) if complete else None,
            triggers_from_g=frontier.alternatives(rows, keys, triggers=True) if complete else None,
        )

    def order(mask):
        return mask.bit_count(), [k for i, k in enumerate(keys) if mask & (1 << i)]

    for mask in [full, 0, *sorted(range(1, full), key=order)]:
        config = driftscan.assignment(snapshot, keys, mask)
        trials = []
        for _ in range(2):
            trial = run(config)
            trials.append(trial)
            if isinstance(trial.outcome, Failure) and trial.outcome.reason in {
                "RUNNER_ERROR", "CLEANUP_FAILED"
            }:
                rows.append(guardcheck.classify(mask, config, trials, baseline_failed))
                return finish("UNRESOLVED", trial.outcome.reason)
        row = guardcheck.classify(mask, config, trials, baseline_failed)
        rows.append(row)
        if mask == full and row.verdict != "VERIFIED":
            return finish("INCONCLUSIVE", "INVALID_G")
        if mask == 0:
            if row.verdict != "REPRODUCED":
                return finish("INCONCLUSIVE", "INVALID_F")
            baseline_failed = guardcheck.failed(row.trials[0].outcome)

    if any(r.verdict == "INCONCLUSIVE" for r in rows):
        return finish("UNRESOLVED", "INCOMPLETE")
    return finish("COMPLETE")
