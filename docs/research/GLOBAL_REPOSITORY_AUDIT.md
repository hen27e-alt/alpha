# ALPHA — Global Repository Audit
**Branch:** `work/alpha-foundation-audit`  
**Date:** 2026-12-23  
**Scope:** 20 open-source repositories evaluated for engineering learning, component reuse and integration

---

## Evaluation Criteria

| Dimension | Description |
|-----------|-------------|
| Relevance | How directly it addresses an ALPHA capability gap |
| Integration difficulty | Low / Medium / High / Not applicable |
| License risk | None / Low / Medium / High |
| Recommendation | Integrate / Adapt / Study / Reject |

---

## 1. FFmpeg
**URL:** https://github.com/FFmpeg/FFmpeg  
**Language:** C  
**License:** LGPL-2.1 (libraries), GPL-2.0 (some components)  
**Stars:** ~45,000+

### What it does
The definitive open-source multimedia framework. Covers decoding, encoding, transcoding, muxing, demuxing, streaming, filtering and playback of virtually every audio and video format known.

### What ALPHA already does with it
`ffmpeg_engine.py` calls the FFmpeg **binary** as a subprocess. This is the correct integration pattern — it avoids the GPL-contamination risk of linking the C libraries directly.

### What ALPHA can learn
- **Filtergraph API:** FFmpeg's `-filter_complex` supports graph-based audio pipelines (EQ, compressor, reverb, sidechaining) that ALPHA's current ffmpeg_engine does not expose. Worth wrapping.
- **Loudness normalization:** `loudnorm` filter implements EBU R128 / LUFS normalization correctly. ALPHA's current `normalize_loudness()` already uses this but could expose more parameters (true peak limiting, dual-pass).
- **Silence detection:** `silencedetect` + `silenceremove` filters are more accurate than ALPHA's current implementation.
- **Segment and chapter support:** `segment` muxer for splitting output into timed chunks — useful for podcast chapters.
- **HLS/DASH streaming:** For future broadcast module.

### Relevant modules
- `libavfilter` — audio filter graphs
- `libavcodec` — codec support
- `loudnorm`, `afftdn`, `anlmdn` — noise reduction filters
- `silencedetect`, `silenceremove` — silence handling

### Integration difficulty
**Low** — ALPHA already calls FFmpeg as subprocess. Extensions are parameter additions to existing wrappers.

### License and commercial implications
Calling the FFmpeg binary as subprocess does not create a derived work. LGPL libraries can be linked dynamically without GPL contamination. No commercial restriction.

### Recommendation
**Integrate (extend existing wrappers).** ALPHA's ffmpeg_engine.py should expose `afftdn` (noise reduction), `acompressor`, `equalizer`, and HLS output. No new dependencies needed.

---

## 2. Audacity
**URL:** https://github.com/audacity/audacity  
**Language:** C++  
**License:** GPL-2.0  
**Stars:** ~12,000+

### What it does
Desktop DAW with multi-track editing, real-time effects (via Nyquist, LADSPA, VST), spectral analysis, noise profiling and label tracks.

### What ALPHA can learn
- **Noise profile / subtract workflow:** Audacity's `Effect > Noise Reduction` builds a noise profile from a silent section then subtracts it. Algorithmically superior to FFmpeg's `afftdn` for studio work.
- **Label track / annotation model:** How audio annotations (cue points, regions, notes) are stored. Useful for ALPHA's transcription segments model.
- **Effect chain architecture:** Audacity chains effects per-track. Inspiration for ALPHA's future multi-step processing pipeline.
- **Spectral view:** How frequency-domain visualization is implemented.

### Integration difficulty
**High** — C++ desktop app, not embeddable as a library.

### License and commercial implications
GPL-2.0. Cannot link or incorporate into ALPHA without GPL-contaminating the entire codebase. Study only.

### Recommendation
**Study only.** Learn from architecture and algorithms but do not import code.

---

## 3. Ardour
**URL:** https://github.com/Ardour/ardour  
**Language:** C++  
**License:** GPL-2.0  
**Stars:** ~3,500+

### What it does
Professional-grade DAW targeting recording studios. Supports MIDI, audio, automation lanes, non-destructive editing, plugin hosting (LV2, VST, AU).

### What ALPHA can learn
- **Session model:** How a DAW represents a recording session as a persistent, non-destructive tree of tracks, regions and playlists. Directly relevant to ALPHA's future audio editing feature.
- **Non-destructive editing:** Operations are stored as a list of edits on top of source files. Original files are never modified. ALPHA's principle of "preserve source media" aligns exactly.
- **Routing/bus model:** Audio signal routing graph. Future multi-track ALPHA would benefit from this.
- **Plugin architecture:** How LV2/VST plugins are loaded and sandboxed.

### Integration difficulty
**High** — deeply coupled C++ monolith.

### License and commercial implications
GPL-2.0. No code reuse.

### Recommendation
**Study only.** Session model and non-destructive editing philosophy are directly applicable to ALPHA's roadmap.

---

## 4. wavesurfer.js
**URL:** https://github.com/katspaugh/wavesurfer.js  
**Language:** TypeScript/JavaScript  
**License:** BSD-3-Clause  
**Stars:** ~9,000+

### What it does
Browser-based waveform visualization and audio playback library. Renders audio waveforms on HTML5 Canvas/WebAudio, supports regions, timecodes, zoom, plugins (timeline, minimap, spectrogram, record).

### What ALPHA can learn
- **Waveform rendering:** Efficient peak extraction and Canvas rendering. ALPHA's UI currently has no waveform display.
- **Region/selection model:** Click-and-drag regions for looping, cutting, annotating. Directly useful for subtitle and diarization review in the ALPHA UI.
- **WebAudio integration:** Routing audio through the WebAudio API for in-browser processing, visualization and monitoring.
- **Plugin architecture:** Clean plugin API — each feature (timeline, spectrogram, record) is an optional plugin.

### Relevant modules
- `WaveSurfer` — core renderer
- `RegionsPlugin` — selection regions (useful for transcript segments)
- `TimelinePlugin` — time ruler
- `RecordPlugin` — microphone recording

### Integration difficulty
**Low** — npm package, TypeScript-first, React-compatible.

### License and commercial implications
BSD-3-Clause. Fully permissive. Can be used in commercial products without restriction. Attribution required in documentation.

### Recommendation
**Integrate.** Add wavesurfer.js to the ALPHA UI for waveform visualization in the transcription and audio processing workspaces. This is the single highest-value UI dependency ALPHA is missing.

---

## 5. Spotify Pedalboard
**URL:** https://github.com/spotify/pedalboard  
**Language:** Python (C++ internals via JUCE)  
**License:** GPL-3.0  
**Stars:** ~5,500+

### What it does
Python library for audio effects by Spotify. Wraps professional audio effects (reverb, compressor, chorus, delay, distortion, noise gate, resample) and can load VST3/AU plugins. GPU-accelerated batch processing.

### What ALPHA can learn
- **Effect chain API:** `pedalboard.Pedalboard([Reverb(), Compressor(), Gain()])` — simple, composable. Inspiration for ALPHA's audio processing pipeline design.
- **VST3/AU plugin loading:** Could allow ALPHA users to add professional studio plugins.
- **Batch offline processing:** Efficient processing of large files via streaming.
- **Audio quality:** JUCE internals are professional grade.

### Relevant modules
- `pedalboard.Pedalboard` — effect chain
- `pedalboard.io` — audio I/O, streaming
- `pedalboard.AudioStream` — real-time processing

### Integration difficulty
**Medium** — pip installable, but GPL-3.0 creates license tension.

### License and commercial implications
**GPL-3.0.** This is a critical issue. If ALPHA imports pedalboard, the entire ALPHA codebase must be GPL-3.0. This conflicts with potential commercial licensing of ALPHA. **Do not import pedalboard until a commercial licensing decision is made.**

### Recommendation
**Study / Conditional.** The API design is excellent inspiration. Only integrate if ALPHA commits to GPL-3.0 or if Spotify grants a commercial exception. For now, implement similar effects through FFmpeg filters which carry no GPL contamination.

---

## 6. librosa
**URL:** https://github.com/librosa/librosa  
**Language:** Python  
**License:** ISC  
**Stars:** ~7,000+

### What it does
Scientific Python library for audio analysis. Covers beat tracking, tempo estimation, chroma features, MFCCs, spectral contrast, onset detection, pitch estimation, source separation, harmonic-percussive separation.

### What ALPHA can learn
- **Audio feature extraction:** BPM, key, energy, silence boundaries — all useful for the music library and content analysis modules.
- **Onset detection:** Finding where sounds begin — useful for subtitle alignment and diarization.
- **Harmonic-percussive separation:** Separating melody from rhythm — useful for music analysis.
- **Spectrogram computation:** Mel spectrograms are inputs to many AI models.

### Relevant modules
- `librosa.beat.beat_track()` — tempo and beat positions
- `librosa.effects.split()` — silence-aware splitting
- `librosa.feature.mfcc()` — features for audio classification
- `librosa.onset.onset_detect()` — onset detection

### Integration difficulty
**Low** — pip installable, well-maintained, ISC license.

### License and commercial implications
ISC. Fully permissive, equivalent to MIT. No commercial restriction.

### Recommendation
**Integrate for analysis features.** Add to `pyproject.toml` optional dependencies. Use for music library BPM/key analysis, silence detection improvement, and audio content classification. Do not add as a mandatory dependency — optional `[analysis]` extra.

---

## 7. faster-whisper
**URL:** https://github.com/SYSTRAN/faster-whisper  
**Language:** Python  
**License:** MIT  
**Stars:** ~15,000+

### What it does
Reimplementation of OpenAI Whisper using CTranslate2. 4× faster than original Whisper with same or better accuracy. Supports int8 quantization, batched inference, word-level timestamps.

### What ALPHA already does with it
`providers/local_audio.py` has a `FasterWhisperProvider`. It is the primary local transcription engine.

### What ALPHA can improve
- **Word-level timestamps:** faster-whisper supports `word_timestamps=True` — ALPHA currently only uses segment-level timestamps. Word-level enables more precise subtitle generation and diarization alignment.
- **VAD filter:** `vad_filter=True` removes silence before transcription, improving speed and accuracy. ALPHA should enable this by default for podcasts.
- **Batched transcription:** For long files, `batch_size` parameter enables faster processing.
- **Quantization options:** `compute_type="int8_float16"` for RTX 3090 — better speed/quality than current default.

### Integration difficulty
**Low** — already integrated, parameter extensions only.

### License and commercial implications
MIT. No restriction.

### Recommendation
**Extend existing integration.** Enable word timestamps, VAD filter, and expose compute_type in config.

---

## 8. WhisperX
**URL:** https://github.com/m-bain/WhisperX  
**Language:** Python  
**License:** BSD-4-Clause  
**Stars:** ~13,000+

### What it does
Extends faster-whisper with:
- **Forced alignment:** Uses phoneme-level models (wav2vec2) to align transcript text to audio with ±50ms accuracy.
- **Speaker diarization:** Integrates pyannote.audio for speaker labels directly in the transcription output.
- **Batch inference:** Processes multiple audio segments in parallel.

### What ALPHA can learn
- **Alignment pipeline:** WhisperX's `align()` function produces word-level timestamps that are far more accurate than Whisper's internal timestamps. This directly improves ALPHA's subtitle quality.
- **Combined diarize+transcribe:** Instead of ALPHA's current sequential transcription → diarization → merge, WhisperX does it in one pass with better speaker-word assignment.
- **Batching architecture:** How to process long audio files efficiently.

### Relevant modules
- `whisperx.load_model()` — model loading
- `whisperx.align()` — forced alignment
- `whisperx.assign_word_speakers()` — speaker assignment
- `whisperx.DiarizationPipeline` — pyannote wrapper

### Integration difficulty
**Medium** — requires pyannote.audio and wav2vec2 models. HUGGINGFACE_TOKEN needed.

### License and commercial implications
BSD-4-Clause includes the "advertising clause" — attribution required in all advertising materials. Low practical risk but worth noting.

### Recommendation
**Integrate as optional high-quality path.** When `HUGGINGFACE_TOKEN` is set, use WhisperX for transcription + diarization instead of the current two-step approach. Fall back to current faster-whisper + heuristic diarization when token is absent.

---

## 9. pyannote.audio
**URL:** https://github.com/pyannote/pyannote-audio  
**Language:** Python  
**License:** MIT  
**Stars:** ~6,000+

### What it does
Speaker diarization, speaker verification and speaker change detection using PyTorch-based neural models. The `pyannote/speaker-diarization-3.1` model is state of the art for identifying "who spoke when."

### What ALPHA already does with it
`diarization.py` attempts to use pyannote as the primary diarizer and falls back to heuristic energy clustering when unavailable.

### What ALPHA needs to fix
- **Model gating:** pyannote models require accepting Hugging Face terms of service and a token. ALPHA should check for `HUGGINGFACE_TOKEN` at startup and clearly report when diarization quality is degraded.
- **Pipeline version:** `pyannote/speaker-diarization-3.1` supports overlap detection; ALPHA should use this version explicitly.
- **Minimum segment duration:** Setting `min_duration_on=0.3` avoids false speaker changes on short noise events.

### Integration difficulty
**Medium** — model download on first use, requires HUGGINGFACE_TOKEN.

### License and commercial implications
MIT. The models have additional Hugging Face gating terms (not open) but usage in production is permitted. No revenue sharing required.

### Recommendation
**Complete existing integration.** Document clearly that HUGGINGFACE_TOKEN enables high-quality diarization. Add startup capability check that reports diarization quality level.

---

## 10. whisper.cpp
**URL:** https://github.com/ggml-org/whisper.cpp  
**Language:** C/C++  
**License:** MIT  
**Stars:** ~38,000+

### What it does
C/C++ port of Whisper with no Python dependency. Runs on CPU, CUDA, Metal (Apple Silicon), OpenCL. GGUF quantized models. Provides a Python binding and a server mode with OpenAI-compatible API.

### What ALPHA can learn
- **OpenAI-compatible server mode:** `whisper.cpp` can run as a local server that accepts the same API calls as OpenAI's `/v1/audio/transcriptions`. ALPHA could point its OpenAI provider to a local whisper.cpp server with no code changes.
- **Performance on CPU:** whisper.cpp is 2-5× faster than Python Whisper on CPU for the same model size.
- **GGUF models:** Quantized models are smaller and faster. `ggml-large-v3-turbo-q5_0.bin` is 1.1 GB with near-full accuracy.

### Integration difficulty
**Low** — ALPHA just needs to set `OPENAI_BASE_URL=http://localhost:8080/v1` to point to a local whisper.cpp server. Zero code changes required.

### License and commercial implications
MIT. No restriction.

### Recommendation
**Document as deployment option.** Add to documentation: users can run whisper.cpp locally and point ALPHA at it via `OPENAI_BASE_URL`. No code changes needed.

---

## 11. Coqui TTS
**URL:** https://github.com/coqui-ai/TTS  
**Language:** Python  
**License:** MPL-2.0  
**Stars:** ~36,000+

### What it does
Comprehensive TTS framework supporting 1,100+ languages and accents. Models include XTTS (multilingual, voice cloning), YourTTS, Tortoise, VITS. Hebrew support via IVRit model and others. **Repository is archived as of January 2024** — no active development.

### What ALPHA can learn
- **XTTS voice cloning:** 3-second voice sample → cloned voice. The core algorithm for ALPHA's voice cloning engine.
- **Hebrew models:** IVRit-based Hebrew TTS is available as a Coqui-compatible model.
- **Model zoo:** 1,100+ pre-trained models covering edge cases.
- **Speaker embedding:** How voice identity is encoded as a vector. Foundation for ALPHA's voice profile system.

### Relevant modules
- `TTS.api.TTS` — high-level inference API
- `TTS.tts.configs.xtts_config` — XTTS voice cloning config
- `TTS.tts.models.xtts` — XTTS model

### Integration difficulty
**Medium** — pip installable but heavy (PyTorch dependency). Archived repo means no security patches.

### License and commercial implications
MPL-2.0. File-level copyleft: modified Coqui files must be published, but ALPHA files that call Coqui remain proprietary. Commercial use is permitted.

### Recommendation
**Adapt (fork key components).** Since the repo is archived, vendor the specific XTTS inference code needed for voice cloning rather than depending on the package. Use as reference implementation for ALPHA's voice cloning engine. Do not add as a live dependency without evaluating alternatives (Kokoro, StyleTTS2).

---

## 12. ComfyUI
**URL:** https://github.com/Comfy-Org/ComfyUI  
**Language:** Python  
**License:** GPL-3.0  
**Stars:** ~65,000+

### What it does
Node-based workflow engine for AI image/video generation. Users wire nodes (models, samplers, processors, outputs) into a graph that executes a generative pipeline. The key architectural pattern: **workflow as a serializable, editable, executable graph**.

### What ALPHA can learn
- **Node/graph workflow model:** ALPHA's current pipeline (write script → TTS → normalize → subtitle → merge) is linear. ComfyUI's architecture allows branching, conditional execution, loops and re-use of intermediate results.
- **Execution engine:** How ComfyUI validates graph topology, determines execution order, and handles errors at each node.
- **Frontend graph editor:** React-based visual workflow builder. Inspiration for ALPHA's future "AI Director" visual pipeline editor.
- **Custom node system:** Third-party capability extension without modifying core. ALPHA could allow NEXUS or other systems to inject custom processing nodes.

### Integration difficulty
**High** — deeply coupled to image generation. Architecture patterns are valuable, but lifting code is impractical.

### License and commercial implications
GPL-3.0. No code reuse without GPL contamination.

### Recommendation
**Study only.** The node-graph workflow architecture is the right long-term model for ALPHA's AI Director. Design ALPHA's pipeline engine inspired by ComfyUI's execution model but implement independently.

---

## 13. Remotion
**URL:** https://github.com/remotion-dev/remotion  
**Language:** TypeScript/React  
**License:** Remotion License (custom)  
**Stars:** ~21,000+

### What it does
Programmatic video creation using React. Each video frame is a rendered React component. Supports compositions, sequences, audio mixing, animations, remote rendering, Lambda rendering. Outputs MP4/WebM via headless Chrome + FFmpeg.

### What ALPHA can learn
- **React-as-video-renderer:** Each frame = React render. This is a powerful pattern for ALPHA's video subtitle/caption overlay feature.
- **Composition model:** `<Composition>`, `<Sequence>`, `<Audio>` components map cleanly to ALPHA's script/chapter/narration model.
- **Audio sync:** `<Audio>` component with `startFrom`/`endAt` for mixing narration + background music — mirrors ALPHA's story_day pipeline in TypeScript.
- **Lambda rendering:** Distributed video rendering via AWS Lambda — relevant for ALPHA's future cloud scale.

### License and commercial implications
**Remotion License — NOT open source.** Free for companies under $1M revenue / fewer than 3 developers. Commercial license required above those thresholds. This is a significant constraint for ALPHA's commercial roadmap.

### Recommendation
**Study / Conditional.** The architectural ideas are valuable. For ALPHA's video factory, evaluate whether Remotion's license terms are acceptable long-term. Alternative: use FFmpeg directly for video generation (more complex but no license risk). Do not integrate until commercial licensing decision is made.

---

## 14. AzuraCast
**URL:** https://github.com/AzuraCast/AzuraCast  
**Language:** PHP/TypeScript  
**License:** Apache-2.0  
**Stars:** ~3,500+

### What it does
Complete web radio management platform: station management, playlist scheduling, AutoDJ (Liquidsoap), Icecast/SHOUTcast streaming, listener analytics, podcast publishing, live DJ support.

### What ALPHA can learn
- **Station/playlist data model:** How a radio station's schedule (shows, playlists, priority, repeat) is modelled as database entities.
- **AutoDJ integration:** AzuraCast drives Liquidsoap to execute scheduled playlists. The control-plane / streaming-plane separation is directly applicable to ALPHA's broadcast module.
- **Podcast publishing API:** AzuraCast's podcast features (RSS feed generation, episode management) could inform ALPHA's podcast distribution module.
- **Listener analytics schema:** Streams → listeners → geographic distribution → listening duration.

### Integration difficulty
**Medium** — different stack (PHP). REST API can be called from ALPHA's Python backend.

### License and commercial implications
Apache-2.0. Fully permissive for commercial use.

### Recommendation
**Study + API integration.** For ALPHA's broadcast module, consider calling AzuraCast's REST API instead of building a streaming stack from scratch. ALPHA could act as an AI-powered content producer that feeds an AzuraCast station.

---

## 15. LibreTime
**URL:** https://github.com/LibreTime/libretime  
**Language:** PHP/Python  
**License:** Apache-2.0  
**Stars:** ~700+

### What it does
Fork of AirTime. Radio broadcast automation: scheduling, playout, Liquidsoap integration, metadata management. Less actively maintained than AzuraCast.

### What ALPHA can learn
- **Playout scheduling model:** How a broadcast schedule (show → segment → track) is stored and executed.
- **Liquidsoap telnet control:** How LibreTime commands Liquidsoap at runtime via telnet protocol.

### License and commercial implications
Apache-2.0. No restriction.

### Recommendation
**Study only.** AzuraCast is more mature and covers the same ground. If studying broadcast automation, prefer AzuraCast.

---

## 16. Liquidsoap
**URL:** https://github.com/savonet/liquidsoap  
**Language:** OCaml  
**License:** GPL-2.0  
**Stars:** ~1,500+

### What it does
Streaming media toolkit for radio automation. DSL (Liquidsoap language) for describing complex audio pipelines: playlists, fallbacks, live inputs, crossfading, metadata injection, Icecast/SHOUTcast output.

### What ALPHA can learn
- **Fallback chain pattern:** `fallback([live_input, playlist, emergency_track])` — if live DJ drops, fall back to playlist; if playlist empty, play emergency. Directly applicable to ALPHA's broadcast reliability model.
- **Crossfade:** Smooth transitions between tracks. FFmpeg can do this but Liquidsoap's crossfade is more configurable.
- **Metadata injection:** Injecting now-playing metadata into the stream.

### Integration difficulty
**High** — OCaml DSL, requires Liquidsoap installed on server.

### License and commercial implications
GPL-2.0. Calling Liquidsoap as a subprocess (not linking) avoids GPL contamination. Same pattern as ALPHA's FFmpeg usage.

### Recommendation
**Integrate as subprocess for broadcast module.** When broadcast module is built, Liquidsoap is the right engine to drive it. Call via subprocess, not via linking.

---

## 17. Icecast
**URL:** https://github.com/xiph/Icecast-Server  
**Language:** C  
**License:** GPL-2.0  
**Stars:** ~1,200+

### What it does
Open-source audio/video streaming server. Accepts source streams (from Liquidsoap, Darkice, etc.) and distributes to listeners via HTTP. Supports MP3, AAC, Ogg/Vorbis, WebM.

### What ALPHA can learn
- **Stream distribution architecture:** Source → mount point → listeners. Clear separation between content producer and stream distributor.
- **Admin API:** Icecast exposes an HTTP admin API for listener stats, stream metadata, source connections.

### Integration difficulty
**Low** — ALPHA would call its HTTP API, not link to it.

### License and commercial implications
GPL-2.0. Using as a network service (not linking code) does not create GPL obligations. This is the standard interpretation (SaaS exception).

### Recommendation
**Integrate as broadcast server.** ALPHA's broadcast module should use Icecast for stream distribution, controlled via its HTTP API. No license risk from network-service usage.

---

## 18. LiveKit Agents
**URL:** https://github.com/livekit/agents  
**Language:** Python  
**License:** Apache-2.0  
**Stars:** ~6,000+

### What it does
Framework for building real-time AI voice agents. Integrates STT (Whisper, Deepgram, Google), LLM (OpenAI, Anthropic), TTS (ElevenLabs, Cartesia, OpenAI) into a WebRTC pipeline. Supports function calling, interruption handling, voice activity detection, multimodal (vision) agents.

### What ALPHA can learn
- **Voice agent pipeline:** STT → LLM → TTS as a streaming pipeline with interruption. This is the pattern for ALPHA's future "AI Director" that speaks, listens and directs productions.
- **Worker pool pattern:** `agents.WorkerOptions` with auto-scaling. Directly applicable to ALPHA's worker runtime.
- **Plugin architecture:** Each STT/LLM/TTS provider is a swappable plugin. ALPHA's provider adapter pattern is similar but less structured.
- **Silence detection / endpointing:** How LiveKit determines when a speaker has finished. Directly applicable to ALPHA's recording module.

### Relevant modules
- `livekit.agents.pipeline.VoicePipelineAgent` — full voice agent
- `livekit.agents.stt.STT` — STT interface
- `livekit.agents.tts.TTS` — TTS interface
- `livekit.agents.llm.LLM` — LLM interface

### Integration difficulty
**Medium** — requires LiveKit server. Standalone agent patterns can be adapted without the full LiveKit stack.

### License and commercial implications
Apache-2.0. No restriction.

### Recommendation
**Study + Adapt patterns.** The plugin interface design and voice pipeline architecture are directly applicable to ALPHA's provider adapter system. Adapt the STT/TTS interface patterns into ALPHA's engine design. Full LiveKit integration is future scope when real-time voice features are needed.

---

## 19. Temporal
**URL:** https://github.com/temporalio/temporal  
**Language:** Go  
**License:** MIT  
**Stars:** ~12,000+

### What it does
Durable workflow orchestration engine. Workflows are code that survives crashes, restarts, and deployments. Supports retries, timeouts, activity heartbeats, signals, queries, child workflows, versioning. Used in production by Netflix, Snap, Stripe.

### What ALPHA can learn
- **Workflow-as-code:** Instead of ALPHA's current SQLite job queue with manual state machine, Temporal workflows are ordinary Python/Go functions that the engine replays after crashes.
- **Heartbeat / lease model:** Temporal's `activity.RecordHeartbeat()` is exactly what ALPHA's worker runtime implements manually. Temporal makes this production-grade and automatic.
- **Long-running workflows:** A STORY DAY production that takes 10 minutes survives a server restart — the workflow resumes from where it was.
- **Saga pattern:** For multi-step productions (transcribe + align + diarize + normalize + subtitle), Temporal handles compensation if any step fails.

### Integration difficulty
**High** — requires running a Temporal server (or Temporal Cloud). Significant operational complexity. Would replace ALPHA's SQLite job queue entirely.

### License and commercial implications
MIT. Temporal Cloud is commercial but self-hosted is free. No restriction on ALPHA using the SDK.

### Recommendation
**Study / Future scope.** ALPHA's current worker runtime is adequate for the current scale. When ALPHA reaches production load with concurrent long-running productions, Temporal is the right replacement. Document this as a future architectural upgrade path. Do not integrate now.

---

## 20. BullMQ
**URL:** https://github.com/taskforcesh/bullmq  
**Language:** TypeScript/JavaScript  
**License:** MIT  
**Stars:** ~6,500+

### What it does
Redis-based job queue for Node.js. Supports priorities, delayed jobs, rate limiting, job dependencies, flow producers (parent/child job hierarchies), repeatable jobs, sandboxed processors, metrics.

### What ALPHA can learn
- **Job hierarchy / flow:** BullMQ's `FlowProducer` creates parent/child job trees where the parent waits for all children. Directly applicable to ALPHA's STORY DAY pipeline where sub-jobs (TTS, music, normalize) must complete before the final job assembles the output.
- **Rate limiting:** Prevents over-use of paid APIs (OpenAI) by limiting jobs per time window. Exactly what ALPHA's cost-control policy requires.
- **Sandboxed processors:** Jobs run in separate worker processes — a crash in one job does not affect the queue. ALPHA's current worker runs all jobs in the same process.
- **Metrics:** Queue depth, processing time, failure rate — useful for ALPHA's operational dashboard.

### Integration difficulty
**High** — requires Redis. ALPHA currently uses SQLite. Migration is non-trivial.

### License and commercial implications
MIT. No restriction.

### Recommendation
**Study / Future scope.** The flow producer pattern and rate-limiting concepts are directly applicable to ALPHA. For now, implement the job hierarchy pattern in ALPHA's existing SQLite worker. Migrate to BullMQ when multi-process isolation and Redis infrastructure are justified by scale.

---

## Summary Table

| # | Repository | Recommendation | Priority | License Risk |
|---|-----------|---------------|----------|-------------|
| 1 | FFmpeg | **Integrate (extend wrappers)** | High | None |
| 2 | Audacity | Study only | Low | High (GPL) |
| 3 | Ardour | Study only | Low | High (GPL) |
| 4 | wavesurfer.js | **Integrate (UI)** | High | None (BSD-3) |
| 5 | Spotify Pedalboard | Study / Conditional | Medium | High (GPL) |
| 6 | librosa | **Integrate (analysis)** | Medium | None (ISC) |
| 7 | faster-whisper | **Extend existing** | High | None (MIT) |
| 8 | WhisperX | **Integrate (optional path)** | High | Low (BSD-4) |
| 9 | pyannote.audio | **Complete existing** | High | Low (MIT) |
| 10 | whisper.cpp | Document as deployment option | Low | None (MIT) |
| 11 | Coqui TTS | Adapt (vendor key components) | Medium | Low (MPL-2) |
| 12 | ComfyUI | Study only | Medium | High (GPL) |
| 13 | Remotion | Study / Conditional | Medium | Medium (custom) |
| 14 | AzuraCast | Study + API integration | Medium | None (Apache) |
| 15 | LibreTime | Study only | Low | None (Apache) |
| 16 | Liquidsoap | Subprocess for broadcast | Medium | None (subprocess) |
| 17 | Icecast | Integrate as broadcast server | Medium | None (network) |
| 18 | LiveKit Agents | Study + Adapt patterns | Medium | None (Apache) |
| 19 | Temporal | Study / Future scope | Low | None (MIT) |
| 20 | BullMQ | Study / Future scope | Low | None (MIT) |
