# ReproAI Drift — S004 checkout demo

Local Python 3.12 CLI. The only executable benchmark is the synthetic checkout.
No service, browser, payment account or AI key is required. The earlier exporter
in the design documents is a planning example, not the S004 workload.

## Windows PowerShell

Start Docker Desktop in Linux container mode on x86-64 Windows. Run the following
from the repository root with Python 3.12 installed. Initial setup needs package
access and the pinned Docker image unless already cached.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
$image = 'sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14'
docker --host npipe:////./pipe/dockerDesktopLinuxEngine image inspect $image
if ($LASTEXITCODE -ne 0) {
    docker --host npipe:////./pipe/dockerDesktopLinuxEngine pull "python@$image"
    if ($LASTEXITCODE -ne 0) { throw 'Pinned Python image unavailable' }
}
```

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
This CLI does not implement the planned API, persistence, replay or UI.
