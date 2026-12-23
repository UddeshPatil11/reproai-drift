# Release review · security and reproducibility

**Scope.** Local design and code inspection, defensive tests, package advisory checks and independent recomputation of stored results. The review was performed in the same development session by the coding assistant. No independent human reviewer, external certification or production penetration test is claimed.

## Security boundaries

| Area | Check and conclusion |
| --- | --- |
| Local API | The documented Uvicorn command binds to 127.0.0.1 and disables proxy headers. The app checks Host, Origin and fetch metadata, issues a per-process token and restricts mutations. API tests cover foreign origins, bad hosts, missing tokens, duplicate keys, body limits, overrides and unsupported cases. This does not authenticate a hostile native process under the same account. |
| Execution policy | Only checkout can be launched over HTTP. CLI fixtures resolve from fixed identifiers. Source bytes are normalized and digest checked. The local Docker endpoint, pinned image, interpreter and argument shape are fixed. No upload, shell command, client image, mount or remote destination is accepted. |
| Isolation | The application inspects the created container before start. Reviewed settings include non-root identity, no external network, dropped capabilities, read-only root, bounded scratch and CPU, memory, process and output limits. The Docker tests query real containers. The release tests additionally mutate policy data in memory to confirm rejection. The host Docker daemon and local installation remain trusted. |
| Timeout and cleanup | Five seconds per management call, ten seconds for attached execution. Host suspension can delay enforcement. Timed-out trials cannot verify a repair. The runner removes its own container and stops on uncertain cleanup. Restart can require manual ownership checks. Do not prune unrelated containers. |
| Evidence | Completed downloads and replays use stored reference digests. Version 2 links a replay to the parent UUID and checksum. Offline bundle checks never launch workloads. No signing key is present. Someone able to replace both data and hashes can replace the reference. |
| Local storage | SQLite, downloads and runtime files are local and are not encrypted by the app. Restrict folder permissions. The submission is assembled from tracked Git files, excluding local history, build output, caches and installed dependencies. |
| Supply chain | Windows CPython 3.12 wheels are pinned with SHA-256. npm uses its lockfile and registry integrity fields. Bundled components inherit their containing tarball's integrity. These checks require trusted original packages. Advisory coverage is point-in-time and may miss new or unreported issues. |

## Separate evidence review

The [standard-library checker](../scripts/review_evidence.py) imports no backend, runner or benchmark scorer. It reads fixed repository paths. It derives each configuration from its baseline values, checks trial identity uniqueness, reclassifies target and guard pairs and compares strict subsets of changed **key names**. It checks both directions, validates coverage and withheld results, compares JSON rows to the CSV exports and checks the two stored S007 replay pairs. It does not assert that the original benchmark oracle represents real user needs.

The checker covers 216 S006 benchmark trials, 448 S007 benchmark trials and 64 S007 demo trials. The supplemental parity run, legacy examples and later release-validation runs are excluded from this denominator. All 728 trial identities must be unique. For the complete engine checks, run the pytest suite, the S007 scorer and the BugDNA verifier too.

## Residual risks and operator actions

- Run on a trusted single-user machine. Do not expose the local listener through a tunnel or reverse proxy. Ports and process locks are scoped to instances, so avoid running multiple workload producers concurrently.
- Only independent boolean factors are supported. Coupling is reviewed during fixture design. The system cannot prove independence automatically.
- Do not infer general security or a universal timeout guarantee from the passing synthetic checks. Cold starts, host suspend, storage errors and Docker failures can still yield incomplete evidence.
- Use a clean directory and avoid changing sources while a service is running. Old manifests can become incompatible. Retain the matching revision for reproducibility.
- The historical S006 browser test requires a local copy of the reviewed SQLite run. Use the S007 demo for a fresh install. The demo does not depend on an existing database.

See the [historical threat model](THREAT_MODEL.md) and [release crosswalk](RELEASE.md) for scope changes.
