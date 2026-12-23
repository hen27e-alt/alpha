# ALPHA — Engineering Audit & Preservation Plan

Audit baseline: 2026-12-23
Repository: hen27e-alt/alpha
Audited ref: main
Baseline commit: 3cb9d80a39144f4863143b1780689a967f5ce3bf
Working branch: work/alpha-foundation-audit

## Preservation rule

This audit is additive. Existing UI, API routes, modules, data and user workflows must remain available. Improvements should be implemented behind compatible contracts or through additive migrations. Do not replace the current UI shell, delete modules, or silently change API response shapes. Database migrations must preserve existing records. Source media must never be overwritten by processing jobs.

## Current verified repository shape

- FastAPI/Python backend under src/alpha_engine.
- React + TypeScript + Vite RTL application under ui/.
- Existing API areas: health/capabilities, speech, transcription, media assets, operations registry, recording sessions and takes.
- Existing local providers: faster-whisper and Piper; OpenAI adapter remains available as an explicitly configured provider.
- SQLite metadata and filesystem media storage.
- Docker build and GitHub Actions CI for backend tests, frontend build and container image build.
- Current UI accurately labels several workspaces as planned rather than pretending their engines are implemented.

## Baseline verification

The GitHub Actions run associated with the audited main commit completed successfully:
- Backend workflow: success
- Frontend workflow: success
- Container workflow: success

This verifies that the current CI pipeline passed. It does not prove runtime correctness on the target Windows/RTX 3090 machine, production security, real model quality, or end-to-end workflows with real media.

## Implemented capabilities (retain and extend)

1. FastAPI service, health and capability reporting.
2. Bearer-token and session-cookie access gate for versioned APIs.
3. OpenAI speech and transcription adapters.
4. Local faster-whisper transcription adapter with explicit model path.
5. Local Piper speech adapter with explicit model path.
6. Media asset upload/list/download/delete with SHA-256 metadata and bounded streaming upload.
7. Operations CRUD for departments, staff, studios, equipment, bookings, projects and tasks.
8. Booking overlap and timezone validation.
9. Recording session and take lifecycle, linked to projects, staff, studios and assets.
10. RTL React shell, voice and transcription workspaces, operational panels and recording panel.
11. Docker packaging and CI checks.

## Findings and risks

### P0 — address before expanding public or multi-user use

- Authentication is a single shared API token, not user identity or role-based authorization. It is acceptable only as a local single-operator gate; it is not a client portal or SaaS security model.
- Cookie-authenticated state-changing requests do not have an explicit CSRF/origin validation layer. SameSite=Strict is helpful but should not be the only control.
- No rate limiting, per-user quotas, audit event trail, or tenant/workspace isolation exists yet.
- Media deletion removes the physical file before the database transaction commits. A database failure can leave metadata pointing to a missing file. Add a recoverable deletion lifecycle.
- Media uploads validate filename extension and size, but do not verify file signatures/content or run media probing in an isolated worker. Treat uploaded media as untrusted.
- Media and operations modules each create/manage SQLite tables independently. Introduce a versioned migration mechanism before schema growth; preserve existing tables and data.
- No backup/restore or media/database consistency verification is implemented.

### P1 — foundational product reliability

- Long-running transcription, speech and future render jobs execute synchronously in request handlers. Add a persistent job model and worker boundary before adding expensive production engines.
- Capability reporting currently focuses on two speech functions. Expand it into a registry with provider, version, hardware, readiness, limitations, license/cost policy and health.
- Provider errors are converted to generic HTTP errors, but there is no structured job history, retry policy, cancellation or operational diagnostics.
- No integration test currently proves that the UI, API, local model runtime and media library work together with actual files and models.
- Current tests cover core API, operations, media library and recording flows, but not authentication abuse cases, concurrent uploads/deletes, corrupt media, worker restarts, backup/restore or GPU execution.
- Local model installers need reproducible version/sha verification and clear license/provenance records.

### P2 — product capability gaps

- The current working UI is a foundation, not a complete DAW. The AudioWorkspace provides TTS/transcription and asset management; it does not yet provide multitrack editing, waveform operations, routing, mixing or mastering.
- Several navigation workspaces are intentionally placeholders. Do not remove them; connect them to real capabilities incrementally.
- Missing production modules include project asset/version graph, script and content studio, dubbing/localization, sound design, podcast production, STORY DAY, video rendering, automation, AI Director and broadcast.
- ALPHA Network concepts in the architecture document are not yet backed by operational station, playlist, streaming, creator or advertising services.
- Client orders, quotes, payments, revisions, delivery, invoicing and customer isolation are not implemented.
- Rights, consent, source provenance and takedown controls need first-class data models before commercial voice/video workflows.

## Recommended implementation sequence

### Stage A — harden the foundation without redesigning it
1. Add regression tests for existing contracts and security boundaries.
2. Add database migration/version management, retaining all current SQLite records.
3. Make media storage operations recoverable and add integrity checks.
4. Add structured logging, request IDs and operational diagnostics.
5. Add secure configuration validation and production startup checks.
6. Add media signature validation and isolated media-probe interface.
7. Add backup/restore with verified database/media consistency.

### Stage B — engine and job platform
8. Add a provider/engine registry with explicit local/cloud policy; no silent cloud fallback.
9. Add persistent jobs, progress, cancellation, retries, idempotency and recovery.
10. Add worker process boundaries and hardware/resource scheduling.
11. Add a real local GPU capability probe and benchmark profile for the RTX 3090 host.

### Stage C — production capabilities
12. Expand transcription (timestamps, diarization, subtitle exports and language packs).
13. Expand voice production (pronunciation, style controls, authorized voice profiles).
14. Build non-destructive audio editing and render pipeline.
15. Add content/script studio and production project workflow.
16. Implement STORY DAY as an end-to-end audio/video story engine.
17. Add video, podcast and broadcast workflows on shared job/media infrastructure.
18. Add visual automation and AI Director.

### Stage D — commercial readiness
19. Add identity, workspaces, RBAC and tenant isolation.
20. Add client portal, service catalog, quote/order/revision/delivery workflows.
21. Add payments only after provider, legal/tax and security decisions are explicit.
22. Add usage/cost metering, profitability analytics, rights and consent workflows.
23. Complete security review, load tests, restore drill and production launch checklist.

## Immediate next engineering slice

The first implementation slice should be foundation hardening, not a visual redesign:
- add regression tests for the current API and UI contracts;
- implement versioned SQLite migrations without deleting or recreating existing data;
- fix recoverability of media upload/delete and add integrity verification;
- add structured operational diagnostics and explicit readiness checks.

Do not start payment integration, public multi-tenant access, or automatic external publishing in this slice. Do not incur paid external inference costs. Keep local inference as the default and require explicit per-job authorization for any remote provider.

## Acceptance rule

A phase is complete only when:
- existing behavior remains covered by regression tests;
- new behavior has tests for success, failure and recovery;
- backend tests, frontend build and container build pass;
- migration and rollback/recovery behavior is documented;
- no secret, user media or model weights are committed;
- the implementation is reflected in API documentation and operator instructions.
