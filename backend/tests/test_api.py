import hashlib
import json
import threading
import time
from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from backend.app import bugdna, runner
from backend.app.contracts import Failure, Trial
from backend.app.main import HOST, PREFIX, create_app
from backend.app.store import Store

ORIGIN = "http://" + HOST
RUNS = PREFIX + "/runs"
BODY = {"fixture_id": "checkout"}


def authorize(client):
    response = client.get(PREFIX + "/session", headers={"X-Drift-Bootstrap": "1"})
    client.headers.update({"Origin": ORIGIN, "X-Drift-Token": response.json()["token"]})


def test_admission(tmp_path):
    with TestClient(create_app(tmp_path / "db"), base_url=ORIGIN) as c:
        assert c.get(PREFIX + "/session").status_code == 403
        assert c.post(RUNS, json=BODY).status_code == 403
        authorize(c)
        assert c.get(PREFIX + "/health").json()["status"] == "ok"
        assert c.get(PREFIX + "/fixtures").json()[0]["id"] == "checkout"
        for headers in ({"Host": "other"}, {"Origin": "https://other"}, {"X-Drift-Token": "bad"}):
            assert c.post(RUNS, json=BODY, headers=headers).status_code == 403
        for body in ({"fixture_id": "unknown"}, BODY | {"command": "x"},
                     BODY | {"image": "x"}, BODY | {"env": {}}, BODY | {"path": ".."}):
            assert c.post(RUNS, json=body).status_code == 422
        assert c.post(RUNS, json={"a": "x" * 4100}).status_code == 413
        assert c.get(RUNS).json() == []


def test_partial_export_and_restart(tmp_path):
    gate = threading.Event()

    def timeout(config, trial_id):
        gate.wait(3)
        return Trial(id=trial_id, elapsed_ms=1, outcome=Failure(reason="TIMEOUT"))

    path = tmp_path / "db"
    with TestClient(create_app(path, timeout), base_url=ORIGIN) as c:
        authorize(c)
        start = c.post(RUNS, json=BODY)
        assert start.status_code == 202
        url = start.headers["Location"]
        assert c.post(RUNS, json=BODY).status_code == 409
        assert c.get(url + "/bugdna").status_code == 409
        gate.set()
        for _ in range(100):
            if c.get(url).json()["ended"]:
                break
            time.sleep(.02)
    with TestClient(create_app(path), base_url=ORIGIN) as c:
        authorize(c)
        item = c.get(url).json()
        assert item["state"] == "INCONCLUSIVE"
        assert len(item["trials"]) == 2
        assert item["result"]["repairs_from_f"] is None
        assert c.get(RUNS).json()[0]["completed"] == 2
        bundle = c.get(url + "/bugdna").json()
        assert bundle["investigation"] == item
        canonical = json.dumps(item, sort_keys=True, separators=(",", ":")).encode()
        assert hashlib.sha256(canonical).hexdigest() == bundle["investigation_sha256"]


def test_interrupted(tmp_path):
    path = tmp_path / "db"
    store = Store(path)
    uid = store.reserve(bugdna.manifest())
    restored = Store(path)
    assert restored.read(uid)["reason"] == "INTERRUPTED"
    assert restored.read(uid)["state"] == "UNRESOLVED"


def test_recovery_waits_for_absence(tmp_path, monkeypatch):
    path = tmp_path / "db"
    store = Store(path)
    uid = store.reserve(bugdna.manifest())
    with store.db() as db:
        db.execute("UPDATE runs SET active_trial=? WHERE id=?", ("a" * 32, uid))
    monkeypatch.setattr("backend.app.runner.confirmed_absent", lambda marker: False)
    assert Store(path).history()[0]["blocked"]
    monkeypatch.setattr("backend.app.runner.confirmed_absent", lambda marker: True)
    assert not Store(path).history()[0]["blocked"]


def test_delayed_docker_create(monkeypatch):
    monkeypatch.setattr(runner.time, "sleep", lambda _: None)
    manage = Mock(side_effect=[b"", b"owned-id", b""])
    runner.cleanup_pending_create(manage, "drift-test")
    manage.assert_called_with("rm", "-f", "owned-id")
    with pytest.raises(runner.CleanupFailed):
        runner.cleanup_pending_create(Mock(return_value=b""), "drift-test")
