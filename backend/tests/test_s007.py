import copy
import hashlib
import json
import subprocess
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app import bugdna, driftscan, replay, runner
from backend.app.contracts import Failure, Trial
from backend.app.store import Store
from benchmarks.evaluate import wide_oracle, wide_results


def test_late_success_still_times_out(monkeypatch):
    # Simulate resuming after the subprocess already exited successfully.
    clock = Mock(side_effect=[3.0, 14.0])
    monkeypatch.setattr(runner.time, "monotonic", clock)
    times = {}
    with pytest.raises(subprocess.TimeoutExpired):
        runner.timed(times, "execute", 10, lambda: "success")
    assert times == {"execute": 11000}


@pytest.mark.parametrize("phase", ["image", "inspect", "exit_check"])
def test_identify_deadline(monkeypatch, phase):
    def expire(*args):
        raise subprocess.TimeoutExpired(phase, 5)
    monkeypatch.setattr(runner, "execute", expire)
    trial = runner.run(driftscan.checkout().working)
    assert trial.timeout_phase == phase
    assert trial.outcome == Failure(reason="TIMEOUT")


def test_only_fixed_harness(monkeypatch):
    launch = Mock()
    monkeypatch.setattr(subprocess, "run", launch)
    assert runner.run({}, case="../../checkout").outcome.reason == "RUNNER_ERROR"
    assert runner.run({}, case="shards").outcome.reason == "RUNNER_ERROR"
    assert not launch.called


def test_observation_link_and_runtime(tmp_path):
    original = replay.load(bugdna.ROOT / "evidence/checkout-091e16d5.json")
    iterator = iter(original["investigation"]["trials"] * 2)

    def recorded(config, trial_id):
        return Trial(id=trial_id, outcome=next(iterator)["outcome"],
                     elapsed_ms=2, phases_ms={"execute": 1})

    db = Store(tmp_path / "test.db")
    first = db.reserve(bugdna.manifest())
    db.execute(first, recorded)
    second = db.reserve(bugdna.manifest(), first)
    db.execute(second, recorded)
    parent, child = db.read(first), db.read(second)
    assert replay.verify(bugdna.export(child)) == "CURRENT"
    assert child["provenance"]["parent"]["sha256"] == replay.checksum(parent)
    assert child["provenance"]["policy"]["execution_seconds"] == 10
    assert replay.compare(parent, child)["status"] == "MATCH"
    corrupted = copy.deepcopy(child)
    corrupted["trials"][0]["phases_ms"]["execute"] = 7
    assert not db.sealed(corrupted)
    with pytest.raises(ValueError, match="trial record"):
        replay.verify(bugdna.export(corrupted))
    parent["id"] = str(uuid4())
    with pytest.raises(ValueError, match="parent checksum"):
        replay.compare(parent, child)


def test_new_families_have_independent_ground_truth():
    for case, expected in wide_oracle().items():
        keys = driftscan.compare(driftscan.snapshot(case))
        assert len(keys) == expected["factors"]
        assert tuple(keys) == driftscan.WIDE[case]
        # A failure occurs iff at least one listed trigger is present from G.
        full = len(expected["rows"]) - 1
        for mask, expected_code in enumerate(expected["rows"]):
            fails = any((full ^ mask) & t == t for t in expected["triggers"])
            assert fails == (expected_code == "F")


def test_wide_results_recompute():
    data = json.loads((bugdna.ROOT / "evidence/driftbench-S007.json").read_text())
    result = wide_results(copy.deepcopy(data["observations"]))
    assert result == data
    for observation in data["observations"]:
        rows = observation["result"]["rows"]
        assert len(rows) == 2 ** len(observation["result"]["keys"])
        assert all(len(r["trials"]) == 2 for r in rows)
        assert all(t["phases_ms"] for r in rows for t in r["trials"])
    checksum = result.pop("results_sha256")
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(payload).hexdigest() == checksum
