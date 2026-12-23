"""Offline release review. Uses only the standard library and fixed repository paths."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def classify(pair):
    a, b = pair
    if a != b or "reason" in a:
        return "INCONCLUSIVE"
    require(set(a["guards"]) == {"captured_once", "correct_total"}, "missing guard")
    require(all(type(v) is bool for v in a["guards"].values()), "invalid guard")
    if a["target"] == "FAIL" and a["signature"] == "amount_mismatch":
        return "REPRODUCED"
    require(a["target"] == "PASS" and a["signature"] is None, "unexpected target")
    return "VERIFIED" if all(a["guards"].values()) else "REJECTED"


def check_matrix(result, seen):
    keys = result["keys"]
    snap = result["snapshot"]
    g, f = snap["working"], snap["failing"]
    require(g.keys() == f.keys() and keys == sorted(k for k in f if f[k] != g[k]), "invalid diff")
    size = 2 ** len(keys)
    rows = result["rows"]
    require(1 <= len(keys) <= 6 and size == result["expected"] == len(rows), "coverage")
    require({r["mask"] for r in rows} == set(range(size)), "missing mask")
    normalized, verdicts = {}, {}
    for row in rows:
        mask = row["mask"]
        cfg = dict(f)
        for i, key in enumerate(keys):
            if mask & (1 << i):
                cfg[key] = g[key]
        require(cfg == row["config"], "wrong configuration")
        trials = row["trials"]
        require(len(trials) == 2, "wrong trial count")
        for t in trials:
            require(t["id"] not in seen, "reused trial identity")
            seen.add(t["id"])
        normalized[mask] = [t["outcome"] for t in trials]
        verdicts[mask] = classify(normalized[mask])
        require(verdicts[mask] == row["verdict"], "verdict disagreement")
    require(verdicts[0] == "REPRODUCED" and verdicts[size - 1] == "VERIFIED", "invalid controls")
    count = sum(v != "INCONCLUSIVE" for v in verdicts.values())
    complete = count == size
    require(count == result["conclusive"], "invalid coverage")
    require(result["state"] == ("COMPLETE" if complete else "UNRESOLVED"), "invalid state")
    for field, baseline, verdict in (("repairs_from_f", f, "VERIFIED"),
                                     ("triggers_from_g", g, "REPRODUCED")):
        if not complete:
            require(result[field] is None, "unsupported exhaustive claim")
            continue
        # Compare strict subsets of actual changed key names, independent of engine masks.
        changes = {r["mask"]: frozenset(k for k in keys if r["config"][k] != baseline[k])
                   for r in rows if verdicts[r["mask"]] == verdict}
        wanted = {(m, s) for m, s in changes.items() if not any(t < s for t in changes.values())}
        actual = [(c["mask"], frozenset(c["changes"])) for c in result[field]]
        require(wanted == set(actual) and len(actual) == len(wanted), "incorrect minimal family")
    return normalized


def review():
    seen = set()
    report = {}
    for stage in ("S006", "S007"):
        path = EVIDENCE / f"driftbench-{stage}.json"
        data = load(path)
        if stage == "S007":
            require(data.pop("results_sha256") == canonical(data), "evaluation checksum")
        original, repeated = {}, set()
        before = len(seen)
        complete = 0
        for obs in data["observations"]:
            result = obs["result"]
            case = result["fixture"]
            normalized = check_matrix(result, seen)
            complete += result["state"] == "COMPLETE"
            if obs["repeat"] == 1:
                require(case not in original, "duplicate scenario")
                original[case] = normalized
            else:
                require(obs["repeat"] == 2 and case not in repeated, "duplicate repeat")
                require((normalized == original[case]) == obs["reproduced"], "repeat disagreement")
                repeated.add(case)
        require(set(original) == repeated == set(data["expected"]), "suite mismatch")
        with path.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        require(rows == [{k: "" if v is None else str(v) for k, v in row.items()}
                         for row in data["comparisons"]], "CSV mismatch")
        report[stage] = dict(scenarios=len(original), trials=len(seen)-before,
                             complete=complete, comparisons=len(rows))
    demo = EVIDENCE / "demo-S007"
    verified = load(demo / "verification.json")
    for name, expected in verified["files"].items():
        require(Path(name).name == name and sha((demo / name).read_bytes()) == expected,
                "demo artifact mismatch")
    reference = None
    for prefix in ("", "repeat-"):
        for role in ("parent", "child"):
            bundle = load(demo / (prefix + role + ".json"))
            record = bundle["investigation"]
            require(canonical(record) == bundle["investigation_sha256"], "BugDNA checksum")
            if role == "parent":
                link = {"id": record["id"], "sha256": canonical(record)}
            else:
                require(record["provenance"]["parent"] == link, "replay parent mismatch")
            observed = check_matrix(record["result"], seen)
            if reference is None:
                reference = observed
            require(reference == observed, "demo divergence")
    report["unique_primary_and_demo_trials"] = len(seen)
    return report


if __name__ == "__main__":
    print(json.dumps(review(), indent=2))
