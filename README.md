# ALPHA — Audio, Voice & Studio Platform

ALPHA is an independent, Hebrew-first audio production platform for speech, dubbing, recording, audio processing, music workflows, radio, podcasts and studio operations. It connects to NEXUS only through a versioned HTTP API.

## Repository status

- src/alpha_engine: existing FastAPI service and OpenAI audio adapter.
- ui/: new React + TypeScript + Vite RTL application shell.
- docs/REPOSITORY_LANDSCAPE.md: 30-repository research map and adoption guidance.
- docs/ALPHA_NEXT_LEVEL.md: product vision, architecture and phased delivery plan.

The new UI is an initial foundation, not a claim that every workspace is already operational. It reads live health and capability data from the local API; modules without implemented engines are clearly marked as in development.

## Run the API (Windows PowerShell)

Requires Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
# Add OPENAI_API_KEY to .env only if using the cloud provider.
uvicorn alpha_engine.main:app --reload --host 127.0.0.1 --port 8101
```

## Run the UI

Requires Node.js 20+.

```powershell
cd ui
npm install
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies the dashboard API requests to the local service at 127.0.0.1:8101.

## API

- GET /health — service health.
- GET /v1/capabilities — implemented and configured capabilities.
- POST /v1/audio/transcriptions — multipart audio upload.
- POST /v1/audio/speech — text-to-speech MP3 response.

## Tests

```powershell
pip install -e ".[dev]"
pytest
```

UI production build:

```powershell
cd ui
npm install
npm run build
```

## Architecture boundaries

- ALPHA remains independently deployable and local-first.
- Provider engines are isolated behind adapters; no UI or API contract should depend on one vendor.
- NEXUS must call ALPHA through the documented API; do not import ALPHA internals into NEXUS.
- Voice cloning/conversion requires documented authorization from the voice owner.
- Review code licenses, model-weight licenses, dataset terms and voice rights separately before adopting any research repository.
- Long-running audio jobs will move to persistent asynchronous workers with progress, cancellation, retries and audit history.

## Research

See the 30-repository research map and next-level blueprint in the docs folder.


### Operations management API

The local-first operations registry is available under `/v1/operations`:
- `/departments`, `/staff`, `/studios`, `/equipment`, and `/bookings` support list, create, update (PATCH), and delete.
- Booking timestamps must be ISO 8601 values with an explicit timezone; values are normalized to UTC.
- A studio cannot receive overlapping non-cancelled bookings. Adjacent sessions are allowed.
- Set `ALPHA_DATABASE_PATH` to choose the SQLite database file (default: `data/alpha.db`).

This registry is a local development foundation. Before exposing ALPHA beyond loopback or connecting remote clients, add authentication, authorization, rate limiting, audit logging, and deployment hardening.
