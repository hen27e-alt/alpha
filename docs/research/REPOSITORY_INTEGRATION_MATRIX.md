# ALPHA — Repository Integration Matrix
**Date:** 2026-12-23

Each cell shows: Integration type · Effort · Impact

---

## Matrix Key

| Symbol | Meaning |
|--------|---------|
| ✅ Already integrated | ALPHA uses this today |
| 🔧 Extend | Existing integration needs enhancement |
| ➕ Add | New integration to add |
| 📚 Study | Learn patterns, do not import code |
| ⚠️ Conditional | Requires a business decision first |
| ❌ Reject | License incompatible or not relevant |

---

## By ALPHA Module

### Transcription Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| faster-whisper | ✅ 🔧 Extend | Low | High | Add word timestamps, VAD filter, compute_type config |
| WhisperX | ➕ Add | Medium | High | Optional high-quality path with HUGGINGFACE_TOKEN |
| pyannote.audio | ✅ 🔧 Extend | Low | High | Complete capability check, document token requirement |
| whisper.cpp | 📚 Document | Low | Medium | Add docs: point ALPHA at local whisper.cpp server |
| librosa | ➕ Add | Low | Medium | Onset detection for subtitle alignment improvement |
| FFmpeg | ✅ Already | — | — | Pre-transcription format conversion already in place |

### Voice / TTS Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| faster-whisper | ✅ Already | — | — | Transcription, not TTS |
| Coqui TTS | ⚠️ Conditional | Medium | High | XTTS voice cloning — vendor, do not pip-depend |
| LiveKit Agents | 📚 Study | — | Medium | TTS interface design patterns |
| Pedalboard | ⚠️ Conditional | Low | Medium | Post-TTS audio effects — blocked on GPL decision |

### Audio Processing Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| FFmpeg | ✅ 🔧 Extend | Low | High | Expose afftdn, acompressor, equalizer, HLS |
| librosa | ➕ Add | Low | Medium | BPM, beat detection, onset, silence boundaries |
| Pedalboard | ⚠️ Conditional | Low | Medium | Studio-grade effects — GPL decision required |
| Audacity | 📚 Study | — | Low | Noise profile algorithm reference |

### Subtitle Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| faster-whisper | 🔧 Extend | Low | High | Word-level timestamps → precise subtitle timing |
| WhisperX | ➕ Add | Medium | High | Forced alignment → ±50ms accuracy |
| FFmpeg | ✅ Already | — | — | `add_subtitles_to_video()` already implemented |

### Script Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| LiveKit Agents | 📚 Study | — | Medium | Prompt engineering patterns for voice interaction |
| ComfyUI | 📚 Study | — | Medium | Node-graph workflow for AI Director |

### STORY DAY Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| FFmpeg | ✅ Already | — | — | Audio assembly already uses FFmpeg |
| Remotion | ⚠️ Conditional | High | High | React-based video rendering — license decision needed |
| Pedalboard | ⚠️ Conditional | Low | Medium | Background music mixing — GPL decision needed |

### Podcast Engine

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| FFmpeg | ✅ Already | — | — | Audio assembly |
| AzuraCast | ➕ API | Medium | Medium | RSS/distribution after ALPHA produces the episode |
| librosa | ➕ Add | Low | Low | Chapter boundary detection via beat/silence analysis |

### Broadcast Module (not yet built)

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| AzuraCast | ➕ REST API | Medium | High | Station management, scheduling |
| Liquidsoap | ➕ Subprocess | Medium | High | Stream playout engine |
| Icecast | ➕ Network | Low | High | Stream distribution server |
| LibreTime | 📚 Study | — | Low | Playout data model reference only |

### Worker Runtime / Job Queue

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| BullMQ | 📚 Study | — | Medium | Flow producer pattern for job hierarchies |
| Temporal | 📚 Study | — | Low | Future upgrade path when scale demands it |
| LiveKit Agents | 📚 Study | — | Medium | WorkerOptions auto-scaling pattern |

### UI / Frontend

| Repository | Type | Effort | Impact | Notes |
|-----------|------|--------|--------|-------|
| wavesurfer.js | ➕ Add | Low | High | Waveform display — single most impactful UI addition |
| ComfyUI | 📚 Study | — | Medium | Node editor inspiration for AI Director UI |
| Remotion | ⚠️ Conditional | High | High | Video preview in browser — license decision needed |

---

## By Repository — Concrete Action

| Repository | Concrete ALPHA action |
|-----------|----------------------|
| FFmpeg | Expose `afftdn`, `acompressor`, EQ in `ffmpeg_engine.py`. Add HLS output for future broadcast. |
| Audacity | None — study only. |
| Ardour | None — study only. Session model reference for future multi-track. |
| wavesurfer.js | `npm install wavesurfer.js` in UI. Add `WaveformPlayer` component for transcription and processing workspaces. |
| Pedalboard | None until GPL decision. If GPL-OK: add `[effects]` optional dep, wrap compressor/reverb/gate. |
| librosa | Add `librosa` to `[analysis]` optional deps. Implement `AudioAnalysisEngine`: BPM, key, onset, silence. |
| faster-whisper | Update `FasterWhisperProvider`: enable `word_timestamps=True`, `vad_filter=True`, expose `compute_type`. |
| WhisperX | Add `whisperx` to `[diarization]` optional dep. Use when HUGGINGFACE_TOKEN set for combined transcribe+diarize. |
| pyannote.audio | Add capability check at startup. Document HUGGINGFACE_TOKEN clearly in `.env.example`. |
| whisper.cpp | Add docs section: "Local Whisper via whisper.cpp server". No code change needed. |
| Coqui TTS | Vendor `TTS.tts.models.xtts` inference code into `voice_cloning.py`. Do not pip-depend on archived repo. |
| ComfyUI | None — node-graph architecture as inspiration for AI Director design. |
| Remotion | Pending license decision. If accepted: add `@remotion/core` for video factory. |
| AzuraCast | Design `BroadcastAdapter` class. Call AzuraCast REST API for broadcast module. |
| LibreTime | None — AzuraCast supersedes. |
| Liquidsoap | For broadcast module: generate Liquidsoap scripts, run as subprocess. |
| Icecast | For broadcast module: deploy Icecast, control via HTTP admin API. |
| LiveKit Agents | Adapt STT/TTS provider interface from LiveKit Agents design. |
| Temporal | None now. Document as upgrade path in `docs/PRODUCTION_JOBS.md`. |
| BullMQ | Implement flow/hierarchy pattern in SQLite worker now. Document BullMQ as future migration. |
