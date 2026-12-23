# ReproAI Drift · live demonstration

**Question to answer:** A checkout returns an amount mismatch when express shipping and a coupon are active. Which small changes restore payment, and which one merely makes the error disappear?

## Before presenting

Use the [Windows setup](../README.md) once. Install Chrome and keep Docker Desktop in Linux container mode. The pinned Python image must already be local. Do not launch another workload during a demo. The automated run builds its own frontend and uses a fresh SQLite database, so it can run alongside an idle dashboard without overwriting investigation history.

```powershell
Set-Location "E:\OpenAIxGfg 26\REPRO AI"
.\.venv\Scripts\python.exe -m benchmarks.verify
.\.venv\Scripts\python.exe -m scripts.demo
```

Both commands should exit successfully. Save the evidence folder printed by the launcher. A passing run ends with MATCH and the two investigation UUIDs. Budget for a frontend build and 32 serial container launches. Cold starts and workstation load affect the duration.

## Live walkthrough

Run `.\.venv\Scripts\python.exe -m scripts.demo --show` from PowerShell. It opens a temporary Chrome session with short pauses for explanation. For a self-paced walkthrough, use the regular local dashboard instead.

| Screen | What to show | Check |
| --- | --- | --- |
| New investigation | Compare working and failing flags. The fixed fixture has no live payment connection. | Three differences give eight configurations. |
| Overview | Follow the map from the failing baseline. Each edge changes one factor. | Two trials per assignment and complete coverage before claiming minimality. |
| Repair Frontier | Disable the coupon or disable express checkout. Each restores payment. | Masks 1 and 2 independently pass. |
| Rejected workaround | Expand Ignore mismatch. Its target says PASS while the payment ledger stays empty. | Mask 4 fails both guards. This preserves the original guard failures. |
| BugDNA | Export the original, select Verify and replay, and compare the independent child. | New trial IDs, linked parent checksum and zero normalized differences. |
| DriftBench | Select 4–6 factors · Allocation. Explain the increasing query budget and what partial methods leave out. | Measured synthetic evaluation loaded from disk. This screen does not start a benchmark sweep. |

The automation saves two JSON files, five screenshots, a verification summary, a local UI build and the database in a new ignored `artifacts/demo-*` directory. It uses a random loopback port, so the normal 8765 workspace is independent. Each invocation makes a fresh investigation and replay. No previous result is substituted if a step fails.

## Verify a saved run

```powershell
$demo = Get-ChildItem -Directory artifacts/demo-* | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe -m backend.app.replay "$($demo.FullName)\parent.json" "$($demo.FullName)\child.json"
docker ps -a --filter label=reproai.trial
```

Only compare files from the same run. The parent ID and its canonical SHA-256 must match the child's provenance. Checksums protect comparisons against a known reference. Anyone with write access can replace unsigned evidence, so keep the trusted copy separately.

## If something fails

- **Missing engine or image:** Start Docker Desktop, check the pinned image with the README command and rerun preflight. No host fallback exists.
- **Timeout or inconclusive control:** Keep the failed folder. Inspect trial `timeout_phase`, `phases_ms` and the system power history. Start a new run after investigating. Never relabel a failed attempt as a successful demo.
- **Cleanup warning:** Inspect exact trial names and labels. Do not prune unrelated containers. Resolve ownership before restarting.
- **Evidence mismatch:** Check pinned source hashes and parent linkage. A verified execution with a different normalized result is a divergence to explain.
- **No Docker during presentation:** Inspect the saved benchmark report and demonstrate offline verification. Explicitly label this a recorded walkthrough, not live execution.
