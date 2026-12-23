"""Offline audit of the published 4–6 factor evaluation. Executes no fixtures."""
import csv
import io
import json
from collections import defaultdict
from math import ceil
from statistics import median

from backend.app.guardcheck import unique
from benchmarks.evaluate import ROOT, wide_results


def verify():
    path = ROOT / "evidence/driftbench-S007.json"
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    # Round-trip through a separate copy because scoring annotates observations.
    rebuilt = wide_results(json.loads(json.dumps(data["observations"])))
    if data != rebuilt:
        raise ValueError("Evaluation or checksum mismatch")
    csv_data = io.StringIO()
    writer = csv.DictWriter(csv_data, fieldnames=list(rebuilt["comparisons"][0]))
    writer.writeheader()
    writer.writerows(rebuilt["comparisons"])
    if path.with_suffix(".csv").read_text(encoding="utf-8") != csv_data.getvalue().replace("\r\n", "\n"):
        raise ValueError("Comparison CSV mismatch")

    timings = defaultdict(list)
    for item in rebuilt["observations"]:
        for row in item["result"]["rows"]:
            for trial in row["trials"]:
                timings["total"].append(trial["elapsed_ms"])
                for phase, duration in trial["phases_ms"].items():
                    timings[phase].append(duration)
    return {"results_sha256": rebuilt["results_sha256"],
            "trial_count": len(timings["total"]),
            "phase_ms": {key: dict(count=len(values), median=median(values),
                                   p95=sorted(values)[ceil(.95 * len(values)) - 1],
                                   maximum=max(values))
                         for key, values in timings.items()}}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
