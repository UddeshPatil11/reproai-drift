import hashlib
import json
import platform
import pydantic
from pathlib import Path

from . import driftscan, runner

ROOT = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def provenance(parent=None):
    """Only allowlisted runtime metadata, never raw environment or host names."""
    return {
        "version": 2,
        "runtime": {"python": platform.python_version(), "os": platform.system(),
                    "machine": platform.machine(), "pydantic": pydantic.__version__},
        "policy": {"management_seconds": runner.MANAGEMENT_SECONDS,
                   "execution_seconds": runner.TRIAL_SECONDS, "max_output_bytes": runner.LIMIT,
                   "docker_flags": list(runner.FLAGS)},
        "parent": parent,
    }


def manifest():
    paths = [ROOT / "benchmarks/checkout.py", ROOT / "backend/requirements-dev.txt",
             *sorted((ROOT / "backend/app").glob("*.py"))]
    files = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes().replace(b"\r\n", b"\n"))
             for p in paths}
    if files["benchmarks/checkout.py"] != runner.SOURCE:
        raise ValueError("fixture digest mismatch")
    keys = driftscan.compare(driftscan.checkout())
    return dict(fixture_id="checkout", image=runner.IMAGE, files_sha256_lf=files,
                keys=keys, configurations=2**len(keys), confirmations=2,
                signature="amount_mismatch", guards=["captured_once", "correct_total"])


def export(record):
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    return {
        "schema_version": 2 if "provenance" in record else 1,
        "investigation": record,
        "investigation_sha256": digest(canonical),
        "checksum_format": "Sorted compact JSON, ASCII escapes, UTF-8. File hashes normalize CRLF to LF.",
        "replay": [
            "Use the reviewed checkout repository matching files_sha256_lf and the pinned image.",
            "Follow README setup, then run .\\.venv\\Scripts\\python.exe -m backend.app.cli",
            "Compare target, signature and guards per mask and attempt, then both minimal lists. Ignore IDs and timing.",
        ],
        "limitations": [
            "Unsigned evidence. Verify source and image independently. No automatic execution on import.",
            "Only the synthetic checkout and its two payment guards are covered.",
            "Incomplete runs cannot establish exhaustive alternatives. Two trials cannot prove determinism.",
        ],
    }
