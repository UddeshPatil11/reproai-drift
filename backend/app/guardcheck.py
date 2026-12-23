import json

from .contracts import Experiment, Failure, Report


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def parse(data):
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
        if isinstance(obj, dict) and obj.get("target") == "FAIL" and obj.get(
                "signature") not in (None, "amount_mismatch"):
            return Failure(reason="UNRELATED_FAILURE")
        return Report.model_validate(obj)
    except (ValueError, RecursionError):
        return Failure(reason="INVALID_REPORT")


def failed(report):
    return {k for k, ok in report.guards.model_dump().items() if not ok}


def classify(mask, config, trials, baseline_failed):
    def row(verdict, reason=None, **extra):
        return Experiment(mask=mask, config=config, trials=trials,
                          verdict=verdict, reason=reason, **extra)

    for trial in trials:
        if isinstance(trial.outcome, Failure):
            return row("INCONCLUSIVE", trial.outcome.reason.lower())
    if len({t.id for t in trials}) != 2:
        return row("INCONCLUSIVE", "insufficient_trials")
    report = trials[0].outcome
    if report != trials[1].outcome:
        return row("INCONCLUSIVE", "mismatch")
    if report.target == "FAIL":
        return row("REPRODUCED")
    broken = failed(report)
    if broken:
        return row("REJECTED", inherited=sorted(broken & baseline_failed),
                   newly_failed=sorted(broken - baseline_failed))
    return row("VERIFIED")
