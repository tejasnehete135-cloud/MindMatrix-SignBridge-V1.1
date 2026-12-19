# Website developer guide

## Start

Install `requirements.txt` and run `python main.py`. For development, use `python -m backend.web --reload`. The frontend is served directly from `frontend/` without a build step.

## Layout

- `backend/web/` contains the FastAPI application and route adapters.
- `backend/config.py` contains shared application configuration. The root
  `config.py` module remains as a compatibility shim for existing scripts and
  integrations.
- `backend/db/` contains migrations and repositories.
- `backend/services/`, `backend/dataset/` and `backend/platform/` contain application services.
- `core/` contains shared landmark normalization and model loading.
- `frontend/js/tracker.js` handles MediaPipe and `recognition_smoother.js` stabilizes predictions.
- `backend/ml/training/` and `ml/` contain offline training tools.
- `resource_paths.py` provides root-relative resource paths for shared core
  code; `backend/infra/paths.py` adds application data and sample paths.

Install `requirements-dev.txt` for Python tests. Browser modules can be tested with Node's built-in test runner.

See [README](../README.md) for deployment and [training setup](../SETUP_RUN.md) for the separate ML environment.
