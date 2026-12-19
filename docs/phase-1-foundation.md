# Phase 1 — Repository analysis and foundation

## Scope

Inventory of the current website, its dependencies and the twelve-phase roadmap. This phase records the existing implementation and a targeted functional baseline. No application behavior was changed.

## Current structure

| Area | Location | Current role |
| --- | --- | --- |
| Entry points | `main.py`, `backend/web/__main__.py`, `boot.bat` | Start the website |
| Website | `frontend/` | HTML pages, CSS, JavaScript modules and bundled MediaPipe assets |
| API | `backend/web/` | FastAPI application and route adapters |
| Accounts | `backend/auth/`, `backend/web/routers/auth.py` | Account and session functionality |
| Persistence | `backend/db/` | Database adapters, migrations and repositories |
| Recognition | `core/`, `backend/services/predictor.py`, `frontend/js/tracker.js` | Landmark processing and ONNX inference |
| Workspace | `backend/services/sentence_rules.py`, `frontend/sign-to-text.html` | Sentence composition, phrases and speech |
| Datasets | `backend/dataset/` | Collection, review, quality reports and export |
| Training | `backend/ml/training/`, `ml/` | Offline training, evaluation and ONNX export |
| Platform | `backend/platform/`, `frontend/platform.html` | Preferences, history, practice and feedback |
| Deployment | `Dockerfile`, `compose.yaml`, `deploy/` | Local container deployment |
| Tests | `tests/` | Python and JavaScript tests |

The account and session modules are present. Their security properties were not assessed in this inventory.

## Dependencies and runtime

- Python 3.11 is the documented development environment.
- `requirements.txt` includes `requirements-web.txt` for FastAPI, Uvicorn, database support, NumPy and ONNX Runtime.
- `requirements-dev.txt` adds pytest, Ruff and coverage tooling.
- `ml/requirements-ml.txt` provides the separate offline training dependencies.
- The frontend uses native browser modules and locally bundled MediaPipe assets.
- SQLite is the default local database. Compose defines PostgreSQL and a web proxy.

Start with `boot.bat` on Windows or `python main.py` in a prepared environment. The documented local URL is http://localhost:8000.

## Roadmap baseline

| Phase | Current state |
| --- | --- |
| 1. Foundation | Inventory and targeted baseline recorded here; Git branch unavailable in this workspace |
| 2. Design system | Existing CSS tokens and components; consolidation remains to be assessed |
| 3. Dashboard | Existing dashboard, navigation and profile UI |
| 4. Camera | Browser preview, selection and controls implemented; physical device verification pending |
| 5. Recognition | Prediction display, confidence and smoothing implemented; requires a trained model |
| 6. Sentence builder | Rule-based composition, optional LLM assistance and browser speech present |
| 7. Backend | FastAPI and HTTP endpoints present; WebSocket implementation has not been established |
| 8. MediaPipe | One-hand landmark extraction present; body and face tracking remain to be developed |
| 9. Dataset | Landmark collection, review and export present; video recording is not included |
| 10. ML | Static training and ONNX tooling present; dynamic recognition and validated real-world metrics remain outstanding |
| 11. Platform | Preferences, practice, history and feedback present; dictionary and full two-way communication remain to be assessed |
| 12. Integration | Targeted automated checks pass; device, deployment and full integration verification remain outstanding |

## Verification

The targeted Python baseline passed 61 tests covering core features, prediction helpers, sentence rules, routes, configuration, dashboard rendering, web entry, recognition and dataset workflows. One dependency deprecation warning was reported.

The JavaScript recognition smoother passed 2 tests. Physical camera use, real model accuracy and PostgreSQL deployment were not verified.

## Version control

Git reported that this directory is not a repository. No development branch or baseline commit was created. The workspace configuration lists `.git` as read-only. Use an existing writable Git checkout to establish the development branch before further implementation.

## Next phase

Phase 2 can build on the existing design tokens, component styles and page layouts. Begin by inventorying shared visual patterns across the dashboard and onboarding pages.
