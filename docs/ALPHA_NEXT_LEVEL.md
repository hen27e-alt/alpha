# ALPHA — Next-Level Product & Engineering Blueprint

## Implementation status — 2026-12-12

Implemented on `feature/alpha-next-level` (not merged to `main`):

- React/TypeScript Hebrew RTL shell with live health and capability data.
- Working UI flows for speech generation and audio transcription; provider availability controls whether actions are enabled.
- Provider adapters: hosted OpenAI audio, optional local Faster-Whisper transcription, and optional local Piper TTS. Model weights are installed explicitly; the API does not download them implicitly.
- Windows PowerShell installers for the Faster-Whisper large-v3 model and Hebrew Piper voices.
- Initial SQLite operations registry and UI CRUD for departments, staff, studios, equipment, studio bookings, projects and tasks.\n- Local media asset library API and RTL UI for audio/video upload, metadata, SHA-256 integrity fingerprints, download and deletion; files stored outside SQLite with a 100 MB cap.
- Booking overlap protection, UTC normalization, serialized booking writes, and project-to-task cascade cleanup.
- CI covers backend tests and frontend production build.

Not yet implemented: persistent asynchronous job workers, recording session/take management, full recording/timeline editor, waveform and media processing pipeline, denoise/dereverb/separation/mastering, diarization/subtitle editor, voice consent/provenance library, auth for remote deployments, backup/restore, and Windows installer. Do not present these as available until implemented and tested.

Local model notes:
- Official Hebrew Piper voice: `he_IL-saspeech-medium` (male, MIT).
- Community Hebrew Piper voice: `he_IL-noa-medium` (female Hebrew speaker, CC BY 4.0).
- See `docs/HEBREW_VOICE_MODELS.md` for model sources and setup.

## Product direction
ALPHA is a Hebrew-first, local-first professional AI audio and voice production studio, with an independent versioned API for NEXUS integration. It is not ZULA and does not own AI drama/film production workflows.

## Non-negotiable product principles
- Hebrew-first UX, complete RTL layout, natural Hebrew copy, Hebrew speech recognition, TTS, pronunciation controls, and subtitle support.
- English and multilingual workflows remain first-class.
- Local inference is a first-class provider path; cloud providers are optional adapters.
- Keep ALPHA independently deployable. NEXUS integrates through the public versioned API; never import ALPHA internals into NEXUS.
- No secrets in source, logs, client bundles, or API responses.
- Every expensive/long task is asynchronous, observable, cancellable, and recoverable.
- Preserve existing endpoints and compatibility unless a versioned migration is provided.

## Experience architecture
Top-level workspaces:
1. Studio — recording, voice generation, voice direction, pronunciation dictionary, takes, timeline, waveform, preview and export.
2. Audio Lab — cleanup, denoise, dereverb, separation, mastering, loudness analysis, silence detection, audio conversion.
3. Transcription — Hebrew/English transcription, diarization, timestamps, editable transcript, subtitles, translation and export.
4. Voice Library — licensed/consented voice profiles, voice settings, sample management, usage rights and provenance.
5. Content — scripts, narration projects, reusable templates, batch jobs and asset library.
6. Broadcast — radio/podcast episode preparation, playlists, scheduling and streaming integrations (later phase).
7. Creators — creator profiles, collaboration, publishing and sharing (later phase).
8. Analytics — job usage, quality metrics, costs, latency and provider health.
9. System — local model status, GPU/CPU/RAM, providers, queues, storage, logs, security and backups.

## Visual system
- Premium dark studio interface; near-black graphite surfaces, restrained electric-blue/violet accents, clear contrast.
- Dense but calm professional layout: left navigation, contextual top bar, central workspace, inspector/properties panel.
- RTL is structural, not a translated skin. All navigation, timelines, forms, tables, menus and keyboard flows must work correctly in RTL.
- Responsive desktop-first workstation with usable tablet layout.
- Accessible focus states, keyboard navigation, reduced-motion support and readable typography.
- Avoid decorative dashboards with fake metrics. Show real system and job data only.

## Target architecture
- Frontend: React + TypeScript + Vite; design tokens and reusable component system.
- Backend: retain Python + FastAPI; modular domain boundaries and versioned REST API.
- Providers: provider interface/registry for local Whisper/faster-whisper, local TTS engines (Piper/XTTS where compatible), OpenAI, and Gemini where supported. Do not hardwire UI or API contracts to one provider.
- Jobs: persistent job records, queue/worker abstraction, progress events, retries, cancellation and idempotency.
- Media: FFmpeg-based processing behind isolated services; validate uploads, duration, codec and size.
- Storage: local-first asset storage with metadata abstraction; optional S3-compatible backend later.
- Persistence: introduce a migration-backed database for projects, assets, jobs, voices, settings and audit events.
- Observability: structured logs, health/readiness, provider health, queue health and traceable job IDs.
- Security: authentication for non-loopback deployments, scoped API tokens, rate limits, upload limits, CORS allowlist, path traversal protection and secret redaction.

## Delivery phases
### Phase 0 — Audit and safety baseline
Map current code, tests, API contracts, dependencies and deployment assumptions. Record compatibility constraints. Add no speculative claims about working capabilities.

### Phase 1 — Product shell and design system
Build the responsive Hebrew RTL application shell, navigation, typography, color tokens, reusable controls, empty states, loading/error states and accessibility foundations. Connect real health/capability data.

### Phase 2 — Voice & speech foundation
Provider registry; transcription and TTS jobs; Hebrew language defaults; pronunciation controls; voice settings; audio preview; download/export; progress and error recovery.

### Phase 3 — Professional audio workstation
Waveform/timeline, upload/recording, trim/split/merge, denoise, dereverb, source separation, loudness normalization, mastering presets and export queue.

### Phase 4 — Transcription and subtitles
Timestamped transcript editor, speaker labels where supported, subtitle timing/editing, SRT/VTT/TXT exports, translation workflow and batch processing.

### Phase 5 — Projects, assets and automation
Persistent projects, searchable media library, reusable presets, batch jobs, history, retry/cancel and storage management.

### Phase 6 — Broadcast and creator network
Only after Studio and Audio Lab are stable: podcast/radio workflow, scheduling, streaming adapters, creator collaboration and publishing integrations.

### Phase 7 — NEXUS integration and release hardening
Versioned API contract, authentication, integration tests, Windows packaging, installer/service lifecycle, backup/restore, diagnostics and release documentation.

## Definition of done
- Existing tests pass and new behavior has automated tests.
- No secrets or personal audio are logged.
- Hebrew RTL is tested across every major screen and interaction.
- Capability status reflects actual configured providers and hardware, not planned features.
- Long-running jobs survive application restarts and expose clear status.
- Every feature has a real working path; no fake buttons or mock success states.
- NEXUS integration uses only the documented ALPHA API.
