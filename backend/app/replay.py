"""Validate observations as data only. No external input selects executable content."""
import json
from uuid import UUID

from . import bugdna, causallab, driftscan
from .contracts import Investigation
from .guardcheck import unique

# Canonical manifest verified against d8563b6 before S006 edits. The checkout
# fixture, image, input domain and guard definitions remain pinned.
S005 = "e44e51073e0cec7095cbd3c34bab5f8d6d9c1f8ca2193c205461bac2fa8c64be"


def checksum(data):
    return bugdna.digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def verify(bundle):
    if bundle["schema_version"] != 1:
        raise ValueError("unsupported schema")
    item = bundle["investigation"]
    if checksum(item) != bundle["investigation_sha256"]:
        raise ValueError("checksum mismatch")
    UUID(item["id"])
    manifest = item["manifest"]
    current = bugdna.manifest()
    legacy = checksum(manifest) == S005
    if (not legacy and checksum(manifest) != checksum(current)) or (
            manifest["image"] != current["image"] or
            manifest["files_sha256_lf"]["benchmarks/checkout.py"] !=
            current["files_sha256_lf"]["benchmarks/checkout.py"]):
        raise ValueError("workload unavailable")
    result = Investigation.model_validate_json(json.dumps(item["result"]))
    if (result.state != "COMPLETE" or item["state"] != result.state or not item["ended"]
            or checksum(item["snapshot"]) != checksum(driftscan.checkout().model_dump())):
        raise ValueError("requires complete local checkout")
    trials = [trial for row in result.rows for trial in row.trials]
    if len({trial.id for trial in trials}) != 16 or len(item["trials"]) != 16:
        raise ValueError("invalid trial identities")
    index = 0
    for row in result.rows:
        for attempt, trial in enumerate(row.trials, 1):
            entry = item["trials"][index]
            measured = {k: entry[k] for k in ("mask", "attempt", "outcome", "elapsed_ms", "id")}
            expected = dict(mask=row.mask, attempt=attempt, **trial.model_dump(mode="json"))
            if checksum(measured) != checksum(expected):
                raise ValueError("trial record mismatch")
            index += 1
    it = iter(trials)
    if causallab.investigate(lambda _: next(it)) != result:
        raise ValueError("derived verdict mismatch")
    return "S005_COMPATIBLE" if legacy else "CURRENT"


def normalized(record):
    values = {}
    for trial in record["trials"]:
        key = trial["mask"], trial["attempt"]
        outcome = trial["outcome"]
        for name in ("reason", "target", "signature"):
            if name in outcome:
                values[(*key, name)] = outcome[name]
        for guard, passed in outcome.get("guards", {}).items():
            values[(*key, "guard." + guard)] = passed
    result = record["result"] or {}
    for row in result.get("rows", []):
        values[row["mask"], 0, "verdict"] = row["verdict"]
    for field in ("repairs_from_f", "triggers_from_g"):
        for candidate in result.get(field) or []:
            values[candidate["mask"], 0, field] = candidate["changes"]
    return values


def compare(parent, child):
    before, after = normalized(parent), normalized(child)
    differences = []
    for key in sorted(before.keys() | after.keys()):
        old, new = before.get(key, "MISSING"), after.get(key, "MISSING")
        if old != new:
            mask, attempt, field = key
            differences.append(dict(mask=mask, attempt=attempt or None, field=field,
                                    before=old, after=new))
    complete = parent["state"] == child["state"] == "COMPLETE"
    fresh = not {t["id"] for t in parent["trials"]}.intersection(t["id"] for t in child["trials"])
    status = ("INCONCLUSIVE" if not complete or not fresh else
              "DIVERGED" if differences else "MATCH")
    return dict(parent_id=parent["id"], child_id=child["id"], status=status,
                differences=differences)


def load(path):
    if path.stat().st_size > 1048576:
        raise ValueError("oversized bundle")
    bundle = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    verify(bundle)
    return bundle


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Offline BugDNA verification. Never executes uploads.")
    parser.add_argument("bundle", type=Path)
    parser.add_argument("second", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        bundle = load(args.bundle)
        report = {"checksum": "VALID", "manifest": verify(bundle)}
        if args.second:
            report.update(compare(bundle["investigation"], load(args.second)["investigation"]))
        print(json.dumps(report, indent=2))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError, RecursionError):
        parser.error("invalid, incomplete or incompatible evidence")
