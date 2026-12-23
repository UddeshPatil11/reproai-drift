# Threat model — local exporter slice

> **Historical design record.** For the shipped checkout fixture, approval history and differences from these proposals, see [the release crosswalk](RELEASE.md).

Protect host files, credentials, local Docker authority, evidence integrity and machine availability. Trust the local operator, reviewed registry, pinned fixture build and application installation. Treat browser requests, model output, fixture reports and persisted evidence as untrusted data. A compromised host or Docker daemon is outside the containment claim. Docker access remains sensitive under the [Docker Engine security model](https://docs.docker.com/engine/security/).

## Boundaries and required negative tests

| Boundary | Control | Verification to perform |
| --- | --- | --- |
| Web page → loopback API | Exact configured loopback Host and port, no wildcard CORS, reject foreign Origin and cross-site fetches. Require exact Origin for mutations and a random per-process token in a custom header on all API routes except same-origin session bootstrap. Bootstrap requires a same-origin fetch with a custom header. Keep token in memory. No remote scripts or framing. | Try wrong Host, foreign origin, missing token, form post and cross-origin bootstrap. Confirm no launch. |
| Request → registry | Strict size and type checks. Resolve only approved fixture IDs. Registry is reviewed local data outside writable evidence. No uploads, path selection, shell, arbitrary flags or environment input. | Submit unknown IDs and overrides. Assert zero containers created. |
| Host → Docker | Only the runner accesses a trusted local Linux container engine through a fixed local endpoint. Disable remote contexts, automatic pulls and inherited proxy injection. Use an approved immutable local image ID, fixed entrypoint and validated mask. No user-selected executables. | Attempt missing image, wrong image identity and unsupported limits. Verify fail-closed behavior without host fallback. |
| Trial → host | Bound both streams while reading, disable persistent container logging, reject malformed or multiple reports. Retain only typed verdicts and reason codes. Render escaped text. | Test oversized output, crash, timeout and secret sentinel. Inspect logs, DB, UI and download. |
| Evidence → replay | Validate schema, approval, version, hashes and assignment order against the current registry. Derive executable settings exclusively from that registry. No JSON upload or automatic execution. | Revoke approval, alter stored metadata and remove the image. Verify no launch. |
| Planner → scheduler | Disabled by default. Optional output may only permute pending masks. No tool access, network, secret input or verdict authority. | Test duplicate, unknown and omitted masks. Require canonical fallback. |

## Proposed exporter limits

Use Docker create, inspect, start, wait and remove with bounded local calls. Inspect settings before starting. Reject unexpected volumes, mounts, environment, privileges or policy mismatches. Use the [none network driver](https://docs.docker.com/engine/network/drivers/none/) with no published ports. Loopback inside the namespace may remain. Apply explicit [resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).

| Resource | Proposed policy v1 |
| --- | --- |
| Identity | Non-root UID/GID 65532, all capabilities dropped, no new privileges, default seccomp, private PID and IPC namespaces |
| Storage | Read-only root, only writable application scratch is fresh 16 MiB tmpfs at /tmp with noexec, nosuid and nodev. No host bind, named volume, device passthrough or Docker socket |
| Compute | 1 CPU, 256 MiB memory, memory plus swap capped at 256 MiB, 32 processes |
| Time and output | 10 seconds per execution from start request, 5 seconds per management call, 64 KiB combined stdout and stderr, one JSON report on stdout |
| Concurrency | One investigation and one trial at a time. Maximum 128 scheduled trials per run |

On deadline or output overflow terminate and remove the exact owned container. Record an inconclusive trial. If cleanup cannot be confirmed, quarantine the runner by retaining its active marker and reject new starts. Reconcile by exact name and installation, run and trial labels on restart. Never prune unrelated resources. Bound reads even during termination.

## Residual risk

These are proposed controls, not verified isolation. A trusted fixture can still contain a faulty guard. Two matching trials cannot establish universal determinism. Portable JSON is unsigned and can be modified. Recompute findings and independently replay before relying on shared evidence. Loopback protections do not authenticate hostile native processes under the same account. Inspect disk usage during repeated runs and stop admission on storage failure. A9 in [acceptance criteria](ACCEPTANCE_CRITERIA.md) is required before release.
