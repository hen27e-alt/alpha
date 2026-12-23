# ALPHA Language, Contracts & Quality Architecture

## Status
- Decision: TypeScript + Python are the primary application languages.
- Rust is reserved for measured performance or safety-critical components; it is not introduced by default.
- SQL is the database query language, not a separate service runtime.
- This document defines engineering guardrails; it does not claim every control is already implemented.

## 1. Language responsibilities
| Area | Technology | Responsibility |
|---|---|---|
| Studio UI | TypeScript, React, Vite | RTL user interface and client-side interaction |
| Control/API | Existing Python FastAPI API; TypeScript where a separate control service is justified | HTTP contracts, authentication, orchestration |
| AI/media workers | Python | Transcription, speech, audio processing, model integrations |
| Persistence | SQLite initially; SQL | Metadata, job state, transactional operations |
| Media processing | FFmpeg through explicit, validated adapters | Audio/video encoding and transformations |
| Performance extensions | Rust only after profiling | Narrow CPU-bound or safety-sensitive components |

Do not rewrite a working service solely to make the stack more uniform. Any migration requires an explicit ADR, compatibility plan, tests, and rollback path.

## 2. Service boundaries and contracts
- UI communicates with backend through versioned HTTP APIs.
- NEXUS communicates with ALPHA through its public, versioned API; it must not import ALPHA internal Python modules.
- Cross-language payloads use JSON and documented OpenAPI schemas.
- Validate request and response models at service boundaries.
- Use stable error envelopes with machine-readable codes and safe human-readable messages.
- Never pass arbitrary code, shell fragments, filesystem paths, or secrets through job payloads.
- Jobs reference stored assets by ID; raw media bytes and credentials do not belong in queue payloads.
- Generate or validate a typed TypeScript client from OpenAPI as a separate implementation task.

## 3. Required quality gates
### Static checks
- Python: Ruff lint and format check; add mypy or pyright after typing coverage is established.
- TypeScript: tsc --noEmit and ESLint.
- Dependency and secret scanning in CI.

### Tests
- Unit tests for domain logic and validation.
- API/integration tests for routes, persistence, authentication, and error handling.
- Contract tests for TypeScript/Python API compatibility.
- Worker lifecycle tests: claim, heartbeat/lease, retry, cancellation, crash recovery, and idempotency.
- UI tests for critical user journeys and RTL behavior.
- End-to-end smoke tests for a complete media workflow.

### CI policy
A change is not complete until all required CI jobs pass on the exact commit under review. A successful frontend build does not imply backend tests passed. Record failures by job, step, and root cause. Do not hide or downgrade failing checks to obtain a green badge.

## 4. Operational safeguards
- Structured logs with request ID, job ID, worker ID, and safe error codes.
- No API keys, tokens, raw audio, or personal data in logs.
- Timeouts and bounded concurrency for external providers and local model workers.
- Explicit retry policy with exponential backoff and maximum attempts.
- Health checks distinguish process liveness from dependency readiness.
- Resource limits for uploads, CPU, RAM, GPU, and queue depth.
- Backups and restore tests before production customer data is accepted.

## 5. Current audit observations
The repository already has a Python FastAPI backend, a React/TypeScript UI, and SQLite-backed features. The current job API is a persistent queue foundation, not yet a complete worker runtime.
- A duplicate SessionRequest model declaration existed in main.py; removed as a cleanup.
- README contained literal escaped newline sequences in several sections; normalized to real line breaks.
- A prior CI run failed during Python test collection with a SyntaxError in router registration. The currently fetched branch file shows separate router lines; a fresh CI run is required to verify the fix.

## 6. Implementation sequence
1. Re-run CI and establish a clean baseline on the exact branch head.
2. Add Python lint/type checks and TypeScript type/lint checks without weakening existing tests.
3. Define and validate the OpenAPI contract; add contract drift checks.
4. Implement a safe typed worker registry and lifecycle (lease, heartbeat, stale-job recovery).
5. Add observability and failure-injection tests.
6. Profile real workloads before considering Rust or additional services.

## 7. Definition of done
A feature is done only when its behavior and boundaries are documented; inputs and outputs are validated; positive, negative, and failure-path tests exist; logs and errors are actionable without exposing secrets; CI is green on the exact commit; and rollback or recovery behavior is known.