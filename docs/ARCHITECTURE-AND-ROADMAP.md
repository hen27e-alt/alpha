# ALPHA — Global Audio Ecosystem
## Architecture & Development Blueprint
Version 1.0 | Strategic direction approved | Hebrew-first, multilingual-ready

## 1. Product mandate

ALPHA is one audio ecosystem with two equal product pillars:
- ALPHA Studio: professional creation, recording, editing, production and audio intelligence.
- ALPHA Network: ALPHA-owned radio stations, creator-operated stations, podcasts, live broadcasting, streaming and distribution.

Approved strategic decisions:
- Scope: both professional studio and global audio network.
- Radio: both ALPHA-owned and creator-owned stations.
- AI: local-first inference. Local compute is the default. No silent cloud fallback. Remote inference requires explicit administrator enablement and job-level disclosure.
- Local AI does not mean local-only distribution. Public listening, creator access and CDN delivery may be internet-facing.

## 2. Architectural principles

1. Start as a modular monolith; extract independently scalable services only when measured load justifies it.
2. API-first contracts. All clients and NEXUS integrations use versioned APIs.
3. Local-first inference with pluggable model adapters and explicit capability reporting.
4. Every media asset has an immutable source, derived versions, provenance, metadata and rights.
5. Expensive processing runs asynchronously through jobs and workers.
6. Multi-tenant from the beginning: isolate creator workspaces, stations, assets, billing and analytics.
7. Rights-aware by design: ownership, license, territory, term, attribution, permitted use and takedown state.
8. Observability and recovery are core features: logs, metrics, tracing, retries and backups.
9. Hebrew and RTL are first-class interface requirements; metadata supports Unicode and multilingual text.
10. Security defaults to deny: scoped tokens, RBAC, signed media URLs, rate limits, audit trails and managed secrets.

## 3. Logical architecture

### Experience layer
- ALPHA Studio web application.
- ALPHA Network listener experience, initially web/PWA.
- Creator Portal for station and podcast owners.
- Admin and Operations console.
- NEXUS integration API and service identity.

### ALPHA Core
- Identity, authentication and organizations.
- Workspaces, tenant isolation, roles and resource permissions.
- Catalog for stations, shows, episodes, tracks, playlists and programs.
- Media asset registry and version graph.
- Scheduling, publishing and notifications.
- Billing, plans, entitlements and usage metering.
- Rights and licensing registry.
- Audit events, analytics events and capability registry.

### Studio modules
- Voice Engine: TTS, voice profiles, pronunciation dictionaries, style controls and consent records.
- Transcription: ASR, language detection, timestamps, speaker labels and subtitle export.
- Podcast Studio: remote recording, multitrack sessions, cleanup, chapters and publishing.
- Music Production: multitrack assets, stems, arrangement, generation adapters, mixing and mastering.
- Sound Design: SFX, Foley, ambience and soundscape workflows.
- Dubbing and Translation: translation, voice assignment, timing alignment and rendered language versions.
- Restoration: denoise, declipping, de-reverb, hum removal and archival enhancement.
- Audiobook Production: chapters, narration, quality control, metadata and distribution packages.

### Network modules
- Station Manager: station profile, stream endpoints, ownership, schedule, branding and status.
- Radio Automation: playlists, rotations, clock templates, rules, jingles, ad breaks and fallback playlists.
- Broadcast Control: live input, studio handoff, encoder control and emergency override.
- Podcast Network: shows, episodes, RSS feeds and distribution status.
- Streaming Delivery: live audio and on-demand playback.
- Creator Portal: onboarding, station setup, branding, schedule, analytics and revenue statements.
- Advertising: campaigns, creatives, inventory, targeting rules, insertion logs and reporting.
- Marketplace: licensed sound packs, music, voice packs and creator services.

## 4. Local AI and compute architecture

### Local AI Runtime
A separate runtime owns model loading and inference. The web API must not load GPU models inside request workers.

Components:
- Model Registry: model ID, version, checksum, license, languages, hardware requirements and supported tasks.
- Inference Gateway: stable internal API for transcription, speech, separation, enhancement, generation and classification.
- Worker Scheduler: queue jobs by task, priority, GPU/CPU requirements and tenant quota.
- GPU/CPU Workers: isolated workers with health checks, concurrency limits and restart policy.
- Model Cache: controlled local model storage with disk-space checks and cleanup policy.
- Job Store: state, progress, logs, retry count, output asset IDs and failure reason.
- Resource Monitor: GPU memory, VRAM, RAM, CPU, disk and worker saturation.

### Model adapter contract
Every adapter declares supported tasks and languages, model/version/license, attribution, hardware requirements, input/output types and limits, reproducibility metadata, health/readiness and cancellation behavior.

Initial task families:
1. ASR and transcription.
2. TTS and voice synthesis.
3. Voice activity detection and speaker diarization.
4. Denoise, dereverb and audio enhancement.
5. Source separation and stems.
6. Audio classification and tagging.
7. Translation and dubbing alignment.
8. Sound-effect and music generation, added only after license and quality evaluation.

Local-first policy:
- Local adapters are selected by default.
- If no local model can execute a task, return a clear unavailable/unsupported state or queue it for a local worker. Never send audio to a cloud provider automatically.
- Optional cloud adapters are disabled by default and require explicit administrator configuration and job-level disclosure.
- Voice samples and generated voice profiles require access controls, retention rules and consent provenance.

### Hardware strategy
Use hardware profiles rather than hard-coded GPU assumptions:
- CPU-only profile for API, metadata, scheduling and light processing.
- Single-GPU profile for local inference.
- Multi-GPU profile later, with queue partitioning and model placement.
- Worker concurrency is configured from measured VRAM and RAM.
- A worker reports capabilities before receiving jobs.

## 5. Media and streaming architecture

### Asset lifecycle
Upload or record -> quarantine and validation -> immutable source stored -> metadata extraction -> optional analysis -> derived processing jobs -> quality control -> approved version -> publish/distribute.

Every transformation creates a new derived asset linked to its parent, tool/model version, parameters and timestamp. Never destructively overwrite a master.

### Storage
- PostgreSQL: transactional metadata, users, tenants, catalog, schedules, rights, jobs and billing references.
- Redis: cache, rate-limit counters and job broker where appropriate.
- S3-compatible object storage: source audio, masters, stems, previews, artwork, transcripts and delivery renditions. MinIO is suitable for self-hosted development.
- Local model storage: separate volume from user media.
- Backups: database point-in-time recovery plus object-storage versioning/replication policy.

### Audio processing
- Preserve original uploads.
- Use a lossless working/master format for production.
- Generate delivery renditions such as AAC, MP3 and Opus as required by clients.
- Store sample rate, bit depth, channel layout, loudness, duration, codec and file hash.
- Implement loudness normalization and true-peak checks with configurable profiles.
- Keep separate profiles for speech, podcasts, radio, music and film/game deliverables.

### Delivery protocols
- HLS for scalable live and on-demand delivery.
- Icecast-compatible continuous radio output for linear station workflows where suitable.
- WebRTC for low-latency remote recording and interactive live sessions.
- CDN in front of public media delivery when global scale requires it.
- Signed URLs and tokenized playback for private/premium content.

## 6. Radio and creator domain model

Core entities:
- Tenant, Organization, User, Membership and Role.
- Station, StationBrand and StreamEndpoint.
- Show, Season and Episode.
- Schedule, ScheduleSlot and ClockTemplate.
- Playlist, PlaylistItem and RotationRule.
- MediaAsset, AssetVersion and Rendition.
- LiveSession and BroadcastSession.
- Advertisement, Campaign, AdBreak and Impression.
- License, RightsHolder, Territory and UsageGrant.
- Subscription, Plan, Entitlement and UsageRecord.
- RevenueShare and PayoutStatement.
- AnalyticsEvent.

Station ownership:
- ALPHA-owned: managed by ALPHA operations with platform-wide branding and policy.
- Creator-owned: tenant-controlled station with creator permissions, branding, schedule and analytics.
- Both use the same station engine, with policy and entitlement differences.

Creator station lifecycle:
Create/apply -> verify identity and rights -> provision station -> configure branding and stream -> add media -> build schedule -> preflight validation -> publish -> monitor -> report revenue.

## 7. Security, trust and compliance

- Enforce tenant isolation in service and database access patterns.
- Use RBAC plus resource-level permissions.
- Use scoped service tokens; rotate secrets and store them in deployment secret stores.
- Apply rate limits and quotas per user, tenant, station and endpoint.
- Validate uploads by size, MIME, extension and content inspection.
- Quarantine uploads and scan for malware where supported.
- Use expiring signed URLs; private assets never use public object paths.
- Audit access, publication, rights changes, voice model use and billing actions.
- Require verified authorization for voice cloning or voice likeness workflows.
- Check rights before publication and ad insertion; support takedown and dispute workflows.
- Implement retention, deletion/export and account closure workflows.
- Never write secrets, raw tokens or private audio into application logs.

## 8. API boundaries

External API prefix: /v1

Initial resource groups:
- /auth, /users, /workspaces
- /assets, /uploads, /jobs
- /audio/transcriptions, /audio/speech, /audio/processing
- /stations, /shows, /episodes, /playlists, /schedules
- /broadcast/sessions, /streams
- /rights, /licenses
- /ads/campaigns
- /billing, /usage, /analytics
- /integrations/nexus

Long-running operations return a job ID and status URL. Events/webhooks notify completion. APIs expose capability metadata so clients can discover installed local models and unavailable tasks.

## 9. Recommended implementation stack

Preserve the current Python/FastAPI foundation:
- API/backend: Python 3.11+, FastAPI and Pydantic.
- Database: PostgreSQL.
- Migrations: Alembic.
- Job queue: Redis-backed workers; choose one queue framework and standardize before broad adoption.
- Object storage: S3 API, with MinIO for local/self-hosted development.
- Audio processing: FFmpeg plus task-specific libraries behind adapters.
- Local inference: isolated Python workers and model adapters; no GPU model imports in the API process.
- Realtime sessions: WebRTC-compatible service for remote recording/live interaction.
- Streaming: HLS plus continuous radio output service.
- Frontend: separate application package; Hebrew RTL-first, responsive and accessible.
- Deployment: Docker Compose for local development; staged deployment with health checks and backups.
- Observability: structured logs, metrics, tracing, error reporting and job dashboards.

Do not introduce Kubernetes, microservices sprawl or large cloud dependencies before load and operational needs justify them.

## 10. Development roadmap and acceptance gates

### Phase 0 — Product and repository baseline
Deliver: architecture decisions, domain glossary, threat model, environment profiles, CI baseline and coding standards.
Acceptance: clean install, CI green, no secrets committed, documented local run and test commands.

### Phase 1 — Core API foundation (current branch)
Deliver: FastAPI app, configuration, health, authentication, capabilities, upload validation, initial transcription/TTS adapter and tests.
Important: the current Phase 1 branch uses an OpenAI audio adapter. This is a temporary cloud adapter, not compliance with the approved local-first AI policy. Add the provider interface and local adapters, make local the default and make cloud use explicitly opt-in before declaring local AI complete.
Acceptance: CI green, auth tests, upload boundary tests, provider error tests and documented API contract.

### Phase 2 — Core data and tenancy
Deliver: PostgreSQL schema, migrations, users, organizations, workspaces, roles, asset registry and audit events.
Acceptance: tenant isolation tests, migration/rollback tests and resource authorization tests.

### Phase 3 — Media pipeline
Deliver: resumable upload, object storage, validation, metadata extraction, asset version graph and preview/rendition jobs.
Acceptance: source immutability, checksum validation, retry-safe processing and storage recovery test.

### Phase 4 — Local AI Runtime
Deliver: inference gateway, model registry, worker scheduler, GPU/CPU workers, local ASR and local TTS adapters, capability discovery.
Acceptance: no cloud call in default path, offline/local test, cancellation/retry, resource limits, Hebrew quality benchmark and model license inventory.

### Phase 5 — Transcription and Voice Intelligence
Deliver: multilingual ASR, timestamps, speaker diarization, vocabulary hints, subtitles, TTS voice profiles and pronunciation dictionary.
Acceptance: Hebrew/English benchmark set, timestamp evaluation, voice consent/access tests and output QC.

### Phase 6 — Podcast Studio MVP
Deliver: project/session model, multitrack upload/recording, cleanup, transcript editor, chapters, episode export and publishing.
Acceptance: end-to-end episode creation, recoverable session, export validation and RTL workflow.

### Phase 7 — Radio Automation MVP
Deliver: station creation, schedules, playlists, rotations, clock templates, jingles, ad breaks, 24/7 playout and fallback playlist.
Acceptance: 24-hour soak test, no silent gaps beyond configured tolerance, restart recovery and timezone tests.

### Phase 8 — ALPHA Network and Listener Experience
Deliver: public station directory, player, now-playing metadata, program guide, on-demand episodes, favorites and search.
Acceptance: desktop/mobile playback, stream health, HLS recovery, accessibility and RTL tests.

### Phase 9 — Creator Portal
Deliver: creator onboarding, station ownership, branding, upload, schedule editor, publishing workflow and analytics.
Acceptance: tenant isolation; creators cannot access another tenant's assets/stations; publish and rollback tests.

### Phase 10 — Live Studio and Remote Recording
Deliver: WebRTC sessions, guest links, multitrack capture, host controls, live broadcast handoff and recording recovery.
Acceptance: latency/quality test matrix, reconnect handling, consent notices and recording integrity.

### Phase 11 — Music and Sound Production
Deliver: stem separation, sound design, restoration, mixing/mastering profiles, licensed generation adapters and sound library.
Acceptance: reproducible processing, quality review, licensing validation and provenance for generated assets.

### Phase 12 — Dubbing, Audiobooks and Distribution
Deliver: translation, voice assignment, timed dubbing, audiobook projects, RSS and external distribution connectors.
Acceptance: timing/QC checks, metadata validation, rights checks and delivery receipts.

### Phase 13 — Monetization and Marketplace
Deliver: subscriptions, entitlements, ad inventory, creator revenue share, marketplace listings, usage metering and payout statements.
Acceptance: financial ledger reconciliation, no double billing, rights/refund workflows and auditable revenue reports.

### Phase 14 — Global scale and operations
Deliver: CDN strategy, regional delivery, observability, backups/DR, abuse controls, support tools and capacity planning.
Acceptance: load tests, disaster recovery exercise, SLO dashboards, incident runbooks and cost/performance report.

## 11. Critical path

1. Stabilize Phase 1 and CI.
2. Introduce provider interfaces and replace the default cloud dependency with local-first adapters.
3. Build tenant, data and media foundations before complex Studio or Network features.
4. Build local inference runtime before promising local AI features.
5. Build Podcast Studio and Radio Automation as the first user-visible vertical slices.
6. Add listener and creator experiences on the same core catalog and asset system.
7. Add live, advanced production, monetization and global scale after the core is stable.

Do not build every audio capability at once. Each phase must deliver a working vertical slice with tests, operational documentation and a demonstrable workflow.

## 12. Target repository structure

    src/alpha_engine/
      api/routes/
      core/
      domain/identity/
      domain/tenants/
      domain/assets/
      domain/stations/
      domain/shows/
      domain/schedules/
      domain/rights/
      domain/billing/
      services/media/
      services/broadcast/
      services/streaming/
      services/publishing/
      ai/adapters/
      ai/workers/
      ai/registry.py
      ai/gateway.py
      infrastructure/database/
      infrastructure/storage/
      infrastructure/queue/
      infrastructure/observability/
    tests/unit/
    tests/integration/
    tests/contract/
    tests/e2e/
    docs/

This is a target structure, not a disruptive one-shot refactor. Migrate incrementally while keeping public API contracts stable.

## 13. Definition of done for every phase

- Code is merged only after CI passes.
- Unit, integration and contract tests cover new behavior.
- Security and tenant-isolation checks are updated.
- API and environment variables are documented.
- Logs and metrics expose health without leaking sensitive data.
- Failure, retry, cancellation and recovery paths are tested.
- UI is Hebrew/RTL-first where applicable and supports multilingual content.
- Capability metadata accurately reports what is actually available.
- No feature is advertised as available before implementation and acceptance tests pass.

## 14. Current baseline and immediate engineering actions

The Phase 1 PR is open as a draft on branch alpha/phase-1-core. The implementation provides a FastAPI foundation, health/capabilities endpoints, bearer-token protection, upload validation and OpenAI-backed transcription/TTS adapters. The latest observed workflow run for commit 80d4dcf2bf2caaececd28d71da0f8a57e9be07be completed successfully.

Immediate actions:
1. Keep Phase 1 separate from main until reviewed; do not represent the current cloud adapter as local AI.
2. Add a provider protocol and capability registry.
3. Add local ASR/TTS worker adapters behind that protocol.
4. Set ALPHA_AI_MODE=local by default and add a disabled-by-default cloud-provider switch.
5. Add tests proving local mode never invokes a cloud adapter.
6. Start Phase 2 schema and tenancy after the API baseline is stable.

## 15. Project boundaries

ALPHA remains an independent repository and product. NEXUS may orchestrate ALPHA through a documented API and service identity. LEONIDAS may consume approved transcription, narration and sound services through the API. ZULA and the separate print-house project remain independent and are not folded into ALPHA.
