"""Collect two fresh, serial Docker matrices. No oracle is loaded here."""
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from filelock import FileLock
from backend.app import causallab, driftscan, runner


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


def collect(path):
    with path.open("x", encoding="utf-8") as output:
        for repeat in (1, 2):
            for case in ("checkout", *driftscan.FACTORS):
                stamp = datetime.now(UTC).isoformat()
                item = sweep(case)
                source = runner.SOURCE if case == "checkout" else runner.PAYMENTS
                print(json.dumps(dict(started=stamp, repeat=repeat, image=runner.IMAGE,
                                      source=source, **item)), file=output, flush=True)
                result = item["result"]
                print(repeat, case, result["state"], item["seconds"], flush=True)
                if result["reason"] in ("RUNNER_ERROR", "CLEANUP_FAILED"):
                    raise RuntimeError(result["reason"])


if __name__ == "__main__":
    directory = Path("artifacts")
    directory.mkdir(exist_ok=True)
    with FileLock(directory / "driftbench.lock", timeout=0):
        collect(directory / f"matrices-{time.time_ns()}.jsonl")
