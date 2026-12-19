# MindMatrix SignBridge

A browser-based Indian Sign Language communication prototype. The website provides account onboarding, accessibility preferences, a sentence and speech workspace, hand tracking, dataset management, and an ONNX recognition service.

## Run locally

Use Python 3.11.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python main.py
```

On macOS or Linux, create and activate a virtual environment with `python3.11 -m venv .venv` and `source .venv/bin/activate`. Copy `.env.example` to `.env` if needed. Open http://localhost:8000.

For development with automatic reload, run `python -m backend.web --reload` or use `dev.cmd` on Windows and `./dev` on macOS/Linux. API documentation is available at /api/docs in development.

## Website features

- Register, sign in, or continue as a guest.
- Choose accessibility and language preferences.
- Compose sentences, manage phrases, and use browser speech synthesis in English, Hindi, or Marathi.
- Start the camera explicitly to track up to two hands and preview their landmarks locally.
- Enable landmark sending in Settings and start recognition when a model is loaded. The current classifier accepts one hand, so only the primary detected hand is sent as landmark coordinates to the API.
- Administrators can open Record mode to collect, review, and export datasets and manage model versions.

Browser camera access requires a supported browser and a secure context such as localhost or HTTPS. Speech voices depend on the browser and operating system.

## Recognition model

No trained model is included. The website reports the missing model and leaves recognition unavailable until a valid ONNX model is installed. The expected input is a float32 vector of 63 hand landmark coordinates and the output has 10 class scores. See [ml/README.md](ml/README.md) and [SETUP_RUN.md](SETUP_RUN.md) for offline training and export.

## Deployment

`docker compose up --build` starts the web proxy, API, and PostgreSQL services. Open http://localhost:8000. Local development defaults to SQLite at `data/signbridge-web.db`. Set `DATABASE_URL` to select another database. Set `SIGNBRIDGE_DATA_DIR` to choose the directory for generated dataset exports and logs. Keep persistent storage for both database and generated files when deploying.

The Compose setup is intended for local development. Review the environment settings in `.env.example` for your hosting environment. PostgreSQL deployment and physical camera behavior require verification on the target host.

## Project layout

| Path | Purpose |
| --- | --- |
| `main.py`, `backend/web/` | Website entry point and FastAPI application |
| `frontend/` | HTML, CSS, JavaScript and bundled MediaPipe assets |
| `backend/` | Application services, persistence and dataset management |
| `core/` | Shared landmark normalization, labels and model loading |
| `ml/`, `backend/ml/training/` | Offline training, evaluation and export |
| `models/` | Model labels and metadata |
| `tests/` | Automated tests |
| `docs/` | Architecture and historical development notes |
| `RTHand TACK/hand_tracking_system/` | Standalone Python/OpenCV reference app; the website uses its own browser camera stack |

The desktop shell, Qt bridge and Windows executable packaging have been removed.

## Tests

Install development dependencies with `python -m pip install -r requirements-dev.txt`. Run `python -m pytest tests --ignore=tests/ml -q`, `python -m ruff check .`, and `node --test tests/frontend/*.test.mjs`. ML training tests are separate and are not part of routine CI.

Local environments, credentials, databases, model binaries, and the RTHand TACK raw image archives are excluded from Git. Keep `.env.example` as the configuration template; never commit `.env` or local user databases.
