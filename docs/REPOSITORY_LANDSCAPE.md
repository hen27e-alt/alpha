# ALPHA — Repository Research Map (30 repositories)

Research date: 2026-12-12
Target: ALPHA, an independent Hebrew-first audio, voice, studio and broadcast platform.

This is a research shortlist, not an instruction to clone or embed every project. Each dependency must pass an architecture, security, platform, model-weight and commercial-license review before adoption. Code licenses do not automatically cover model weights, datasets, sample voices or generated assets.

## A. Speech, narration, dubbing and voice (8)

| # | Repository | Intended research/use | Integration priority | Notes |
|---|---|---|---|---|
| 1 | https://github.com/FunAudioLLM/CosyVoice | Multilingual TTS, streaming speech and voice adaptation | P1 | Verify Hebrew quality, GPU footprint and model terms. |
| 2 | https://github.com/fishaudio/fish-speech | Expressive multilingual voice generation | P1 | Review exact model and commercial-use terms; do not infer from repository code license. |
| 3 | https://github.com/resemble-ai/chatterbox | Expressive TTS and voice design | P1 | Evaluate voice quality, watermarking and consent controls. |
| 4 | https://github.com/myshell-ai/OpenVoice | Voice cloning and tone-color transfer | P2 | Require explicit voice-owner authorization and provenance. |
| 5 | https://github.com/SWivid/F5-TTS | Reference-conditioned TTS | P2 | Check language coverage and model-weight license. |
| 6 | https://github.com/hexgrad/Kokoro | Lightweight TTS candidate | P1 | Good candidate for local inference benchmarking. |
| 7 | https://github.com/OHF-Voice/piper1-gpl | Fast local/offline TTS | P1 | GPL-3.0 repository; review distribution obligations. |
| 8 | https://github.com/coqui-ai/TTS | TTS framework and model integrations | P2 | Review project/model maintenance and individual model terms. |

## B. Speech recognition, diarization and subtitles (5)

| # | Repository | Intended research/use | Integration priority | Notes |
|---|---|---|---|---|
| 9 | https://github.com/openai/whisper | Baseline multilingual ASR | P1 | Benchmark Hebrew accuracy on real ALPHA test samples. |
| 10 | https://github.com/SYSTRAN/faster-whisper | Efficient Whisper inference | P1 | Candidate for local transcription workers. |
| 11 | https://github.com/m-bain/whisperX | Word alignment and diarization workflow | P1 | Useful for subtitle timing and dubbing alignment. |
| 12 | https://github.com/pyannote/pyannote-audio | Speaker diarization and audio segmentation | P1 | Check model access terms and speaker-label confidence. |
| 13 | https://github.com/ggml-org/whisper.cpp | Local ASR runtime | P2 | Useful for CPU/edge deployment options. |

## C. Recording, editing, processing and studio audio (6)

| # | Repository | Intended research/use | Integration priority | Notes |
|---|---|---|---|---|
| 14 | https://github.com/Ardour/ardour | Professional multitrack DAW workflows | P2 | Study session, track, routing and automation concepts; not a drop-in web editor. |
| 15 | https://github.com/audacity/audacity | Recording/editing workflow and audio operations | P2 | Study editing operations and project interchange. |
| 16 | https://github.com/FFmpeg/FFmpeg | Core media conversion, trimming, muxing and rendering | P0 | Isolate execution, validate inputs and enforce resource limits. |
| 17 | https://github.com/xiph/rnnoise | Noise suppression | P1 | Benchmark speech quality and artifacts. |
| 18 | https://github.com/facebookresearch/demucs | Music source separation | P2 | Repository is archived; evaluate maintenance and alternatives before production use. |
| 19 | https://github.com/spotify/pedalboard | Audio effects and processing in Python | P2 | Review GPL-3.0 obligations before bundling/distribution. |

## D. Music, sound generation and audio intelligence (5)

| # | Repository | Intended research/use | Integration priority | Notes |
|---|---|---|---|---|
| 20 | https://github.com/facebookresearch/audiocraft | Generative music/audio research | P2 | Review model and dataset restrictions separately. |
| 21 | https://github.com/Anjok07/ultimatevocalremovergui | Vocal/instrumental separation workflows | P2 | Check model licenses and Windows packaging. |
| 22 | https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI | Voice conversion | P2 | Only authorized voices; protect against impersonation misuse. |
| 23 | https://github.com/Stability-AI/stable-audio-tools | Generative audio models and pipelines | P2 | Confirm model-specific terms and GPU requirements. |
| 24 | https://github.com/librosa/librosa | Music/audio analysis, tempo and features | P1 | Useful for classification, segmentation and metadata. |

## E. Radio, podcasting, equipment and company operations (6)

| # | Repository | Intended research/use | Integration priority | Notes |
|---|---|---|---|---|
| 25 | https://github.com/AzuraCast/AzuraCast | Internet radio station management, scheduling and automation | P1 | Study station, playlist, schedule and broadcast operations. |
| 26 | https://github.com/LibreTime/libretime | Radio scheduling and playout automation | P2 | Compare operational model with AzuraCast; avoid duplicating both initially. |
| 27 | https://github.com/savonet/liquidsoap | Playout, routing and live audio streaming engine | P1 | Strong candidate for broadcast automation adapter. |
| 28 | https://github.com/ad-aures/castopod | Podcast hosting, publishing and audience engagement | P2 | AGPL-3.0; repository is a synchronized mirror, upstream is Codeberg. |
| 29 | https://github.com/Shelf-nu/shelf.nu | Equipment inventory, bookings, check-in/out and asset tracking | P1 | Adapt concepts for microphones, interfaces, headphones, rooms and kits; inspect license before reuse. |
| 30 | https://github.com/frappe/erpnext | Departments, HR, projects, assets, purchasing and business operations | P2 | GPL-3.0; use as a workflow reference or integration candidate, not an assumed embedded dependency. |

## Cross-cutting ALPHA architecture derived from the research

1. **Studio Operations:** rooms, calendars, session bookings, engineers, producers, talent, equipment check-in/out, maintenance, inventory and session checklists.
2. **Department Management:** executive/operations, recording, voice talent, editing, sound design, music, broadcast, podcast, QA, rights/licensing, marketing and distribution.
3. **Production Projects:** briefs, scripts, takes, versions, approvals, task assignments, deadlines, budgets, deliverables and immutable activity history.
4. **Audio Engine Layer:** provider adapters for ASR, TTS, voice conversion, denoise, separation, mastering, analysis and streaming.
5. **Broadcast Layer:** station schedules, rundowns, playlists, automation, live inputs, fallback audio, logging and stream health.
6. **Rights and Consent:** speaker identity consent, voice-clone authorization, music usage rights, source provenance, retention and takedown workflows.
7. **NEXUS Boundary:** ALPHA remains a separate service; NEXUS calls only its documented, authenticated, versioned API.

## Adoption gates

- Confirm repository and model-weight licenses separately, including commercial use, redistribution, attribution and share-alike requirements.
- Benchmark Hebrew speech quality and pronunciation before choosing a default engine.
- Measure VRAM, RAM, CPU, latency and throughput on the actual Windows 11 machine and GPU.
- Prefer adapters and isolated workers over copying entire applications.
- Pin versions, scan dependencies, sandbox media processing, and maintain a software bill of materials.
- Do not import user voice samples or model assets without documented permission.
- Build ALPHA-owned workflows and UX; upstream projects are engines/references, not the product architecture.
