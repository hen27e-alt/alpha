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
# For local Whisper: run `scripts/install-whisper-model.ps1`, install `pip install -e ".[local-audio]"`, and set ALPHA_TRANSCRIPTION_PROVIDER=local.
# For local Piper: pip install -e ".[piper]", install/download a voice model,
# then set ALPHA_SPEECH_PROVIDER=piper and ALPHA_PIPER_MODEL to its .onnx file.
uvicorn alpha_engine.main:app --reload --host 127.0.0.1 --port 8101
```

## Run the UI

Requires Node.js 20+. In development, Vite proxies health, authentication and versioned API paths to the backend. In a production Docker image, the React app is built during image creation and served by FastAPI at the service root on the same origin as the API.

```powershell
cd ui
npm install
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies dashboard and API requests to the local service at 127.0.0.1:8101. For a production container, build the image with `docker build -t alpha-studio .` and open the service root on port 8101. The image builds and packages the React interface; it does not copy local `.env` files, model weights, or user media into the image.

## API security

- `/health` remains public for process monitoring.
- Every `/v1/*` API route (speech, transcription, assets, operations and recording) requires `Authorization: Bearer <ALPHA_API_TOKEN>` when a token is configured.
- In `ALPHA_ENV=production`, a missing token fails closed with HTTP 503. Set a long random `ALPHA_API_TOKEN` in the deployment secret manager before exposing the service.
- Local development may leave the token empty. Do not expose an unauthenticated development instance to a public network.
- Audio transcription uploads default to a 25 MiB limit (`ALPHA_MAX_UPLOAD_BYTES`); media-library uploads have their own 100 MiB bounded streaming limit.

## API

- GET /health — service health.
- GET /v1/capabilities — implemented and configured capabilities.
- POST /v1/audio/transcriptions — multipart audio upload.
- POST /v1/audio/speech — text-to-speech MP3 (OpenAI) or WAV (Piper) response.\n- `/v1/assets` — local media asset library: upload, list, download and delete audio/video files (100 MB limit).
- /v1/operations — CRUD for departments, staff, studios, equipment, bookings, projects and tasks.
- `/v1/recording-sessions` — create/list/update/delete recording sessions, assign projects/studios/engineers, and manage ordered takes linked to media assets.\n- `/v1/jobs` — persistent production job queue with idempotent enqueue, atomic claiming, progress, retries, cancellation and result history. See `docs/PRODUCTION_JOBS.md` for the current worker-runtime boundary.
- The RTL UI includes live voice generation, audio transcription, a local media asset library, and operational management screens.

## Local speech engines

ALPHA never downloads model weights during an API request. Use the installer scripts when you explicitly want local models:

- **Hebrew transcription:** run `.\\scripts\\install-whisper-model.ps1` from PowerShell. It installs the optional Faster-Whisper dependency and downloads `Systran/faster-whisper-large-v3` into `models/whisper-large-v3`. Then set `ALPHA_TRANSCRIPTION_PROVIDER=local`, `ALPHA_LOCAL_WHISPER_MODEL=models/whisper-large-v3`, `ALPHA_LOCAL_WHISPER_DEVICE=cuda`, and `ALPHA_LOCAL_WHISPER_COMPUTE_TYPE=float16` in `.env`.
- **Hebrew speech:** run `.\\scripts\\install-hebrew-piper.ps1 -Voice noa` for the community female voice, or `.\\scripts\\install-hebrew-piper.ps1 -Voice saspeech` for the official male voice. Then run `pip install -e ".[piper]"` and set `ALPHA_SPEECH_PROVIDER=piper` and `ALPHA_PIPER_MODEL` to the downloaded ONNX path.
- The Hebrew Piper models are medium quality. The official Saspeech model is MIT licensed; the Noa community model is CC BY 4.0. Keep the model license and attribution with any redistribution. See `docs/HEBREW_VOICE_MODELS.md`.
- For a compatible NVIDIA CUDA setup, Faster-Whisper `large-v3` with `cuda` and `float16` is a quality-oriented starting point. If CUDA libraries are missing or memory is constrained, configure the runtime or use a smaller model/device.
- The API reports a local engine as ready only when its Python package and model path are present. To return to cloud mode, set the relevant provider variable to `openai` and configure `OPENAI_API_KEY`.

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

See the 30-repository research map, next-level blueprint, and verified Hebrew local voice models in the docs folder (`docs/HEBREW_VOICE_MODELS.md`).


### Operations management API

The local-first operations registry is available under `/v1/operations`:
- `/departments`, `/staff`, `/studios`, `/equipment`, `/bookings`, `/projects`, and `/tasks` support list, create, update (PATCH), and delete.
- Booking timestamps must be ISO 8601 values with an explicit timezone; values are normalized to UTC.
- A studio cannot receive overlapping non-cancelled bookings. Adjacent sessions are allowed.
- Set `ALPHA_DATABASE_PATH` to choose the SQLite database file (default: `data/alpha.db`).

The API now supports bearer-token protection across all versioned API routes. Before public or multi-user deployment, add user-level authorization/RBAC, rate limiting, audit logging, CORS allowlists, and backup/restore operations.
\n\n### Media asset library\n\n- Upload audio/video source files to `POST /v1/assets` using multipart field `file`; list with `GET /v1/assets`; download with `GET /v1/assets/{id}/download`; delete with `DELETE /v1/assets/{id}`.\n- Files are stored outside the database under `ALPHA_MEDIA_ROOT` (default `media/assets`); metadata and SHA-256 checksums are stored in SQLite.\n- Uploads are limited to 100 MB and accepted extensions are explicitly allowlisted. The API does not expose arbitrary filesystem paths.\n- The transcription workspace provides a UI to save selected source files into this library and manage stored assets.

### Recording sessions and takes

- Create and track recording sessions with optional project, studio and engineer assignments.
- Add ordered takes to a session, attach an existing library asset, record notes and approve a take.
- Session details return the full take list; deleting a session cascades to its takes. Deleting a media asset leaves the take record intact and clears its asset reference.
- The projects workspace includes the Hebrew RTL recording-session and take manager. API routes are under `/v1/recording-sessions`.\n