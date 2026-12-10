# ALPHA — Local-First Audio & Voice Engine

ALPHA is an independent audio platform and Hebrew-first voice engine. It connects to NEXUS through a versioned HTTP API while remaining deployable on its own.

## Current implementation

- FastAPI service with health and capability endpoints.
- Local-first Hebrew text-to-speech through a separately hosted BlueTTS/BlueV3 ONNX runtime.
- Voice catalog discovery through the local TTS runtime.
- Local voice-over finishing endpoint using FFmpeg high-pass/low-pass filtering, gentle compression and loudness normalization.
- Hebrew is the default language; voice, speed and output format are configurable.
- The API process does not load GPU models. It calls the local inference server.
- No automatic cloud fallback when the local TTS runtime is unavailable.
- Audio transcription remains an optional external adapter and is not part of the local TTS path.
- Voice cloning, emotion control and voice conversion are not yet exposed as production capabilities.

## Run the ALPHA API

Requires Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
uvicorn alpha_engine.main:app --reload --host 127.0.0.1 --port 8101
```

## Install and run the local Hebrew voice runtime (Windows)

Install Git, Python 3.12 and uv first. Then from the repository root:

```powershell
.\scripts\Install-AlphaLocalVoice.ps1
```

Start the local speech server in a separate terminal:

```powershell
.\scripts\Start-AlphaLocalVoice.ps1
```

The local speech server listens on 127.0.0.1:8200 by default. ALPHA reads this address from ALPHA_LOCAL_TTS_BASE_URL. Model weights are downloaded separately and are not committed to Git.

## API

- `GET /health` — process health.
- `GET /v1/capabilities` — configured and planned capabilities.
- `GET /v1/audio/voices` — local voice catalog.
- `POST /v1/audio/speech` — local speech synthesis. JSON fields: text, voice, language, speed, response_format.
- `POST /v1/audio/voiceover/master` — creates a non-destructive 48 kHz mono PCM voice-over master from an uploaded audio file.
- `POST /v1/audio/transcriptions` — optional external transcription adapter.

Default speech settings: Hebrew, voice `noa`, speed 1.0 and WAV output. WAV is the preferred working format for editing. MP3, Opus and FLAC depend on the local runtime's installed encoders.

Interactive API docs are available at `/docs` outside production.

## Configuration

See `.env.example`. The default TTS provider is `blue_tts_local`. If the local service is down, the speech endpoint returns a clear 503 error; it never switches to a cloud provider automatically.

Keep real credentials in an untracked local `.env` or a secret manager. Never commit API keys.

## Voice quality and roadmap

The first engine is BlueTTS/BlueV3 ONNX, selected for Hebrew support, local execution, voice catalog and reference-voice capability. The current integration provides stock-voice synthesis and catalog discovery. Advanced emotion controls, designed voices and consent-managed voice cloning are staged follow-up work; the API does not claim those features are already available.

Before commercial distribution, review the model bundle's complete license inventory and attribution obligations, including third-party components and voice data. Do not assume that the code license alone covers every weight or voice.

See `docs/VOICE-ENGINE-PHASE-1.md` and `docs/ARCHITECTURE-AND-ROADMAP.md` for implementation and system plans.

## Tests

```powershell
pip install -e ".[dev]"
pytest
```

Tests cover health, capability reporting, upload validation, local TTS routing, voice catalog behavior and the no-cloud-fallback guarantee. Live speech quality must additionally be checked by listening to generated Hebrew samples.

## NEXUS integration

NEXUS treats ALPHA as an independent service and connects through its versioned API. Do not import ALPHA internals into NEXUS.
