# ALPHA — Audio & Language Engine

ALPHA is an independent service for speech, audio, and language capabilities. It is designed to connect to NEXUS through a versioned HTTP API while remaining deployable on its own.

## Current implementation

- FastAPI service with health and capability endpoints.
- Speech-to-text transcription through the OpenAI Audio API.
- Text-to-speech generation through the OpenAI Audio API.
- Explicit configuration through environment variables.
- No API keys are stored in source code or returned by the API.
- Clear `503 provider_not_configured` responses when credentials are missing.

## Run locally

Requires Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
# Add OPENAI_API_KEY to .env
uvicorn alpha_engine.main:app --reload --host 127.0.0.1 --port 8101
```

Linux/macOS activation: `source .venv/bin/activate`.

## API

- `GET /health` — process health.
- `GET /v1/capabilities` — implemented and configured capabilities.
- `POST /v1/audio/transcriptions` — multipart audio upload; returns transcript JSON.
- `POST /v1/audio/speech` — JSON text input; returns generated audio as MP3.

Interactive API docs are available at `/docs` when running locally.

## Configuration

See `.env.example`. Keep real credentials in an untracked local `.env` or a secret manager. Never commit real API keys.

## Architecture

`alpha_engine/main.py` contains the HTTP boundary. `alpha_engine/config.py` reads configuration. `alpha_engine/providers/openai_audio.py` isolates the external provider integration. Provider calls are made only when the relevant endpoint is invoked.

## Tests

```powershell
pip install -e ".[dev]"
pytest
```

The automated tests cover service health, capability reporting, and the missing-credential behavior. Live transcription and speech generation require a valid provider key and are not simulated by the test suite.

## NEXUS integration

NEXUS should treat ALPHA as an independent service and connect through its versioned API. Do not import ALPHA internals into NEXUS. Future adapters can add local speech models, Gemini, and other audio providers without changing the public API.
