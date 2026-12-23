from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app import causallab, driftscan, guardcheck, runner
from backend.app.contracts import Failure, Guards, Report, Snapshot, Trial
from backend.app.frontier import minimal
from benchmarks.checkout import guards


def test_input():
    with pytest.raises(ValidationError):
        Snapshot(working={"a": 1}, failing={"a": False})
    with pytest.raises(ValidationError):
        Snapshot(working={}, failing={}, command="test")
    with pytest.raises(ValueError):
        driftscan.compare(Snapshot(working={"a": True}, failing={}))
    for n in range(8):
        config = {f"x{i}": True for i in range(n)}
        snap = Snapshot(working=config, failing=dict.fromkeys(config, False))
        if n in (0, 7):
            with pytest.raises(ValueError):
                driftscan.compare(snap)
        else:
            keys = driftscan.compare(snap)
            values = {tuple(driftscan.assignment(snap, keys, m).values()) for m in range(2**n)}
            assert len(values) == 2**n


def test_nonmonotone():
    assert minimal([1, 6, 7]) == [1, 6]
    assert minimal([1, 7]) == [1]


@pytest.mark.parametrize("data,reason", [
    (b'{"target":"FAIL","signature":"other"}', "UNRELATED_FAILURE"),
    (b'{"target":"PASS","signature":null,"guards":{}}', "INVALID_REPORT"),
    (b'{"target":"PASS","target":"FAIL"}', "INVALID_REPORT"),
    (b'not-json', "INVALID_REPORT"),
])
def test_untrusted_output(data, reason):
    assert guardcheck.parse(data) == Failure(reason=reason)


def test_guards_independent():
    assert guards(True, [1000]) == {"captured_once": True, "correct_total": False}
    assert guards(False, [500, 500]) == {"captured_once": False, "correct_total": True}


def report(target="PASS", paid=True):
    return Report(target=target, signature="amount_mismatch" if target == "FAIL" else None,
                  guards=Guards(captured_once=paid, correct_total=paid))


def trial(outcome):
    return Trial(id=uuid4(), elapsed_ms=0, outcome=outcome)


def test_confirmation():
    first = trial(report())
    for pair in ([first], [first, first], [first, trial(report(paid=False))]):
        assert guardcheck.classify(1, {}, pair, set()).verdict == "INCONCLUSIVE"


def simulated(overrides):
    # Test double only. Never used by the CLI.
    outcomes = [report(), report(), report("FAIL", False), report("FAIL", False)]
    outcomes += [report()] * 12
    for index, outcome in overrides.items():
        outcomes[index] = outcome
    return causallab.investigate(lambda _: trial(outcomes.pop(0)))


@pytest.mark.parametrize("outcome", [
    Failure(reason="TIMEOUT"), Failure(reason="CRASH"), Failure(reason="UNRELATED_FAILURE"),
    Failure(reason="INVALID_REPORT"), report(paid=False),
])
def test_incomplete(outcome):
    result = simulated({4: outcome})
    assert result.state == "UNRESOLVED" and result.conclusive == 7
    assert result.repairs_from_f is result.triggers_from_g is None
    assert result.rows[2].verdict == "INCONCLUSIVE"


def test_baselines():
    assert simulated({0: report(paid=False), 1: report(paid=False)}).reason == "INVALID_G"
    invalid = simulated({2: report(), 3: report()})
    assert invalid.reason == "INVALID_F" and invalid.conclusive == 0
    assert all(row.verdict != "VERIFIED" for row in invalid.rows)
    assert simulated({2: Failure(reason="CLEANUP_FAILED")}).state == "UNRESOLVED"


def test_reject_overrides():
    with pytest.raises(ValueError):
        runner.execute({"command": "test"}, "unused", ".")
