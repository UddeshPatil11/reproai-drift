import copy
import json
import time

import pytest
from fastapi.testclient import TestClient

from backend.app import bugdna, replay
from backend.app.main import HOST, PREFIX, create_app
from backend.app.contracts import Trial
from benchmarks.evaluate import ddmin, evaluate, ORACLE


def original():
    return replay.load(bugdna.ROOT / "evidence/checkout-091e16d5.json")


def test_archive_and_tamper():
    bundle = original()
    assert replay.verify(bundle) == "S005_COMPATIBLE"
    item = bundle["investigation"]
    item["manifest"]["image"] = "other"
    with pytest.raises(ValueError, match="checksum"):
        replay.verify(bundle)
    with pytest.raises(ValueError, match="workload"):
        replay.verify(bugdna.export(item))
    item = original()["investigation"]
    item["result"]["repairs_from_f"].pop()
    with pytest.raises(ValueError, match="derived"):
        replay.verify(bugdna.export(item))


def test_guard_divergence_and_missing():
    parent = original()["investigation"]
    child = copy.deepcopy(parent)
    assert replay.compare(parent, child)["status"] == "INCONCLUSIVE"
    for i, trial in enumerate(child["trials"]):
        trial["id"] = str(i)
    assert replay.compare(parent, child)["status"] == "MATCH"
    child["trials"][0]["outcome"]["guards"]["correct_total"] = False
    diff = replay.compare(parent, child)
    assert diff["status"] == "DIVERGED"
    assert diff["differences"] == [dict(mask=7, attempt=1, field="guard.correct_total",
                                         before=True, after=False)]
    child["trials"].pop()
    child["state"] = "UNRESOLVED"
    assert replay.compare(parent, child)["status"] == "INCONCLUSIVE"


def test_http_replay(tmp_path):
    # Recorded reports as a test double. The browser smoke test uses Docker.
    original_rows = original()["investigation"]["trials"]
    calls = []

    def run(config, trial_id):
        row = original_rows[len(calls) % 16]
        calls.append(trial_id)
        return Trial(id=trial_id, elapsed_ms=1, outcome=row["outcome"])

    app = create_app(tmp_path / "db", run)
    with TestClient(app, base_url="http://" + HOST) as client:
        token = client.get(PREFIX + "/session", headers={"X-Drift-Bootstrap":"1"}).json()["token"]
        client.headers.update({"X-Drift-Token": token, "Origin": "http://" + HOST})

        def wait(response):
            assert response.status_code == 202
            url = response.headers["location"]
            for _ in range(200):
                if client.get(url).json()["ended"]:
                    return url
                time.sleep(.025)
            pytest.fail("job timed out")

        url = wait(client.post(PREFIX + "/runs", json={"fixture_id":"checkout"}))
        parent = client.get(url).json()
        assert client.post(url + "/replays", json={"path":"bad"}).status_code == 422
        child = wait(client.post(url + "/replays", json={}))
        assert client.get(child + "/comparison").json()["status"] == "MATCH"
        assert client.get(url).json() == parent
        with app.state.store.db() as db:
            db.execute("UPDATE seals SET checksum='altered'")
        assert client.post(url + "/replays", json={}).status_code == 409
        assert len(set(calls)) == 32


def test_ddmin():
    assert ddmin(7, lambda delta: delta & 5 == 5) == 5
    assert ddmin(7, lambda delta: bool(delta & 1)) == 1


def test_recorded_replay():
    parent = original()["investigation"]
    child = replay.load(bugdna.ROOT / "evidence/replay-S006.json")["investigation"]
    assert replay.compare(parent, child)["status"] == "MATCH"
    assert child["id"] != parent["id"]


def test_supplementary_parity():
    evidence = bugdna.ROOT / "evidence"
    data = json.loads((evidence / "driftbench-S006.json").read_text())
    second = next(item for item in data["observations"]
                  if item["repeat"] == 2 and item["result"]["fixture"] == "parity")
    extra = json.loads((evidence / "parity-S006.json").read_text())
    def observations(result):
        return {r["mask"]: [t["outcome"] for t in r["trials"]] for r in result["rows"]}
    assert second["oracle_match"]
    assert observations(extra["result"]) == observations(second["result"])


def test_scoring_reproducible():
    data = json.loads((bugdna.ROOT / "evidence/driftbench-S006.json").read_text())
    assert len(ORACLE) >= 8
    assert evaluate(copy.deepcopy(data["observations"])) == data
    for row in data["comparisons"]:
        assert row["trials"] <= 2 * len(ORACLE[row["case"]]["rows"])
        assert row["trials"] == 2 * row["configurations"]
        assert not row["false_verified"]
    assert all(item["result"]["state"] == "UNRESOLVED" for item in data["observations"]
               if item["result"]["fixture"] in ("unstable", "unrelated"))
