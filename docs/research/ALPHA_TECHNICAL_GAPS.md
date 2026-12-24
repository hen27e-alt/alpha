# ALPHA — Technical Gaps Analysis
**Date:** 2026-12-23  
**Based on:** Repository audit, existing codebase review, platform specification

---

## Gap Severity Classification

| Severity | Meaning |
|----------|---------|
| 🔴 Critical | Blocks core user value or causes production failures |
| 🟠 Major | Significantly limits platform capability |
| 🟡 Moderate | Important feature missing, workaround exists |
| 🟢 Minor | Quality of life, edge cases |

---

## GAP-01: No waveform visualization in the UI
**Severity:** 🟠 Major  
**Identified from:** wavesurfer.js audit  
**Current state:** The transcription and audio processing workspaces have no visual audio representation. Users upload a file and wait — no feedback on duration, waveform, silence sections, or transcript word positions.  
**Impact:** Users cannot visually navigate audio, review transcript segments against the waveform, or identify where processing changed the audio.  
**Gap:** `wavesurfer.js` package not installed. No `WaveformPlayer` component exists.  
**Fix:** Add wavesurfer.js, build `WaveformPlayer` component with region support for transcript segments.

---

## GAP-02: Transcription produces segment-level, not word-level timestamps
**Severity:** 🟠 Major  
**Identified from:** faster-whisper / WhisperX audit  
**Current state:** `FasterWhisperProvider` uses segment-level timestamps. Subtitles are timed per sentence block, not per word.  
**Impact:** Subtitle accuracy is ±3–5 seconds. Word-level timing (±50ms with WhisperX alignment) is standard in professional production tools.  
**Gap:** `word_timestamps=True` not passed to faster-whisper. WhisperX forced alignment not available.  
**Fix:** Enable `word_timestamps=True` in FasterWhisperProvider. Add WhisperX as optional high-quality path.

---

## GAP-03: Diarization quality degrades silently when HUGGINGFACE_TOKEN is absent
**Severity:** 🟠 Major  
**Identified from:** pyannote.audio audit  
**Current state:** `diarization.py` falls back to heuristic energy clustering without warning the user. The heuristic produces poor results on overlapping speech.  
**Impact:** Users see speaker labels but do not know they are low-quality estimates. Incorrect speaker attribution in transcripts.  
**Gap:** No capability check at startup or runtime that reports diarization quality level.  
**Fix:** Add `/v1/capabilities` entry for `audio.diarization` with `quality: "neural" | "heuristic"`. Show quality warning in UI.

---

## GAP-04: No audio effects beyond normalize/silence/noise reduction
**Severity:** 🟡 Moderate  
**Identified from:** FFmpeg / Pedalboard audit  
**Current state:** `ffmpeg_engine.py` covers normalize, silence removal, noise reduction (afftdn). No EQ, compressor, reverb, gate, or stereo widener.  
**Impact:** Post-production quality is limited. Professional audio mastering is not possible.  
**Gap:** FFmpeg filters `acompressor`, `equalizer`, `aecho` not exposed.  
**Fix:** Add `equalize()`, `compress()`, `reverb()` functions to ffmpeg_engine.py using FFmpeg filter primitives. No new dependencies.

---

## GAP-05: No audio analysis (BPM, key, energy, silence boundaries)
**Severity:** 🟡 Moderate  
**Identified from:** librosa audit  
**Current state:** ALPHA can process audio but cannot analyze it. No BPM detection, no musical key, no energy profile.  
**Impact:** Music library cannot be tagged or searched by musical characteristics. Chapter detection in podcasts is manual.  
**Gap:** `librosa` not installed. No `AudioAnalysisEngine` module.  
**Fix:** Add `librosa` to `[analysis]` optional deps. Build `analysis_engine.py` with BPM, key, onset, energy features.

---

## GAP-06: Voice cloning not implemented
**Severity:** 🟡 Moderate  
**Identified from:** Coqui TTS audit, platform spec  
**Current state:** Platform spec requires "Voice Cloning Engine — creates voice models from authorized samples." Nothing is built.  
**Impact:** A core differentiating feature of the platform is completely absent.  
**Gap:** No `voice_cloning.py` module. No `/v1/voice/clone` endpoint. No voice identity management.  
**Fix:** Vendor XTTS inference code from archived Coqui TTS. Build voice_cloning.py with 3-second enrollment and inference. Add voice profile storage to SQLite schema.

---

## GAP-07: Job hierarchy — sub-jobs not supported
**Severity:** 🟡 Moderate  
**Identified from:** BullMQ audit, STORY DAY engine review  
**Current state:** ALPHA's job queue is flat. STORY DAY produces one top-level job but internally runs multiple synchronous steps (TTS, mix, normalize). If any step fails, the entire job is re-run from the start.  
**Impact:** Long productions (10-minute story) restart from zero on failure. No visibility into which step failed.  
**Gap:** No parent/child job relationship in `production_jobs` schema. Worker runtime has no concept of job steps.  
**Fix:** Add `parent_job_id` column and step tracking to jobs schema. Update worker to report step progress. Align with BullMQ flow producer pattern.

---

## GAP-08: No rate limiting on paid API calls
**Severity:** 🔴 Critical  
**Identified from:** BullMQ / platform spec cost policy  
**Current state:** Any number of concurrent STORY DAY or script generation jobs can run, all calling OpenAI. There is no throttle.  
**Impact:** A single burst of requests (or a bug) could generate unexpected OpenAI bills — directly violating the platform's zero-budget policy.  
**Gap:** No `MAX_CONCURRENT_OPENAI_JOBS` config. No token budget tracking. No circuit breaker.  
**Fix:** Add `MAX_CONCURRENT_OPENAI_JOBS=2` (default) to config. Enforce via worker semaphore. Add `OPENAI_MONTHLY_BUDGET_USD` config with hard-stop circuit breaker.

---

## GAP-09: No broadcast / streaming capability
**Severity:** 🟡 Moderate  
**Identified from:** AzuraCast / Liquidsoap / Icecast audit  
**Current state:** The broadcast workspace exists in the UI as a placeholder. No backend module, no streaming server.  
**Impact:** Radio and live broadcast — a core platform module — is completely unimplemented.  
**Gap:** No `broadcast_engine.py`. No Liquidsoap integration. No Icecast connection. No scheduling model.  
**Fix:** Design `BroadcastEngine` with Liquidsoap subprocess control and AzuraCast API integration. Build scheduling data model.

---

## GAP-10: No video generation or subtitle burning
**Severity:** 🟡 Moderate  
**Identified from:** Remotion / FFmpeg audit  
**Current state:** `ffmpeg_engine.py` has `add_subtitles_to_video()` and `merge_audio_video()` but no video generation from scratch. The Video Factory module is unimplemented.  
**Impact:** STORY DAY can produce audio but not a complete audio-visual product with branded visuals.  
**Gap:** No programmatic video generation. Remotion license not decided.  
**Fix (immediate):** Use FFmpeg `lavfi` (virtual inputs) to generate waveform visualizations, solid-color backgrounds, and text overlays. No external library needed. Remotion decision remains pending.

---

## GAP-11: No music library or asset search
**Severity:** 🟡 Moderate  
**Identified from:** Platform spec  
**Current state:** `assets` table stores uploaded files with metadata but has no tagging, genre, BPM, or licensing metadata. No search beyond filename.  
**Impact:** Users cannot find background music by mood, BPM or duration.  
**Gap:** Assets schema lacks audio-specific metadata columns. No search endpoint.  
**Fix:** Extend assets schema with `bpm`, `key`, `energy`, `genre`, `license_type`, `duration_seconds`. Build search endpoint. Requires GAP-05 (librosa) for auto-population.

---

## GAP-12: No multi-language UI
**Severity:** 🟢 Minor  
**Identified from:** Platform spec requirement for Hebrew-first with English support  
**Current state:** UI is Hebrew-only. All labels, errors, and notices are hard-coded Hebrew strings.  
**Impact:** English-language users (future commercial customers) cannot use the platform.  
**Gap:** No i18n framework. No translation dictionary.  
**Fix:** Add `react-i18next`. Extract all Hebrew strings to `he.json`. Add `en.json` translation file. Low priority until commercial expansion.

---

## GAP-13: No end-to-end tests
**Severity:** 🟠 Major  
**Identified from:** ALPHA engineering handoff requirements  
**Current state:** 63 unit and integration tests cover Python backend. No browser-based E2E tests.  
**Impact:** UI regressions are not caught. The CI badge is green but the actual user workflow is untested.  
**Gap:** No Playwright test suite. No smoke test that verifies login → transcribe → download works in a browser.  
**Fix:** Add Playwright. Build 3 E2E smoke tests: (1) health check, (2) auth flow, (3) transcription round-trip.

---

## GAP-14: Docker Compose does not include NEXUS
**Severity:** 🟠 Major  
**Identified from:** Deployment review  
**Current state:** `docker-compose.yml` runs ALPHA only. NEXUS is a separate project with its own compose file.  
**Impact:** Running ALPHA + NEXUS together requires manually coordinating two compose stacks. The two services cannot reference each other by container name.  
**Gap:** No combined `docker-compose.yml` that runs both services on a shared Docker network.  
**Fix:** Add NEXUS as a service in ALPHA's `docker-compose.yml` using `git submodule` or external service reference. Set `ALPHA_BASE_URL=http://alpha:8101` in NEXUS.

---

## Priority Order

| Priority | Gap | Effort | Severity |
|----------|-----|--------|----------|
| 1 | GAP-08: OpenAI rate limiting | Low | 🔴 Critical |
| 2 | GAP-01: Waveform visualization | Low | 🟠 Major |
| 3 | GAP-02: Word-level timestamps | Low | 🟠 Major |
| 4 | GAP-03: Diarization quality reporting | Low | 🟠 Major |
| 5 | GAP-13: E2E tests | Medium | 🟠 Major |
| 6 | GAP-14: Combined Docker Compose | Low | 🟠 Major |
| 7 | GAP-05: librosa analysis engine | Low | 🟡 Moderate |
| 8 | GAP-04: Audio effects (EQ, compressor) | Low | 🟡 Moderate |
| 9 | GAP-07: Job hierarchy | Medium | 🟡 Moderate |
| 10 | GAP-06: Voice cloning | High | 🟡 Moderate |
| 11 | GAP-09: Broadcast module | High | 🟡 Moderate |
| 12 | GAP-10: Video generation | Medium | 🟡 Moderate |
| 13 | GAP-11: Music library search | Medium | 🟡 Moderate |
| 14 | GAP-12: i18n | Medium | 🟢 Minor |
