# ALPHA — Integration Roadmap
**Date:** 2026-12-23  
**Status:** Proposal — awaiting approval before implementation

---

## Principles

1. **Fix before add.** Address critical gaps (rate limiting, E2E tests) before adding new capabilities.
2. **Low risk first.** Permissive-license, low-effort, high-impact integrations come before complex ones.
3. **No breaking changes.** Every phase maintains backward compatibility with existing API contracts.
4. **Approval gate.** This roadmap is a proposal. No phase begins without explicit approval.
5. **One dependency at a time.** Each new dependency is added, tested, and documented before the next.

---

## Phase 0 — Foundations (Pre-approval)
**Goal:** Fix critical gaps before integrating anything new.  
**Timeline:** Immediate, before any new feature work.

| Task | From gap | Effort | Risk |
|------|----------|--------|------|
| Add `MAX_CONCURRENT_OPENAI_JOBS` config + worker semaphore | GAP-08 | Low | Low |
| Add `OPENAI_MONTHLY_BUDGET_USD` circuit breaker | GAP-08 | Low | Low |
| Update `.env.example` with new rate-limit vars | GAP-08 | Low | None |
| Enable `word_timestamps=True`, `vad_filter=True` in FasterWhisperProvider | GAP-02 | Low | Low |
| Add `audio.diarization` capability with quality field | GAP-03 | Low | Low |
| Add combined `docker-compose.yml` for ALPHA + NEXUS | GAP-14 | Low | Low |

**Deliverable:** CI passes, no new dependencies, existing tests still pass.

---

## Phase 1 — UI Enhancement (wavesurfer.js)
**Goal:** Add waveform visualization — the highest-impact UI improvement.  
**Dependency:** `wavesurfer.js` (BSD-3-Clause, permissive)  
**Timeline:** After Phase 0 approval.

### Tasks
1. `npm install wavesurfer.js` in `ui/`
2. Build `WaveformPlayer.tsx` component:
   - Renders waveform from uploaded file or asset URL
   - Plays/pauses with keyboard shortcuts
   - Displays transcript segments as colored regions
   - Shows word-level timestamps when available
3. Integrate into `AudioWorkspace.tsx` (transcription workspace)
4. Integrate into `AudioProcessingWorkspace.tsx` (before/after comparison)
5. Add waveform to `RecordingPanel.tsx` for live recording monitoring

### Success criteria
- Waveform renders for MP3, WAV, M4A files in under 2 seconds
- Clicking a transcript segment seeks to that position in audio
- E2E test verifies waveform renders after file upload

### Risks
- **Low:** wavesurfer.js is well-maintained, MIT-compatible, no server-side changes needed

---

## Phase 2 — Transcription Quality (faster-whisper + WhisperX)
**Goal:** Word-level timestamps and high-quality forced alignment.  
**Dependencies:** Extend existing faster-whisper; add `whisperx` as optional dep  
**Timeline:** After Phase 1 sign-off.

### Tasks
1. Update `FasterWhisperProvider`:
   - Add `word_timestamps=True` to transcription call
   - Add `vad_filter=True` to skip silence before model
   - Expose `compute_type` via config (default `int8`)
   - Return word-level segments in response body
2. Add `whisperx` to `[diarization]` optional extras in `pyproject.toml`
3. Create `WhisperXProvider` in `providers/`:
   - Used when `ALPHA_TRANSCRIPTION_PROVIDER=whisperx`
   - Or auto-selected when `HUGGINGFACE_TOKEN` is set
   - Falls back to FasterWhisperProvider if WhisperX unavailable
4. Update subtitle engine to use word-level timestamps when available
5. Update diarization to use WhisperX's combined pipeline when available

### Success criteria
- Word-level timestamps returned in transcription response
- SRT subtitles accurate to ±200ms (measurable via test audio)
- Tests cover word-timestamp format and fallback path

### Risks
- **Medium:** WhisperX requires HUGGINGFACE_TOKEN and model downloads. Must not block startup.

---

## Phase 3 — Audio Analysis (librosa)
**Goal:** Add music analysis capabilities — BPM, key, energy, silence detection.  
**Dependency:** `librosa` (ISC, fully permissive)  
**Timeline:** After Phase 2 sign-off.

### Tasks
1. Add `librosa` to `[analysis]` optional extras
2. Create `analysis_engine.py`:
   - `analyze_audio(path)` → BPM, key, energy profile, silence boundaries
   - `detect_chapters(path)` → silence-based chapter boundary detection
   - `extract_beats(path)` → beat positions for music sync
3. Add `POST /v1/audio/analyze` endpoint
4. Add `analysis` optional capability to `/v1/capabilities`
5. Add analysis metadata columns to `assets` table (BPM, key, energy, duration)
6. Auto-analyze assets on upload when librosa is available
7. Build `AnalysisPanel` UI component

### Success criteria
- BPM detection accurate within ±2 BPM on test tracks
- Chapter detection identifies silences > 2 seconds
- Asset metadata updated after upload

### Risks
- **Low:** ISC license, no commercial restriction, well-maintained

---

## Phase 4 — Audio Effects (FFmpeg extensions)
**Goal:** Expose professional audio effects without new dependencies.  
**Dependency:** None (extends existing FFmpeg subprocess calls)  
**Timeline:** After Phase 3.

### Tasks
1. Extend `ffmpeg_engine.py`:
   - `equalize(path, bands)` → parametric EQ via FFmpeg `equalizer` filter
   - `compress(path, threshold, ratio, attack, release)` → `acompressor` filter
   - `reverb(path, room_size, damping)` → `aecho` filter
   - `gate(path, threshold)` → `agate` filter
   - `stereo_widen(path, delay_ms)` → `stereotools` filter
2. Add `POST /v1/audio/effects` endpoint accepting effect chain JSON
3. Build `EffectsChain` UI component (EQ, compressor, gate sliders)

### Success criteria
- Each effect produces measurable audio change (testable with librosa analysis)
- Effect chain is serializable to/from JSON
- Original file never overwritten

### Risks
- **Low:** No new dependencies. FFmpeg filters are stable.

---

## Phase 5 — Voice Cloning Engine
**Goal:** 3-second voice enrollment → cloned voice for TTS.  
**Dependency:** Vendor XTTS inference from archived Coqui TTS (MPL-2.0)  
**Timeline:** Requires explicit approval due to complexity and license decision.

### Tasks
1. Legal review: MPL-2.0 compatibility with ALPHA's intended license
2. Extract and vendor XTTS core inference code (not full Coqui package)
3. Create `voice_cloning.py`:
   - `enroll_voice(audio_samples, voice_name)` → voice profile
   - `synthesize_cloned(text, voice_profile)` → audio bytes
4. Add `voice_profiles` table to SQLite schema
5. Add `/v1/voice/profiles` CRUD endpoints
6. Add `/v1/voice/clone` synthesis endpoint
7. Build `VoiceProfileManager` UI component
8. Enforce authorization: each voice profile is owner-locked

### Success criteria
- 3-second sample produces recognizable voice clone
- Voice profiles stored securely, never exposed in API responses as audio bytes
- Authorization test: cannot use another user's voice profile

### Risks
- **High:** Complex ML code, large model download (~2 GB), GPU recommended
- **Medium:** Coqui repo archived — no security patches
- **Legal:** MPL-2.0 means modified XTTS files must be published

---

## Phase 6 — Broadcast Module
**Goal:** Radio automation and live streaming.  
**Dependencies:** Liquidsoap (subprocess), Icecast (network service), AzuraCast API (optional)  
**Timeline:** After Phase 5 or in parallel (separate team).

### Tasks
1. Design `BroadcastStation` data model (station, show, playlist, segment)
2. Create `broadcast_engine.py`:
   - `generate_liquidsoap_config(station)` → `.liq` script
   - `start_station(station)` → Liquidsoap subprocess
   - `stop_station(station)`
   - `update_playlist(station, tracks)` → Liquidsoap telnet command
3. Create `IcecastAdapter`:
   - `get_listeners()`, `get_stream_status()`
   - `inject_metadata(title, artist)`
4. Optional `AzuraCastAdapter` for managed stations
5. Add `/v1/broadcast/*` endpoints
6. Build `BroadcastStudio` UI workspace

### Success criteria
- Station starts, streams to Icecast, metadata updates dynamically
- Fallback chain: live input → scheduled playlist → emergency track
- Station restart survives Liquidsoap crash

### Risks
- **Medium:** Liquidsoap subprocess management. OCaml DSL requires care.

---

## Phase 7 — Video Factory
**Goal:** Produce video output from ALPHA audio productions.  
**Dependencies:** FFmpeg (existing), Remotion (pending license decision)

### Path A: FFmpeg-only (no Remotion)
- Use FFmpeg `lavfi` for waveform visualizations
- Text overlay via `drawtext` filter
- Solid/gradient backgrounds via `color` input
- Lower cost, lower visual quality

### Path B: Remotion (if license accepted)
- React-rendered frames via headless Chrome
- Full design system visual quality
- Cloud rendering via Remotion Lambda

### Decision needed: Remotion license terms acceptable for ALPHA's commercial roadmap?

---

## Phase 8 — E2E Tests (Playwright)
**Goal:** Browser-based smoke tests for critical user flows.  
**Timeline:** Should run in parallel with other phases, not wait until end.

### Tasks
1. Install Playwright in `ui/`
2. Write 5 smoke tests:
   - Health check passes
   - Auth flow: wrong token → error; correct token → dashboard
   - Upload audio → transcription returns text
   - Upload audio → subtitle download (SRT)
   - Audio processing → normalized file returned
3. Add Playwright job to GitHub Actions CI

---

## Approval Gate Summary

Before any implementation begins, explicit approval is required for:

| Phase | Decision needed |
|-------|----------------|
| Phase 0 | Approve rate-limit config values |
| Phase 1 | Approve wavesurfer.js addition to UI |
| Phase 2 | Approve WhisperX optional dependency |
| Phase 3 | Approve librosa optional dependency |
| Phase 5 | MPL-2.0 legal review + voice cloning authorization model |
| Phase 6 | Broadcast module priority and infrastructure commitment |
| Phase 7 | Remotion license decision |

**This document is a proposal. Implementation begins only after approval.**
