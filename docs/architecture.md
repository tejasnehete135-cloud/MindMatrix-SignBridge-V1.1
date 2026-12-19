# Website architecture

## Runtime

`main.py` starts the FastAPI application in `backend/web/app.py`. Uvicorn serves the HTML, CSS, JavaScript and API from the same origin. The website can also run with `python -m backend.web --reload` during development.

## Communication workflow

The browser requests camera access on user action. The bundled MediaPipe tracker can track and draw up to two hands, with 21 landmarks and three coordinates per hand. The current recognition API accepts one hand, so only the primary detected hand is sent as 63 values when recognition is enabled. The predictor normalizes those coordinates and runs the active ONNX model. Browser-side smoothing combines successive predictions before adding a sign to the workspace. Two-hand tracking does not imply two-hand sign recognition.

The sentence service uses language rules and optional local LLM assistance. Browser speech synthesis reads the resulting text. No camera frames are transmitted by this workflow.

## Data and training

The database stores accounts, preferences, phrases, dataset records, model metadata and optional history. SQLite is the default for local development. The Compose configuration also provides PostgreSQL. Dataset exports and logs use the directory configured by `SIGNBRIDGE_DATA_DIR`, or `data/` by default.

Administrators collect and review landmark samples in the website. Approved exports can be processed in a separate ML environment. The application loads ONNX for inference and does not require PyTorch at runtime.
