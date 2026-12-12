# Queue operations on a single Linux host

Use one queue directory per deployment mode. All API and worker processes in
that mode must see the same files and Linux process identities. SQLite and
local process leases do not provide multi-host failover.

## Service checks

* `GET /health` checks whether the API responds. A successful response alone
  does not establish that jobs can run.
* `GET /ready` returns 200 when the last queue maintenance cycle succeeded,
  the MCP identity check has succeeded, and the upload, results and manifest
  directories are writable. It returns
  503 during startup, on a failed check, or when the last success is at
  least 45 seconds old. This is a lightweight signal. It does not test a GPU,
  third-party service, specific model, or download.
* Probe both modes from the service network. A proxy should avoid sending new
  traffic to an unready node when a healthy replacement exists. Investigate
  persistent failures before restarting a process with active work.

## Recovery policy

The API checks durable state in the background every five seconds.
Task submission, replacement and idle shutdown share a per-pool lock. A
pending command can restart without another user request when its supervisor
has disappeared. A ten-second grace period lets a newly started pool register.
A dedicated `python scripts/serve.py --component workers` process checks every
second when managed separately. Set `VENUS_WORKER_AUTOSTART=0` in the API
environment in this configuration.

| State | Recovery |
| --- | --- |
| Queued, never started, compatible runtime | Start the replacement pool and claim the existing job. |
| Queued, incompatible code, deployment mode or credential scope | Record an interruption and request review. Do not replay with different credentials. |
| Running with a live worker and a valid lease | Allow the worker to finish even if its supervisor disappears. |
| Lost execution or expired lease | Preserve evidence of the interruption. Verify any external side effects before resubmitting. |
| Cancelled | Replay the terminal event to reconnecting clients. |

Drain work before upgrading the backend. Older queued commands without a
recovery scope cannot be safely restarted automatically after losing their pool.
Keep the database, its WAL and its associated artifacts together. Use SQLite's
online backup API for live databases. Never copy only the database file from a
running WAL deployment.

## Release verification

In an isolated test environment, run
`python -m pytest -q tests/jobs/test_worker_lifecycle.py tests/jobs/test_queue_watch.py tests/jobs/test_durable_tasks.py`.
These tests use temporary queues and small processes. Never inject faults
into a production queue. Confirm both readiness and an end-to-end canary
before routing traffic. Check the returned job ID, queue transition, owner
isolation and resulting file. Record time to start separately from time spent
running the task.

## Dual deployment

The joint launcher probes readiness before accepting a release. It rechecks
the lightweight endpoint during operation, records degraded services in
`runtime/services/deployment.json` and backs off restarts of exited API and
forwarding processes independently. A healthy peer keeps running. Each API
uses the MCP service lock and version check to recover its local tool service.

With both modes and one GPU slot, the two fixed GPU worker pools share a host
file lock. A job waiting for this lock stays queued. This lock covers GPU
commands dispatched by the pools, not external clients or other allocations.
The allocation and host remain single points of failure.
