# ALPHA Voice Engine — Phase 1

## Goal
Deliver a working Hebrew-first local text-to-speech path before expanding into radio, podcasting or music production.

## First local engine
BlueTTS / BlueV3 ONNX is the initial Hebrew TTS adapter. Its current repository documents Hebrew pronunciation normalization, multilingual output, a local OpenAI-compatible HTTP server and reference-clip voice cloning. ALPHA integrates with that local HTTP server so model loading remains outside the FastAPI API process.

The current BlueTTS documentation explicitly says it does not provide reliable explicit emotion/style controls. ALPHA must not pretend those controls work. Emotion direction, advanced voice design and richer voice-to-voice workflows are subsequent engine capabilities and will be added behind the same provider contract after evaluation of suitable local models.

## Runtime topology
- ALPHA API: default port 8101.
- BlueTTS local inference server: loopback default port 8200.
- Default provider: blue_tts_local.
- Default language: Hebrew (he).
- Default stock voice: noa; supported stock voice IDs are resolved from the local engine catalog.
- Default output: WAV for lossless editing; MP3, Opus or FLAC may be requested when the local server supports them.
- No cloud fallback. An unavailable local runtime produces a clear 503 response.

## API
- POST /v1/audio/speech: local TTS; fields text, voice, language, speed, response_format.
- GET /v1/audio/voices: proxies the local engine's available voice catalog.
- GET /v1/capabilities: reports the configured TTS provider and local-first status.

## Voice-over sound finishing
The first sound-processing stage is a deterministic local FFmpeg chain exposed at POST /v1/audio/voiceover/master. It applies a gentle high-pass/low-pass cleanup, compression and EBU-style loudness normalization, then writes a new 48 kHz mono 24-bit PCM WAV master. The source upload is not overwritten. This is a consistent voice-over finishing preset, not a replacement for a full multitrack DAW, detailed EQ, de-essing, room correction or music mastering; those are later stages.

## Voice identity and consent
Stock voices are catalog entries. User voice profiles and voice cloning are not exposed as an unrestricted public endpoint in this phase. The next phase must add explicit owner consent, proof/attestation metadata, revocation, tenant isolation, encrypted reference audio, retention/deletion policy and audit events before enabling cloning in a multi-user product.

## Licensing gate
The upstream BlueTTS code is MIT, but the model bundle includes components and voice data with separate licenses, including OpenRAIL-M and CC BY obligations. Before commercial distribution, record and approve every component license, attribution requirement and use restriction. The software license alone is not sufficient clearance for the complete model bundle.

## Quality gates
- Israeli Hebrew pronunciation and natural prosody are evaluated with a fixed Hebrew test corpus.
- Preserve supplied niqqud exactly when present.
- Test numbers, dates, currency, acronyms, English phrases embedded in Hebrew, punctuation and long-form text.
- Listen to generated samples; automated tests alone cannot certify voice quality.
- Verify WAV output and optional compressed output.
- Verify local-offline behavior: no external speech request is made when local TTS is unavailable.

## Next phases
1. Voice profiles and consent-aware reference-voice workflow.
2. Emotion/style control and voice design using a separately evaluated local model.
3. Voice-to-voice conversion and dubbing.
4. Audio cleanup, mastering and sound-effects production.
