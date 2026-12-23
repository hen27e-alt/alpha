# ALPHA Persistent Production Jobs

The `/v1/jobs` API provides a durable job record and a worker-facing queue boundary. It is additive and uses the existing ALPHA SQLite database selected by `ALPHA_DATABASE_PATH`.

## Endpoints

- `POST /v1/jobs` — enqueue a typed job with JSON payload, optional idempotency key, and retry limit. Returns HTTP 202.
- `GET /v1/jobs` — list jobs with optional status filter and pagination.
- `GET /v1/jobs/{id}` — inspect one job and its payload/result.
- `POST /v1/jobs/claim-next` — atomically claim the oldest queued job.
- `PATCH /v1/jobs/{id}/progress` — update progress for a running job.
- `POST /v1/jobs/{id}/complete` — store the result and mark the job complete.
- `POST /v1/jobs/{id}/fail` — record a structured failure and either retry or fail.
- `POST /v1/jobs/{id}/cancel` — cancel a queued/running/waiting job record.

All routes are covered by the existing API access dependency. A worker must use the same authenticated API boundary; do not expose worker endpoints publicly.

## State and reliability

States currently represented: `queued`, `running`, `waiting_for_approval`, `completed`, `failed`, and `cancelled`. The first worker implementation claims jobs atomically using SQLite `BEGIN IMMEDIATE`, preventing two local workers from claiming the same queued record. Idempotency keys prevent duplicate enqueue requests from creating duplicate records.

Failures are retried only when marked retryable and the configured attempt limit has not been reached. The failure code/message and attempt count remain available for diagnosis. Completed results are stored as JSON.

## Important boundary

This is the persistent orchestration foundation, not yet a production worker runtime. It does not execute arbitrary payloads, start subprocesses, schedule GPU work, provide leases/heartbeats, or recover jobs abandoned by a crashed worker. Those require the next worker-runtime slice and typed handler registry. Until then, the API can safely queue and track jobs, but no claim should be made that transcription/render jobs are automatically processed through this queue.

## Security and data

Never put secrets, access tokens, or raw media bytes in job payloads. Store asset IDs and references instead. Job payloads are treated as untrusted data and must be validated again by each registered worker handler. Job records are protected by the same current single-operator token gate; user-level authorization and tenant isolation remain future work.
