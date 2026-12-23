"""Explicit opt-in test using real Docker, never a fallback executor."""
import os
import subprocess

import pytest

from backend.app import causallab, driftscan, runner

pytestmark = pytest.mark.skipif(os.environ.get("DRIFT_DOCKER") != "1",
                                reason="requires local Docker")


def test_checkout(monkeypatch):
    monkeypatch.setenv("DRIFT_SECRET_SENTINEL", "must-not-propagate")
    result = causallab.investigate(runner.run)
    assert result.state == "COMPLETE", [(r.mask, r.reason) for r in result.rows]
    assert result.conclusive == result.expected == 8
    rows = {r.mask: r for r in result.rows}
    assert set(rows) == set(range(8))
    assert [r.mask for r in result.rows[:2]] == [7, 0]
    ids = {t.id for row in result.rows for t in row.trials}
    assert len(ids) == 16
    assert rows[0].verdict == "REPRODUCED"
    assert rows[4].verdict == "REJECTED"
    assert rows[4].inherited == ["captured_once", "correct_total"]
    assert rows[4].newly_failed == []
    assert all(rows[i].verdict == "VERIFIED" for i in (1, 2, 3, 5, 6, 7))
    assert [c.changes for c in result.repairs_from_f] == [["coupon"], ["express"]]
    assert [c.changes for c in result.triggers_from_g] == [result.keys]
    existing = subprocess.check_output(
        ["docker", "--host", runner.ENDPOINT, "ps", "-a", "--filter",
         "label=reproai.trial", "--format", "{{.Names}}"], timeout=5, text=True)
    assert not {"drift-" + uid.hex for uid in ids}.intersection(existing.splitlines())


@pytest.mark.parametrize("setting,value,reason", [
    ("TRIAL_SECONDS", 0.001, "TIMEOUT"), ("LIMIT", 8, "OUTPUT_LIMIT"),
])
def test_fail_closed(monkeypatch, setting, value, reason):
    monkeypatch.setattr(runner, setting, value)
    trial = runner.run(driftscan.checkout().working)
    assert trial.outcome.reason == reason
    assert not subprocess.check_output(
        ["docker", "--host", runner.ENDPOINT, "ps", "-aq", "--filter",
         "label=reproai.trial=drift-" + trial.id.hex], timeout=5)
