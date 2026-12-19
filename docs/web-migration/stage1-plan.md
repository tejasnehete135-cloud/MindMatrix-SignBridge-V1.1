# Stage 1 — Web API, database portability, and authentication

## Status

This is the implementation plan written after repository inspection and before
Stage 1 code changes. The desktop bridge remains the compatibility contract;
the browser-facing API will adapt existing services and return the same
`{"ok": true, "data": ...}` / `{"ok": false, "error": ...}` envelopes where
the bridge uses them. `getAppInfo` is the existing raw metadata exception.
HTTP status codes are added without changing service results, except that
web registration errors use non-identifying messages.

## Repository findings

- **Application and bridge:** PySide6 owns the desktop window and exposes 54
  `DesktopBridge` slots. `frontend/js/bridge.js` is the desktop QWebChannel
  client. `backend/local_server.py` serves only static frontend assets and is
  not an API server.
- **Services:** `AuthApi`, `ProfileApi`, `SentenceApi`, `RecognitionApi`,
  `RecorderApi`, `PlatformService`, and `DatasetService` provide the current
  business logic. `backend/db/repositories/` contains repositories for users,
  settings, phrases, datasets, model registry, and platform data. Model
  activation is currently implemented in `DesktopBridge`; it must be moved
  behind a shared service so the desktop and web adapters do not duplicate it.
- **Authentication:** passwords use `argon2-cffi`'s `PasswordHasher`;
  current hashes are verified by `verify_password`. `needs_rehash` exists,
  but no rehash-on-login flow currently exists. `AuthApi` keeps login failure
  counts in a process-local, lock-protected `LoginRateLimiter` (five failures
  per email, five-minute lockout). Registration checks for duplicates and
  returns `EMAIL_EXISTS`. `SessionStore` is a single in-memory current-session
  holder for the desktop process; it has no expiry, server-side persistence,
  cookie, rotation, or CSRF support. The web adapter must not share one
  `SessionStore` across requests.
- **Ownership:** profile, settings, phrases, preferences, history, practice,
  and feedback operations derive the user from the supplied session and
  repositories scope those records by user ID. Dataset operations require an
  admin role and operate on a shared dataset catalog (the current schema has
  no dataset owner). Model registry records and the active-model pointer are
  global, not user-owned.
- **Recognition and desktop-only work:** the existing recognizer validates and
  normalizes 63 values (21 xyz landmarks) and uses the existing ONNX predictor.
  Camera access, MediaPipe lifecycle, Windows TTS, and recorder CSV files are
  desktop/local-process features. No web route will start or own a camera or
  run the local recognition loop. Those operations return `501` and are
  deferred to the browser client/camera work in Stage 3. Dataset sample
  submission remains a data API, not a camera API.
- **LM Studio:** `SentenceApi` uses the existing `LLMClient`, local-only URL
  validation, existing prompt, timeout, and rules fallback. The web endpoint
  calls this service without changing its prompt or configuration behavior.
- **Database:** `Database` is currently SQLite-only. SQLite connections use
  a five-second timeout, WAL, `busy_timeout=5000`, foreign keys, and
  `check_same_thread=False`; repositories open/close a connection per
  operation. Six migration files are present: 001, 002, 004, 005, 006, and
  007 (003 is absent from the repository; the version table is not contiguous).
  Existing migration files remain unchanged.

## DesktopBridge endpoint map

All paths below are under `/api`. “Envelope” means the current bridge
`ok/data` or `ok/error` object. `User` means an authenticated session;
`Admin` means a non-guest admin session. User IDs are always resolved from the
server-side session, never from request data.

| DesktopBridge method | HTTP endpoint | Request schema | Response schema | Auth | Owning service |
|---|---|---|---|---|---|
| `getAppInfo` | `GET /app-info` | none | Existing raw `{name, origin, platform}` metadata | Public | Web app configuration |
| `openExternalUrl` | `POST /system/open-external-url` | `{url: string}` | `501` error envelope; opening an OS browser is not a server action | Public + CSRF | Not ported; desktop OS integration |
| `registerUser` | `POST /auth/register` | `{name, email, password}` | Envelope; success `data: {userId, role, session}` and session cookie | Public + CSRF | `AuthApi` |
| `loginUser` | `POST /auth/login` | `{email, password}` | Envelope; success `data: {userId, role, session}` and rotated session cookie | Public + CSRF | `AuthApi` |
| `continueAsGuest` | `POST /auth/guest` | none | Envelope; `{userId, role, isGuest, session}` and guest cookie | Public + CSRF | Web guest-session adapter using `users_repo.create_guest` |
| `logout` | `POST /auth/logout` | none | Envelope; `{loggedOut: true}`; invalidates cookie session | Session optional + CSRF | Web session manager / `AuthApi` |
| `getProfile` | `GET /profile` | none | Envelope; own profile and accessibility flags | User | `ProfileApi` |
| `saveProfile` | `PUT /profile` | `{communicationNeeds?, communicationNotes?, preferredLanguages?, onboardingStep?}` | Envelope; updated own profile | User + CSRF | `ProfileApi` |
| `deleteMyData` | `DELETE /profile/data` | `{confirm: boolean, password?: string}` | Envelope; `{deleted: true}`; invalidates session | User + CSRF | `AuthApi` |
| `getSettings` | `GET /settings` | none | Envelope; own settings object | User | `ProfileApi` |
| `saveSettings` | `PUT /settings` | `{values: object}` | Envelope; updated own settings object | User + CSRF | `ProfileApi` |
| `buildSentence` | `POST /sentence/build` | `{words: string[], options?: {language?, useLlm?}}` | Envelope; `{text, source, fallback_reason?}` | User + CSRF | `SentenceApi` |
| `getLlmStatus` | `GET /sentence/llm-status` | none (`request_id` is desktop transport only) | Envelope; `{enabled, reachable, model_name?}` | User | `SentenceApi` |
| `getPhrases` | `GET /phrases?language=` | optional supported language | Envelope; `{language, defaults, custom}` | User | `SentenceApi` |
| `addPhrase` | `POST /phrases` | `{text, language}` | Envelope; created phrase | User + CSRF | `SentenceApi` |
| `deletePhrase` | `DELETE /phrases/{phrase_id}` | positive integer path ID | Envelope; `{deleted: boolean}` | User + CSRF | `SentenceApi` |
| `speak` | `POST /speech/speak` | `{text, language, rate}` | `501` error envelope; Windows TTS moves to browser Stage 3 | User + CSRF | Not ported; Windows `TTSService` |
| `classifyLandmarks` | `POST /recognition/classify` | `{landmarks: number[63], handedness: Left\|Right}` | `501` error envelope; Python prediction/local loop moves to browser Stage 3 | User + CSRF | Not ported; `RecognitionApi` |
| `getModelStatus` | `GET /recognition/model-status` | none | Envelope; existing predictor status | User | `RecognitionApi` |
| `resetRecognition` | `POST /recognition/reset` | none | `501` error envelope; recognition state remains in the browser in Stage 3 | User + CSRF | Not ported; `RecognitionApi` |
| `getPlatformPreferences` | `GET /preferences` | none | Envelope; own preferences | User | `PlatformService` |
| `savePlatformPreferences` | `PUT /preferences` | `{values: object}` | Envelope; updated own preferences | User + CSRF | `PlatformService` |
| `saveRecognitionHistory` | `POST /history` | `{recognized_signs: string[], compiled_sentence, started_at, ended_at}` | Envelope; `{saved, sessionId?}` | User + CSRF | `PlatformService` |
| `listRecognitionHistory` | `GET /history?limit=` | optional integer limit | Envelope; `{sessions: [...]}` for current user only | User | `PlatformService` |
| `deleteRecognitionHistory` | `DELETE /history/{session_id}` | positive integer path ID | Envelope; `{deleted: boolean}` for current user only | User + CSRF | `PlatformService` |
| `exportRecognitionHistory` | `GET /history/export?format=` | `format` in `json\|csv\|txt` | Envelope; `{format, content, sessionCount}` for current user only | User | `PlatformService` |
| `listPracticePrompts` | `GET /practice` | none | Envelope; `{prompts, attempts}` with attempts scoped to current user | User | `PlatformService` |
| `savePracticeAttempt` | `POST /practice/attempts` | `{prompt_label, recognized_label?, confidence?}` | Envelope; `{attemptId, result}` for current user | User + CSRF | `PlatformService` |
| `getPlatformDiagnostics` | `GET /diagnostics` | optional camera status accepted for bridge compatibility; web result is `unknown` because camera is browser-owned | Envelope; model, ONNX availability, migration version, LM Studio, camera=`unknown` | User | `PlatformService` |
| `saveFeedbackNote` | `POST /feedback` | `{note}` | Envelope; `{feedbackId}` for current user | User + CSRF | `PlatformService` |
| `listDatasets` | `GET /datasets` | none | Envelope; `{datasets}` | Admin | `DatasetService` |
| `createDataset` | `POST /datasets` | `{identifier, name, description?}` | Envelope; created dataset | Admin + CSRF | `DatasetService` |
| `updateDataset` | `PATCH /datasets/{dataset_id}` | `{name?, description?, status?}` | Envelope; updated dataset | Admin + CSRF | `DatasetService` |
| `getDataset` | `GET /datasets/{dataset_id}` | positive integer path ID | Envelope; dataset, categories, quality, exports | Admin | `DatasetService` |
| `listDatasetCategories` | `GET /datasets/{dataset_id}/categories` | positive integer path ID | Envelope; `{categories}` | Admin | `DatasetService` |
| `createDatasetCategory` | `POST /datasets/{dataset_id}/categories` | `{identifier, label, description?}` | Envelope; created category | Admin + CSRF | `DatasetService` |
| `updateDatasetCategory` | `PATCH /dataset-categories/{category_id}` | `{label?, description?, status?}` | Envelope; updated category | Admin + CSRF | `DatasetService` |
| `deleteDatasetCategory` | `DELETE /dataset-categories/{category_id}` | positive integer path ID | Envelope; `{deleted: true}` | Admin + CSRF | `DatasetService` |
| `startDatasetCollection` | `POST /datasets/{dataset_id}/collections` | `{category_id}` | Envelope; `{sessionId, sessionUuid, datasetId, categoryId}` | Admin + CSRF | `DatasetService` |
| `stopDatasetCollection` | `POST /datasets/{dataset_id}/collections/{session_uuid}/stop` | none | Envelope; `{stopped, sessionUuid}` | Admin + CSRF | `DatasetService` |
| `saveDatasetSample` | `POST /datasets/{dataset_id}/collections/{session_uuid}/samples` | `{category_id, handedness, features: number[63]}` | Envelope; sample and duplicate indicator | Admin + CSRF | `DatasetService` |
| `listDatasetSamples` | `GET /datasets/{dataset_id}/samples?status=&limit=` | optional status and limit | Envelope; `{samples}` | Admin | `DatasetService` |
| `reviewDatasetSample` | `PATCH /dataset-samples/{sample_id}/review` | `{action, category_id?, note?}` | Envelope; reviewed sample | Admin + CSRF | `DatasetService` |
| `getDatasetQuality` | `GET /datasets/{dataset_id}/quality` | positive integer path ID | Envelope; existing quality report | Admin | `DatasetService` |
| `exportDataset` | `POST /datasets/{dataset_id}/exports` | `{train_ratio, validation_ratio, test_ratio, seed}` | Envelope; export metadata; filesystem paths are redacted to a relative identifier | Admin + CSRF | `DatasetService` |
| `listDatasetExports` | `GET /datasets/{dataset_id}/exports` | positive integer path ID | Envelope; `{exports}` with filesystem paths redacted | Admin | `DatasetService` |
| `listModelVersions` | `GET /models` | none | Envelope; `{models}` with server filesystem paths redacted | User | Shared model-registry service |
| `getModelMetrics` | `GET /models/{model_version_id}/metrics` | positive integer path ID | Envelope; model metadata and metric rows, no filesystem paths | User | Shared model-registry service |
| `setActiveModel` | `PUT /models/active` | `{model_version_id}` | Envelope; `{activeModelVersionId, modelStatus}` | Admin + CSRF | Shared model-registry service |
| `startRecording` | `POST /recording/start` | `{label, person_id?}` | `501` error envelope; writes desktop-local CSV and depends on desktop recording state | Admin + CSRF | Not ported; `RecorderApi` |
| `saveSample` | `POST /recording/samples` | `{landmarks: number[63], handedness}` | `501` error envelope; depends on desktop-local recording state | Admin + CSRF | Not ported; `RecorderApi` |
| `stopRecording` | `POST /recording/stop` | none | `501` error envelope; desktop-local recording state | Admin + CSRF | Not ported; `RecorderApi` |
| `getRecordingStats` | `GET /recording/stats` | none | `501` error envelope; reads desktop-local CSV files | Admin | Not ported; `RecorderApi` |
| `deleteLastBatch` | `DELETE /recording/last-batch` | none | `501` error envelope; deletes a desktop-local CSV batch | Admin + CSRF | Not ported; `RecorderApi` |

## Desktop-only dependencies and disposition

| Dependency / behavior | Finding | Stage 1 disposition |
|---|---|---|
| PySide6, Qt WebChannel, desktop window | The current bridge is a `QObject` with Qt slots and signals. | Keep desktop code operational. Do not import Qt in the web app. Use independent FastAPI routers and shared service classes. |
| Camera and MediaPipe | Browser camera/landmarker lifecycle is in the existing frontend; Python recognition uses the ONNX predictor. | No server camera or MediaPipe route. Recognition and camera ownership move to browser work in Stage 3; affected bridge methods return 501. |
| Windows speech / `pyttsx3` | `SentenceApi.speak` queues local Windows speech. | No server-side TTS. Browser speech is deferred to Stage 3; endpoint returns 501. |
| Local CSV recorder and app-data paths | `Recorder` writes and deletes batches under `samples_dir`; dataset exports and model registry store filesystem paths. | Do not expose absolute paths in web responses. Recorder routes return 501. Dataset/model metadata responses redact paths; web export downloads are a later client-delivery concern. |
| LM Studio | Existing HTTP client permits loopback URLs only and falls back to deterministic rules. | Reuse `SentenceApi`; preserve prompt, timeout, local URL validation, and fallback. No cloud API or camera frames go to the LLM. |
| SQLite | Repositories use `?` placeholders, SQLite rows, `lastrowid`, `BEGIN IMMEDIATE`, `COLLATE NOCASE`; migrations contain `AUTOINCREMENT` and `INSERT OR IGNORE`. | Add a dialect-aware database connection/migration adapter. Preserve migration source files and existing SQLite defaults/semantics. |

## Planned implementation files

**New:** `backend/web/` app/config/session/security/schema/response modules and
domain routers; `backend/services/model_registry.py` for shared activation
logic; `backend/db/postgres.py` for PostgreSQL connection/row compatibility;
`backend/db/migrations/008_web_sessions.sql`; `scripts/import_desktop_db.py`;
`requirements-web.txt`; `.env.example`; `docs/web-migration/endpoint-map.md`;
focused `tests/web/` auth, API, isolation, migration, portability, and importer
tests.

**Modify:** `backend/db/database.py` to select SQLite or PostgreSQL from
`DATABASE_URL`, retain the explicit SQLite-path constructor used by desktop
tests, and apply dialect-aware migrations; `backend/bridge/desktop_bridge.py`
only to delegate model registry operations to the new shared service;
`README.md` to document the web run commands. No frontend or existing
migration changes are planned.

## Migration order and portability risks

1. Keep migrations 001, 002, 004, 005, 006, and 007 unchanged and execute them
   in numeric order. Their applied versions remain recorded in
   `schema_version`; the missing 003 is not synthesized.
2. Add migration 008 only for server-side web sessions (hashed opaque token,
   user foreign key, guest flag, creation/expiry timestamps). Session tokens
   are not imported from a desktop DB.
3. Use a DB-URL-selected connection layer. SQLite remains the default and keeps
   foreign keys enabled on each connection, busy timeout, WAL, and per-operation
   connection handling. PostgreSQL uses pooled connections, transactions,
   statement placeholders/rows compatible with repositories, and a migration
   dialect adapter.
4. PostgreSQL SQL differences requiring adapter coverage: integer
   `AUTOINCREMENT`/identity, `COLLATE NOCASE`/case-insensitive unique keys,
   `INSERT OR IGNORE`, SQLite `executescript`/PRAGMA statements, positional
   `?` parameters, `lastrowid`, and `BEGIN IMMEDIATE`. PostgreSQL uses
   `RETURNING id`, lower-case unique indexes for the SQLite NOCASE constraints,
   `ON CONFLICT DO NOTHING`, split migration statements, and normal transaction
   locking. Repository SQL not expressible through this adapter must be
   reported rather than silently altered.
5. Import desktop SQLite data read-only from the source, into a migrated target
   using FK dependency order and preserved row IDs. Dry-run reports candidate
   counts without data inserts. Real import uses one transaction and
   conflict-safe inserts; rerunning is idempotent. Report imported, unchanged,
   and conflicting rows per table. Local path-valued metadata remains a
   portability limitation if its referenced export/model artifacts are not
   present on the web host.
6. Add API tests with isolated temporary SQLite DBs, cookie/session/CSRF
   coverage, two-user ownership checks, bridge-envelope comparisons, import
   dry-run/real/idempotent checks, and existing full desktop regression suite.
   Run PostgreSQL tests only if a local/CI PostgreSQL service is available;
   otherwise mark them explicitly not tested.

## Configuration and security design

Use environment configuration (`PUBLIC_BASE_URL`, `ALLOWED_ORIGINS`,
`COOKIE_SECURE`, `DATABASE_URL`, `SECRET_KEY`, `SESSION_TTL`, `LOG_LEVEL`, plus
an explicit `APP_ENV` for development-vs-production secret validation).
Development may use an ephemeral secret; non-development startup fails fast
without `SECRET_KEY`. Cookies are HttpOnly, SameSite=Lax and Secure according
to `COOKIE_SECURE` (false by default for localhost). Web sessions are stored
server-side, expire, rotate on login/registration, and are invalidated on
logout. A same-origin double-submit CSRF token is fetched from `GET /api/csrf`
and sent as `X-CSRF-Token` for state-changing requests.

Apply authorization at route dependencies and resolve all user IDs from the
session. Use the existing service/repository scoping for user data. Login and
registration have bounded in-process throttling; login also retains the
existing service limiter. Auth errors use generic messages. Enforce a request
body limit, security headers, a same-origin CSP compatible with the existing
inline scripts and WASM assets, and structured request logging that excludes
request bodies, cookies, passwords, tokens, landmarks, and personal fields.

The app factory mounts the API and health under `/api`, exposes OpenAPI docs at
`/api/docs` only in development, serves the existing frontend from the same
origin, and provides `python -m backend.web --reload` (development) and
`python -m backend.web` (production-style, no reload) commands. The existing
frontend remains QWebChannel-based until Stage 2; static serving does not make
its login flow web-compatible by itself.

## Implementation and validation results

Stage 1 has been implemented. The final bridge-method map is in
[`endpoint-map.md`](endpoint-map.md). The web routers expose all 54 bridge
methods under `/api`; camera/recognition-loop, Windows TTS, external OS URL
opening, and desktop-local recorder operations remain explicit `501`
responses. The web app also adds `/api/health`, `/api/csrf`, and development
OpenAPI docs. The desktop bridge remains available and its existing
QWebChannel client has not been replaced.

The implementation added the FastAPI app and domain routers, environment
configuration, cookie sessions and CSRF/rate-limit/security middleware,
PostgreSQL connection compatibility, the read-only-source desktop DB importer,
and shared model-registry service logic. Migration `008_web_sessions.sql`
adds only web-session storage; migrations `001`, `002`, and `004`–`007` were
not edited. `requirements-web.txt`, `.env.example`, README run instructions,
the final endpoint map, and `tests/web/` were added.

Validation actually performed:

| Check | Result |
|---|---|
| Full pytest suite (`pytest -q -rs`) | **191 passed, 3 skipped**, 1 dependency deprecation warning. The skips are the two scikit-learn-dependent tests (`sklearn` is not installed) and the PyTorch training-platform test (`torch` is not installed). |
| Intermediate full-suite rerun | One guest-flow test failed once; its focused rerun passed (2 passed), and the subsequent full-suite run passed. No test or product code was changed for this intermittent result. |
| Web test coverage (`pytest --cov=backend.web tests/web`) | **28 passed; 92% total coverage** for `backend.web` (807 statements, 61 missed). |
| Ruff | `ruff check .` passed; `ruff format --check .` passed (157 files already formatted). |
| Dependency consistency | `pip check` reported no broken requirements. |
| Live documented server command | `python -m backend.web` started successfully; `GET /api/health` returned 200 with database `ok` and migration version 8; `GET /api/docs` returned 200 in development mode. |
| PostgreSQL | **Not tested against a live server**; no PostgreSQL service was available at `localhost:5432`. Dialect adapter unit tests ran as part of the suite, but do not establish live migration or concurrency compatibility. |

SQLite is the only database backend verified end-to-end. The PostgreSQL dialect
adapter and all translated SQL still require validation against a live
PostgreSQL instance before PostgreSQL can be considered supported for release.
No real ISL model, hardware camera, or model metrics were produced or tested in
this stage. The web API and same-origin static hosting are runnable, but the
current frontend still depends on QWebChannel; browser client replacement is
out of scope for Stage 1 and remains for Stage 2.
