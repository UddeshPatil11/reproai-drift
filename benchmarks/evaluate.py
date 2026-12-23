"""Score bounded, paired queries over immutable measured trial matrices."""
import csv
import hashlib
import json
import sys
from pathlib import Path

from backend.app import causallab, runner
from backend.app.contracts import Investigation

ROOT = Path(__file__).resolve().parents[1]
ORACLE = json.loads((ROOT / "benchmarks/expected.json").read_text())


def wide_oracle():
    # Independent success criteria: each listed minimal repair is sufficient
    # when additional working switches are set in these three monotone cases.
    cases = json.loads((ROOT / "benchmarks/wide_expected.json").read_text())
    for spec in cases.values():
        spec["rows"] = "".join(
            "V" if any(m & fix == fix for fix in spec["repairs"]) else "F"
            for m in range(1 << spec["factors"]))
    return cases
METHODS = ("Diff", "OFAT", "ddmin", "ReproAI")
VERDICTS = dict(F="REPRODUCED", V="VERIFIED", R="REJECTED",
                U="INCONCLUSIVE", X="INCONCLUSIVE")


def ddmin(full, interesting):
    """Ordered contiguous partitions, subsets first, then complements."""
    current, granularity = full, 2
    while current.bit_count() > 1:
        bits = [1 << i for i in range(full.bit_length()) if current & (1 << i)]
        boundaries = [len(bits) * i // granularity for i in range(granularity + 1)]
        parts = [sum(bits[i:j]) for i, j in zip(boundaries, boundaries[1:])]
        found = next((part for part in parts if interesting(part)), None)
        if found is not None:
            current, granularity = found, 2
            continue
        found = next((current ^ part for part in parts if interesting(current ^ part)), None)
        if found is not None:
            current, granularity = found, max(2, granularity - 1)
        elif granularity == len(bits):
            break
        else:
            granularity = min(len(bits), granularity * 2)
    return current


def query(result, method):
    rows = {r.mask: r for r in result.rows}
    full = result.expected - 1
    visited = set()

    def observe(mask):
        visited.add(mask)
        return rows[mask].verdict

    if method == "Diff":
        return [full], [], visited
    if method == "ReproAI":
        triggers = result.triggers_from_g or []
        repairs = result.repairs_from_f or []
        return sorted(full ^ x.mask for x in triggers), sorted(x.mask for x in repairs), set(rows)
    if observe(full) != "VERIFIED" or observe(0) != "REPRODUCED":
        return [], [], visited

    def cause(delta):
        return observe(full ^ delta) == "REPRODUCED"

    def repair(delta):
        return observe(delta) == "VERIFIED"

    if method == "OFAT":
        bits = [1 << i for i in range(len(result.keys))]
        return [x for x in bits if cause(x)], [x for x in bits if repair(x)], visited
    if method != "ddmin":
        raise ValueError(method)
    return [ddmin(full, cause)], [ddmin(full, repair)], visited


def score(item, method, oracle=ORACLE):
    result = Investigation.model_validate_json(json.dumps(item["result"]))
    expected = oracle[result.fixture]
    causes, repairs, visited = query(result, method)
    rows = [r for r in result.rows if r.mask in visited]
    trials = [t for row in rows for t in row.trials]
    correct = expected["repairs"]
    row_codes = expected["rows"]
    return dict(repeat=item["repeat"], case=result.fixture, method=method,
                triggers=causes, repairs=repairs, masks=sorted(visited),
                exact_cause=causes == expected["triggers"] if correct else None,
                exact_repair=repairs == correct if correct else None,
                recovered=len(set(repairs).intersection(correct)) if correct else None,
                required=len(correct) if correct else None,
                false_verified=sum(row_codes[m] != "V" for m in repairs),
                rejected=sum(r.verdict == "REJECTED" and row_codes[r.mask] == "R" for r in rows),
                inconclusive=sum(r.verdict == "INCONCLUSIVE" for r in rows),
                configurations=len(rows), trials=len(trials),
                trial_ms=sum(t.elapsed_ms for t in trials))


def validate(items, oracle=ORACLE):
    seen = set()
    previous = {}
    for item in items:
        result = Investigation.model_validate_json(json.dumps(item["result"]))
        case = result.fixture
        if item["image"] != runner.IMAGE or item["source"] != runner.harness(case)[1]:
            raise ValueError("unapproved workload")
        trials = [t for row in result.rows for t in row.trials]
        ids = {t.id for t in trials}
        if seen & ids or len(ids) != 2 * result.expected:
            raise ValueError("missing or reused trials")
        seen.update(ids)
        ordered = iter(trials)
        if causallab.investigate(lambda _: next(ordered), case) != result:
            raise ValueError("inconsistent matrix")
        codes = oracle[case]["rows"]
        if result.expected != len(codes):
            raise ValueError("unexpected configuration count")
        match = True
        normalized = {}
        for row in result.rows:
            code = codes[row.mask]
            outcomes = [t.outcome.model_dump() for t in row.trials]
            normalized[row.mask] = outcomes
            if code == "X":
                expected = [{"reason": "UNRELATED_FAILURE"}] * 2
            else:
                expected = []
                for mark in ("VF" if code == "U" else code * 2):
                    expected.append(dict(target="FAIL" if mark == "F" else "PASS",
                                         signature="amount_mismatch" if mark == "F" else None,
                                         guards=dict(captured_once=mark == "V", correct_total=mark == "V")))
            match &= row.verdict == VERDICTS[code] and outcomes == expected
        item["oracle_match"] = match
        item["reproduced"] = previous[case] == normalized if case in previous else None
        previous[case] = normalized


def evaluate(items, oracle=ORACLE):
    wanted = {(i, case) for i in (1, 2) for case in oracle}
    if len(items) != len(wanted) or {(i["repeat"], i["result"]["fixture"]) for i in items} != wanted:
        raise ValueError("two complete sweeps required")
    validate(items, oracle)
    rows = [score(i, m, oracle) for i in items for m in METHODS]
    summaries = []
    for method in METHODS:
        subset = [row for row in rows if row["method"] == method]
        totals = {k: sum(r[k] or 0 for r in subset) for k in (
            "exact_cause", "exact_repair", "recovered", "required", "false_verified",
            "rejected", "inconclusive", "configurations", "trials", "trial_ms")}
        summaries.append(dict(method=method, scorable=sum(r["required"] is not None for r in subset),
                              proposed=sum(len(r["repairs"]) for r in subset), **totals))
    return dict(synthetic=True, scenarios=len(oracle), expected=oracle, summary=summaries,
                observations=items, comparisons=rows)


def wide_results(items):
    data = evaluate(items, wide_oracle())
    digest = lambda path: hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    reference = items[0]["engine_files"]
    if any(i["engine_files"] != reference for i in items):
        raise ValueError("mixed engine versions")
    for filename in ("collect.py", "runner.py", "contracts.py", "driftscan.py", "causallab.py",
                     "guardcheck.py", "frontier.py", "awake.py"):
        directory = "benchmarks" if filename == "collect.py" else "backend/app"
        if reference[filename] != digest(ROOT / directory / filename):
            raise ValueError("engine digest mismatch")
    data["provenance"] = {name: digest(ROOT / "benchmarks" / name)
                          for name in ("wide_expected.json", "evaluate.py", "allocation.py")}
    if data["provenance"]["allocation.py"] != runner.ALLOCATION:
        raise ValueError("fixture digest mismatch")
    data["results_sha256"] = hashlib.sha256(json.dumps(
        data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return data


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("matrix", type=Path)
    parser.add_argument("--wide", action="store_true")
    args = parser.parse_args()
    items = [json.loads(line) for line in args.matrix.read_text().splitlines()]
    data = wide_results(items) if args.wide else evaluate(items)
    path = ROOT / "evidence" / ("driftbench-S007.json" if args.wide else "driftbench-S006.json")
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data["comparisons"][0]))
        writer.writeheader()
        writer.writerows(data["comparisons"])
    print(data["summary"])
    for item in data["observations"]:
        if not item["oracle_match"] or item["reproduced"] is False:
            print("Review", item["repeat"], item["result"]["fixture"])
