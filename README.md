# ReproAI Drift — local checkout dashboard

ReproAI Drift tests configuration changes in isolated Docker trials. Its
Repair Frontier finds alternative minimal repairs and rejects a checkout
workaround that reports success without capturing payment.

[Submission overview](SUBMISSION.md) · [Windows setup](#windows-setup) · [Demo](docs/DEMO.md) ·
[Release crosswalk](docs/RELEASE.md) · [Synthetic benchmarks](docs/BENCHMARK_REPORT.md) ·
[Reliability](docs/RELIABILITY.md)

For a clean installation, follow the setup block through the frontend build.
Use the isolated demo below or start the regular server. The demo does not
require an existing SQLite database or a running dashboard.

## S007 · Repeatable demo and reliability checks

With the Python environment, npm dependencies, Chrome and pinned image
installed as below, run from the repository root in Windows PowerShell.
Use an idle Docker Desktop Linux engine.

```powershell
.\.venv\Scripts\python.exe -m scripts.demo --show
```

Omit `--show` for headless verification. The launcher builds into a fresh local
folder, starts an isolated loopback server, investigates checkout, tests a
false fix, exports and replays evidence, checks the four-to-six-factor dashboard
and closes the browser and test service. It does not use the regular database.
See [the demo guide](docs/DEMO.md) and [reliability evaluation](docs/RELIABILITY.md).

Run `.\.venv\Scripts\python.exe -m benchmarks.verify` for offline verification
of the S007 allocation suite. For the regular dashboard rebuild the frontend
and restart the server after upgrading. Do not mix old running code and new
source files. S007 adds checkout provenance, linked parent checksums and Docker
phase times. On Windows, active sweeps temporarily request protection from
automatic idle sleep. No persistent power policy is changed.

## S006 · DriftBench and independent replay

Restart an older local server after rebuilding the frontend. Use the Windows
setup below. **DriftBench** displays the saved synthetic evaluation with JSON
and CSV downloads. See [the benchmark report](docs/BENCHMARK_REPORT.md)
for the oracle, costs, failure analysis and commands to run fresh sweeps.

Choose a completed checkout in **History → BugDNA → Verify and replay**.
The service checks the stored checksum, approved manifest, snapshot, trial
identities, check outcomes and recomputed frontier before reserving a new run.
Replays have their own trial IDs. The dashboard compares each mask, attempt,
signature, guard, verdict and minimal-set membership with the parent. It
ignores elapsed times and never accepts uploaded code or execution parameters.
Missing, incomplete or incompatible sources cannot start a replay. S005 runs
require a matching reviewed archive. S006 uses local completion checksums.
The S005 compatibility manifest pins the same checkout source and image,
while the S006 host implementation differs.

Offline verification of the two recorded bundles requires no Docker access.
An unsigned checksum is not a proof of origin. Treat external files as data.

```powershell
.\.venv\Scripts\python.exe -m backend.app.replay evidence/checkout-091e16d5.json evidence/replay-S006.json
```

The historical S006 browser regression requires an idle local workspace containing the
reviewed investigation 091e16d5. Start a temporary loopback server on a SQLite
backup with `.\.venv\Scripts\python.exe -m backend.tests.s006_server`.
In another terminal run `Set-Location frontend` then `node replay.mjs`.
This runs actual Docker trials. Stop the temporary server with Ctrl+C.

## Windows setup

Use Python 3.12, Node.js 24 with npm, and Docker Desktop running Linux containers
on x86-64 Windows. Run from the repository root. Initial installation requires
package access unless cached. No API key or remote runtime service is needed.
The release lock targets CPython 3.12 on Windows x64. It pins and hashes all
24 wheels. Chrome is needed for the automated demo and browser tests.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r backend\requirements-windows.lock
.\.venv\Scripts\python.exe -m pip check
$image = 'sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14'
docker --host npipe:////./pipe/dockerDesktopLinuxEngine image inspect $image --format '{{.Id}}'
if ($LASTEXITCODE -ne 0) {
    docker --host npipe:////./pipe/dockerDesktopLinuxEngine pull "python@$image"
    if ($LASTEXITCODE -ne 0) { throw 'Pinned Python image unavailable' }
}
Push-Location frontend
npm.cmd ci --no-audit --no-fund
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765 --no-proxy-headers
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). FastAPI serves the Vite
production build and the API together. Use this exact origin. No second web
server is needed. For later starts only run the uvicorn command with Docker
Desktop running. Rebuild after frontend changes and restart after backend changes.
Use one worker. Stop with Ctrl+C once the investigation has ended.

Choose **New Investigation → Start investigation**. Follow live trial counts,
inspect each map node, or expand an experiment to compare the payment guards.
History reopens stored runs. **Export BugDNA** downloads a JSON record for a
terminal run, including partial evidence when applicable. Checksum verification
does not authenticate the author. Replay instructions require a matching local
checkout and image. S006 adds automated replay of validated local history.

SQLite uses `artifacts/drift.sqlite3`. Each trial is saved separately. On
restart a stranded investigation becomes UNRESOLVED. If cleanup is uncertain,
inspect `docker ps -a --filter label=reproai.trial`. Confirm ownership before
removing any leftover. Restart after cleanup so the engine can verify absence.
Never delete the database to clear a lock. Service status indicates API
connectivity only. Docker and image checks occur at trial time.

### Verification

Run the independent evidence review from the repository root. This uses only
Python's standard library and does not launch Docker, the application or a browser.

```powershell
py -3.12 -I scripts/review_evidence.py
```

From another PowerShell window at the repository root, with the dashboard
running and idle, run the following sequentially. The browser test requires
installed Chrome and creates a real history record. Screenshots and downloaded
evidence are written under `artifacts`.

```powershell
$env:DRIFT_DOCKER = '1'
.\.venv\Scripts\python.exe -m pytest -q backend/tests
Remove-Item Env:DRIFT_DOCKER
Push-Location frontend
npm.cmd run test:e2e
Pop-Location
docker ps -a --filter label=reproai.trial
```

## S004 · standalone checkout demo

Local Python 3.12 CLI. The standalone CLI runs only the synthetic checkout.
No service, browser, payment account or AI key is required. The earlier exporter
in the design documents is a planning example, not the S004 workload.

Run offline after setup. Each invocation starts a new investigation. The CLI
accepts no flags or arbitrary commands. Keep the output file separate from the
checked-in session evidence.

```powershell
$json = .\.venv\Scripts\python.exe -m backend.app.cli
$exit = $LASTEXITCODE
$json | Set-Content -Encoding utf8 -Path .\checkout-result.json
$result = $json | ConvertFrom-Json
$result | Select-Object state, reason, conclusive, expected
$result.rows | Format-Table mask, verdict, reason, inherited, newly_failed
$result.repairs_from_f
$result.triggers_from_g
if ($exit -ne 0) { throw 'Incomplete run. Inspect checkout-result.json' }
```

Exit 0 means COMPLETE. Exit 1 with investigation JSON means the evidence was
insufficient. Check Docker availability, image pin, fixture digest and the
per-trial reason before restarting. Never infer a frontier from a partial run.
For CLEANUP_FAILED or an interrupted process inspect
`docker ps -a --filter label=reproai.trial` and verify ownership before cleanup.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q backend/tests/test_engine.py
$env:DRIFT_DOCKER = '1'
.\.venv\Scripts\python.exe -m pytest -q backend/tests
Remove-Item Env:DRIFT_DOCKER
```

The first command uses unit cases and test doubles. The full suite opts into
real Docker trials and forced error handling. Without the environment flag,
Docker tests are skipped. The CLI never substitutes a test double.

## Reading the evidence

Mask bits select the working value instead of the failing value. Bit 0 disables
the coupon, bit 1 disables express checkout and bit 2 enables ignoring an
authorization mismatch. The working baseline is mask 7 and the failing one is 0.

With an express coupon, authorization uses 1000 cents instead of 900. Ignoring
the mismatch skips payment. Both guards inspect the synthetic ledger separately
from the target status. A repair requires two fresh all-pass runs. Each row
contains both normalized reports in execution order. Only complete matrices
publish inclusion-minimal changes and one-bit reversals in both directions.

The runner sends digest-checked source through stdin to an isolated interpreter
in a fresh read-only container. No host filesystem or Docker socket is mounted.
See [the recorded S004 run](evidence/checkout-S004.json) for observed outcomes.
The standalone CLI does not insert records into the dashboard database.
