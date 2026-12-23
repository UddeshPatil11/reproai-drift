"""Fresh, loopback-only end-to-end demonstration using the approved checkout."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from filelock import FileLock

from backend.app import bugdna, main, replay, runner


def preflight():
    for name in ("node", "npm.cmd" if os.name == "nt" else "npm", "docker"):
        if not shutil.which(name):
            raise SystemExit(f"Missing {name}. Follow docs/DEMO.md first.")
    bugdna.manifest()
    with tempfile.TemporaryDirectory() as empty:
        base = ["docker", "--config", empty, "--host", runner.ENDPOINT]
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP", "HOME")
               if k in os.environ}
        def query(*args):
            return subprocess.check_output(base + list(args), env=env, timeout=5,
                                           stderr=subprocess.DEVNULL, text=True).strip()
        try:
            if query("image", "inspect", "--format", "{{.Id}}", runner.IMAGE) != runner.IMAGE:
                raise SystemExit("Pinned image mismatch")
            if query("ps", "-aq", "--filter", "label=reproai.trial"):
                raise SystemExit("Check existing trial containers before a demo.")
        except subprocess.SubprocessError:
            raise SystemExit("Check Docker Desktop and the pinned image. No experiment started.")


def demonstrate(folder, show):
    preflight()
    frontend = bugdna.ROOT / "frontend"
    dist = folder / "dist"
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    subprocess.run([npm, "run", "build", "--", "--outDir", str(dist)],
                   check=True, cwd=frontend, timeout=120)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        main.HOST = f"127.0.0.1:{port}"
        app = main.create_app(folder / "demo.sqlite3", dist=dist)
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                             proxy_headers=False, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Local service failed to start")
                time.sleep(.1)
            subprocess.run(["node", "demo.mjs", str(port), str(folder), "show" if show else "test"],
                           cwd=frontend, check=True, timeout=480)
        finally:
            server.should_exit = True
            thread.join()
    parent = replay.load(folder / "parent.json")["investigation"]
    child = replay.load(folder / "child.json")["investigation"]
    report = replay.compare(parent, child)
    report["files"] = {p.name: bugdna.digest(p.read_bytes()) for p in folder.iterdir()
                       if p.suffix in {".png", ".json"}}
    (folder / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["status"], parent["id"], child["id"], flush=True)
    if report["status"] != "MATCH":
        raise SystemExit("Review the divergence report")
    preflight()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--show", action="store_true", help="Present the workflow in Chrome")
    args = parser.parse_args()
    artifacts = bugdna.ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with FileLock(artifacts / "driftbench.lock", timeout=0):
        folder = Path(tempfile.mkdtemp(prefix="demo-", dir=artifacts))
        print("Demo evidence:", folder, flush=True)
        demonstrate(folder, args.show)
