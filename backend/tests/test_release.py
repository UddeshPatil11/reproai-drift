"""Release acceptance checks with local policy data only."""
import json

import pytest
from fastapi.testclient import TestClient

from backend.app import runner
from backend.app.main import HOST, PREFIX, create_app
from scripts.review_evidence import EVIDENCE, check_matrix, load


def test_review_rejects_changed_guard_or_missing_repair():
    for change in ("guard", "repair"):
        result = load(EVIDENCE / "demo-S007/parent.json")["investigation"]["result"]
        if change == "guard":
            result["rows"][0]["trials"][0]["outcome"]["guards"]["correct_total"] = False
        else:
            result["repairs_from_f"].pop()
        with pytest.raises(ValueError):
            check_matrix(result, set())


def test_release_api_is_checkout_only(tmp_path):
    launches = []

    def no_executor(*args, **kwargs):
        launches.append(True)
        raise AssertionError("launch was not expected")

    origin = "http://" + HOST
    with TestClient(create_app(tmp_path / "audit.db", no_executor), base_url=origin) as client:
        bootstrap = {"X-Drift-Bootstrap": "1"}
        assert client.get(PREFIX + "/session", headers=bootstrap | {"Sec-Fetch-Site": "cross-site"}).status_code == 403
        session = client.get(PREFIX + "/session", headers=bootstrap)
        assert session.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in session.headers["content-security-policy"]
        client.headers.update({"X-Drift-Token": session.json()["token"], "Origin": origin})
        for case in ("routes", "quorum", "shards", "single", "pair"):
            assert client.post(PREFIX + "/runs", json={"fixture_id": case}).status_code == 422
        duplicate = b'{"fixture_id":"checkout","fixture_id":"checkout"}'
        assert client.post(PREFIX + "/runs", content=duplicate,
                           headers={"Content-Type":"application/json"}).status_code == 422
        assert client.get(PREFIX + "/runs").json() == []
    assert not launches


@pytest.mark.parametrize("field,value", [
    ("NetworkMode", "bridge"), ("Privileged", True), ("ReadonlyRootfs", False),
    ("Memory", 0), ("NanoCpus", 0), ("PidsLimit", 0), ("CapAdd", ["X"]),
    ("Binds", ["unexpected"]), ("SecurityOpt", []), ("Devices", ["unexpected"]),
])
def test_policy_mismatch_refused(field, value):
    # Independent fixed policy expectations. This fixture is never sent to Docker.
    host = dict(NetworkMode="none", ReadonlyRootfs=True, Privileged=False,
                Memory=268435456, MemorySwap=268435456, NanoCpus=1000000000,
                PidsLimit=32, IpcMode="private", PidMode="", CapDrop=["ALL"],
                CapAdd=None, SecurityOpt=["no-new-privileges"], LogConfig={"Type":"none"},
                Binds=None, Devices=[], Tmpfs={"/tmp":"rw,noexec,nosuid,nodev,size=16777216"})
    args = ["-I", "-B", "-S", "-", "110"]
    config = dict(Image=runner.IMAGE, User="65532:65532", Cmd=args,
                  Entrypoint=["/usr/local/bin/python"], Env=[])
    info = dict(HostConfig=host, Config=config, Name="/test", Mounts=[])
    runner.check_policy(info, "test", args)
    host[field] = value
    with pytest.raises(ValueError, match="unexpected container policy"):
        runner.check_policy(info, "test", args)


def test_release_lockfiles():
    root = EVIDENCE.parent
    python = (root / "backend/requirements-windows.lock").read_text().splitlines()
    assert [line.split()[0] for line in python] == (root / "backend/constraints-windows.txt").read_text().splitlines()
    assert all(len(line.split(" --hash=sha256:")[-1]) == 64 for line in python)
    npm = json.loads((root / "frontend/package-lock.json").read_text())
    for name, package in npm["packages"].items():
        if name:
            if package.get("inBundle"):
                # npm verifies the containing tarball for bundled dependencies.
                package = npm["packages"][name.rsplit("/node_modules/", 1)[0]]
            assert package["resolved"].startswith("https://registry.npmjs.org/")
            assert package["integrity"].startswith("sha512-")
