"""Collect two fresh, serial Docker matrices. No oracle is loaded here."""
import json
import argparse
import hashlib
import platform
import time
from datetime import UTC, datetime
from pathlib import Path

from filelock import FileLock
from backend.app import causallab, driftscan, runner
from backend.app.awake import active_sweep


def sweep(case):
    attempts = {}

    def trial(config):
        key = tuple(sorted(config.items()))
        attempts[key] = attempts.get(key, 0) + 1
        return runner.run(config, case=case, attempt=attempts[key])

    start = time.monotonic()
    result = causallab.investigate(trial, case)
    return {"seconds": round(time.monotonic() - start, 3),
            "result": result.model_dump(mode="json")}


def collect(path, wide=False):
    cases = driftscan.WIDE if wide else ("checkout", *(k for k in driftscan.FACTORS if k not in driftscan.WIDE))
    root = Path(__file__).resolve().parents[1]
    files = [Path(__file__), *[root / "backend/app" / (name + ".py") for name in
             ("runner", "contracts", "driftscan", "causallab", "guardcheck", "frontier", "awake")]]
    hashes = {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files}
    with path.open("x", encoding="utf-8") as output, active_sweep() as awake:
        for repeat in (1, 2):
            for case in cases:
                stamp = datetime.now(UTC).isoformat()
                item = sweep(case)
                source = runner.harness(case)[1]
                print(json.dumps(dict(started=stamp, repeat=repeat, image=runner.IMAGE,
                                      engine_files=hashes, python=platform.python_version(),
                                      idle_request=awake,
                                      source=source, **item)), file=output, flush=True)
                result = item["result"]
                print(repeat, case, result["state"], item["seconds"], flush=True)
                if result["reason"] in ("RUNNER_ERROR", "CLEANUP_FAILED"):
                    raise RuntimeError(result["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wide", action="store_true")
    args = parser.parse_args()
    directory = Path("artifacts")
    directory.mkdir(exist_ok=True)
    with FileLock(directory / "driftbench.lock", timeout=0):
        prefix = "wide" if args.wide else "matrices"
        collect(directory / f"{prefix}-{time.time_ns()}.jsonl", args.wide)
