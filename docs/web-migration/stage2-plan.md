# Stage 2 — Web client, de-Qt, and UI reliability

## Pre-implementation baseline and decision

Stage 1 precondition verified before Stage 2 changes:

- `docs/web-migration/endpoint-map.md` exists and maps all 54 bridge methods.
- `pytest -q -rs`: **191 passed, 3 skipped, 1 warning**. Skips: two tests
  could not import `sklearn`; one could not import `torch`. Warning:
  Starlette/AnyIO `BlockingPortal` deprecation.
- `ruff check .` passed; `ruff format --check .` passed (157 files formatted).
- The documented `python -m backend.web` command started and
  `GET /api/health` returned 200 with database `ok`, migration version 8.
  Port 8000 is not expected to remain open after the smoke test.

No new frontend framework or build step is planned. Use native ES modules and
Node's built-in `node:test` for client tests. Playwright and axe-core are not
installed; the existing PySide6 QtWebEngine test capability will be used as a
real-browser equivalent for same-origin UI/API tests, plus a focused semantic
accessibility audit. The backend and desktop bridge remain unchanged.

## Frontend inventory

Inspected the frontend pages, stylesheets, modules, and local vendor assets:

| Area | Files |
|---|---|
| Pages | `login.html`, `register.html`, `disability.html`, `language.html`, `sign-to-text.html`, `platform.html`, `record-signs.html` |
| Styles | `accessibility.css`, `admin-workspace.css`, `assistant.css`, `branding.css`, `components.css`, `dashboard-polish.css`, `dashboard.css`, `design-tokens.css`, `language-picker.css`, `layout.css`, `login-picker.css`, `no-motion.css`, `platform.css`, `responsive.css`, `vibrant-theme.css` |
| JavaScript modules | `api.js`, `app.js`, `dom_updates.mjs`, `guard.js`, `request_state.js`, `routes.js`, `session.js`, `speech.js`, `tracker.js`; legacy `bridge.js` is in `frontend/legacy/` |
| Local assets | `cloud-assistant-cutout.png`, `cloud-assistant.png`, `cloud-assistant.svg`, `signbridge-logo.png`, `signbridge-mark.png` |
| Local vendor files | MediaPipe JS/WASM/model assets and version/readme files; Qt WebChannel JS and version file remain under `frontend/vendor/qwebchannel/` for desktop compatibility |

No Firebase references or remote font/CDN imports were found. Fonts are
system-font fallbacks in the checked-in CSS.

## Bridge API migration map

API client exports keep the bridge method name and argument list. Endpoints
are same-origin and prefixed by `/api`. The `call sites` column lists every
current UI/module importer; `none` means the bridge export is not currently
used by a page.

| Bridge/API client function | Endpoint or web behavior | Current UI call site(s) |
|---|---|---|
| `registerUser` | `POST /api/auth/register` | `register.html` |
| `loginUser` | `POST /api/auth/login` | `login.html` |
| `continueAsGuest` | `POST /api/auth/guest` | `login.html` |
| `logout` | `POST /api/auth/logout` | `disability.html`, `sign-to-text.html` |
| `getProfile` | `GET /api/profile` | `login.html`, `record-signs.html`, `sign-to-text.html`, `session.js` |
| `saveProfile` | `PUT /api/profile` | `disability.html`, `language.html` |
| `deleteMyData` | `DELETE /api/profile/data` | none |
| `getSettings` | `GET /api/settings` | `sign-to-text.html` |
| `saveSettings` | `PUT /api/settings` | `sign-to-text.html` |
| `classifyLandmarks` | `POST /api/recognition/classify` (Stage 1 returns 501; no Stage 3 implementation) | `sign-to-text.html` (call path will be disabled) |
| `getModelStatus` | `GET /api/recognition/model-status` | `sign-to-text.html` |
| `resetRecognition` | `POST /api/recognition/reset` (Stage 1 returns 501) | `sign-to-text.html` (call path will be disabled) |
| `listDatasets` | `GET /api/datasets` | `sign-to-text.html` |
| `createDataset` | `POST /api/datasets` | `sign-to-text.html` |
| `updateDataset` | `PATCH /api/datasets/{dataset_id}` | none |
| `getDataset` | `GET /api/datasets/{dataset_id}` | `sign-to-text.html` |
| `listDatasetCategories` | `GET /api/datasets/{dataset_id}/categories` | `sign-to-text.html` |
| `createDatasetCategory` | `POST /api/datasets/{dataset_id}/categories` | `sign-to-text.html` |
| `updateDatasetCategory` | `PATCH /api/dataset-categories/{category_id}` | none |
| `deleteDatasetCategory` | `DELETE /api/dataset-categories/{category_id}` | none |
| `startDatasetCollection` | `POST /api/datasets/{dataset_id}/collections` | `sign-to-text.html` (camera-driven collection will be disabled) |
| `stopDatasetCollection` | `POST /api/datasets/{dataset_id}/collections/{session_uuid}/stop` | `sign-to-text.html` (camera-driven collection will be disabled) |
| `saveDatasetSample` | `POST /api/datasets/{dataset_id}/collections/{session_uuid}/samples` | `sign-to-text.html` (camera-driven collection will be disabled) |
| `listDatasetSamples` | `GET /api/datasets/{dataset_id}/samples` | `sign-to-text.html` |
| `reviewDatasetSample` | `PATCH /api/dataset-samples/{sample_id}/review` | `sign-to-text.html` |
| `getDatasetQuality` | `GET /api/datasets/{dataset_id}/quality` | `sign-to-text.html` |
| `exportDataset` | `POST /api/datasets/{dataset_id}/exports` | `sign-to-text.html` |
| `listDatasetExports` | `GET /api/datasets/{dataset_id}/exports` | none |
| `listModelVersions` | `GET /api/models` | `sign-to-text.html` |
| `getModelMetrics` | `GET /api/models/{model_version_id}/metrics` | `sign-to-text.html` |
| `setActiveModel` | `PUT /api/models/active` | `sign-to-text.html` |
| `getPlatformPreferences` | `GET /api/preferences` | `platform.html`, `sign-to-text.html` |
| `savePlatformPreferences` | `PUT /api/preferences` | `platform.html` |
| `saveRecognitionHistory` | `POST /api/history` | `sign-to-text.html` |
| `listRecognitionHistory` | `GET /api/history` | `platform.html` |
| `deleteRecognitionHistory` | `DELETE /api/history/{session_id}` | `platform.html` |
| `exportRecognitionHistory` | `GET /api/history/export` | `platform.html` |
| `listPracticePrompts` | `GET /api/practice` | `platform.html` |
| `savePracticeAttempt` | `POST /api/practice/attempts` | `sign-to-text.html` (camera-driven practice will be disabled) |
| `getPlatformDiagnostics` | `GET /api/diagnostics` | `platform.html` |
| `saveFeedbackNote` | `POST /api/feedback` | `platform.html` |
| `buildSentence` | `POST /api/sentence/build` | `sign-to-text.html` |
| `getLlmStatus` | `GET /api/sentence/llm-status` | `sign-to-text.html` |
| `getPhrases` | `GET /api/phrases` | `sign-to-text.html` |
| `addPhrase` | `POST /api/phrases` | `sign-to-text.html` |
| `deletePhrase` | `DELETE /api/phrases/{phrase_id}` | `sign-to-text.html` |
| `speak` | `POST /api/speech/speak` (Stage 1 returns 501; use browser speech only) | `speech.js` (Windows fallback will be removed) |
| `startRecording` | `POST /api/recording/start` (Stage 1 returns 501) | `record-signs.html`, `sign-to-text.html` (camera-driven UI will be disabled) |
| `saveSample` | `POST /api/recording/samples` (Stage 1 returns 501) | `record-signs.html`, `sign-to-text.html` (camera-driven UI will be disabled) |
| `stopRecording` | `POST /api/recording/stop` (Stage 1 returns 501) | `record-signs.html`, `sign-to-text.html` (camera-driven UI will be disabled) |
| `getRecordingStats` | `GET /api/recording/stats` (Stage 1 returns 501) | `record-signs.html`, `sign-to-text.html` |
| `deleteLastBatch` | `DELETE /api/recording/last-batch` (Stage 1 returns 501) | `record-signs.html`, `sign-to-text.html` |
| `getAppInfo` | `GET /api/app-info` (raw metadata response) | none |
| `openExternalUrl` | Safe browser `window.open`; no API call (server endpoint remains 501 for desktop compatibility) | none |

`Bridge.ready()` is not carried into the web client. Async QWebChannel
request IDs/signals become ordinary promise-based fetch responses.

## Qt and desktop-only references

| Existing reference | Decision |
|---|---|
| QWebChannel script tags in active HTML pages | Removed; no active page loads `qwebchannel.js` or imports the legacy bridge. |
| `frontend/js/bridge.js`, `window.qt`, `QWebChannel`, `mindMatrixDesktop`, and `asyncCompleted` | Moved the bridge module to `frontend/legacy/bridge.js` for reference. It is not imported by any active page; active API calls use `frontend/js/api.js`. |
| Vendored `frontend/vendor/qwebchannel/` library/version metadata | Retained at its existing path for desktop compatibility. It is not loaded by the web pages. |
| `Bridge.ready()` desktop checks and desktop-only login text | Replace with API fetch and web session flow. |
| `record-signs.html` camera controls, MediaPipe import, local admin/camera strings | Keep the route but present a disabled Stage 3 notice; do not open the camera or send samples. |
| Dashboard camera/recognition, recording, and camera-driven dataset/practice controls | Disable and show an explicit “Browser camera arrives in Stage 3” state. Do not generate sample signs/confidence values. Preserve model status from the API. |
| `speech.js` Windows `speak` fallback | Remove; use browser SpeechSynthesis only and show a graceful unsupported/error state. |
| `openExternalUrl` native fallback | Keep URL validation and use browser-native `window.open` with `noopener`. |
| LocalStorage | Existing remember-email/theme/language values are not credentials; keep only those user-facing preferences. No session token, CSRF token, or auth state may be stored there. |
| MediaPipe tracker and assets | Leave unchanged and unused in Stage 2; browser camera/MediaPipe work remains Stage 3. |

## Timers, signals, and idle-dashboard analysis

No `setInterval` creation, `ResizeObserver`, or scroll handler was found in the
frontend. The one recurring `requestAnimationFrame` is the MediaPipe tracker
loop in `js/tracker.js:240`, entered only after explicit camera start; the
dashboard `requestAnimationFrame` in `sign-to-text.html:1333` follows a
fullscreen event. Neither should run with the camera off.

| Timer/event | Frequency/trigger | DOM or effect |
|---|---|---|
| Login/register/onboarding toast removal and navigation timeouts | One-shot; toast default 4.5s, auth/onboarding navigation 0.7–1.4s | Toast node removal or page navigation; not an idle-dashboard loop. |
| QWebChannel connection/async timeouts (legacy bridge) | One-shot 3s / 30s per request | Resolve a pending bridge promise; no periodic DOM writes. |
| `speech.js` voices wait | One-shot, 800ms | Resolves voice list; only during a speech request. |
| `record-signs.html` countdown | One-shot per second, only after button action | Countdown text; camera/record UI will be disabled. |
| Dashboard camera-open timeout | One-shot, 12s after camera request | Reject camera start; not active while idle. |
| Dashboard no-hand timers | 500ms reset / 3s hint after active tracker emits empty | Recognition presentation/hint; tracker does not start with camera off. |
| Dashboard visual alert | One-shot, 1.4s after a committed recognition | Alert banner; requires recognition. |
| Dashboard recording countdown | One-shot, 1s per step after admin action | Recording status; camera-driven controls will be disabled. |
| Dashboard auto-speak/sentence debounce/emergency timeout | 1.2s / 350ms / 1.5s after user or recognition action | Sentence, speech, or emergency UI. |
| Resize/fullscreen handlers | Event-triggered | Resize the tracker canvas; no feedback observer was found. |
| `asyncCompleted.connect` in legacy bridge | One response per async operation | Settles a promise; not a repeated status signal. |

The investigation did not find an active repeating idle DOM-rebuild cause. In
`sign-to-text.html`, the model toast is gated by model-status change; the
model-status endpoint is called once at startup and again only by the explicit
Retry button. The active dashboard imports
`no-motion.css`, whose `animation: none !important` applies globally, and
`dashboard-polish.css`, which disables the page's backdrop filters. These
checks did not identify a code path explaining the screen-recording's
whole-window repaint bursts. A dev-only `MutationObserver` counter and a
15-second browser test were added. After dashboard initialization settled, the
counter recorded zero dashboard child-list mutations over the idle interval;
the initial load had eight one-time hydration mutations before the counter was
reset. This proves idle DOM stability, not absence of compositor-only
repaints, so the original screen-recording symptom is not claimed as resolved.

## Page styling comparison and Platform Tools root-cause finding

The dashboard loads design tokens/accessibility styles, page-level base CSS,
branding, components, layout, responsive rules, and dashboard-specific styles.
The initial Platform Tools page omitted the shared brand/base rules and
dashboard header/sidebar shell; `design-tokens.css` alone defines font
variables but does not apply the global body font, and the logo sizing rule is
in `branding.css`. The shared styles and app-shell markup are now loaded by
`platform.html`; its local tabs remain the page sub-navigation. Browser checks
confirmed the Inter font, logo width at or below 50px, and no horizontal
overflow at phone and tablet widths. A mobile sidebar test confirms open,
tab navigation, and close behavior.

## Final implementation and browser load map

The seven pages load their own inline `<script type="module">` blocks where
interactive behavior is needed; module imports are same-origin ES modules.
`record-signs.html` is a static Stage 3 notice without camera code.

| Page | Stylesheet loading | Module loading |
|---|---|---|
| `login.html` | `no-motion.css`, `assistant.css`, `login-picker.css`, `vibrant-theme.css`, `branding.css` | Inline module imports `api.js`, `guard.js`, `session.js`, `routes.js` |
| `register.html` | `no-motion.css`, `assistant.css`, `vibrant-theme.css`, `branding.css` | Inline module imports `api.js`, `guard.js`, `routes.js` |
| `disability.html` | `no-motion.css`, `assistant.css`, `vibrant-theme.css`, `branding.css` | Inline module imports `api.js`, `guard.js`, `routes.js` |
| `language.html` | `no-motion.css`, `assistant.css`, `language-picker.css`, `vibrant-theme.css`, `branding.css` | Inline module imports `api.js`, `guard.js`, `routes.js` |
| `sign-to-text.html` | Accessibility/design tokens, no-motion, vibrant/assistant, admin, brand, dashboard polish, components, layout, responsive, dashboard styles | Inline module imports `api.js`, `request_state.js`, `app.js`, `speech.js`, `routes.js`, `dom_updates.mjs`; tracker remains inactive until Stage 3 |
| `platform.html` | Design tokens, vibrant theme, dashboard, brand, components, layout, responsive, dashboard polish, no-motion, accessibility, platform styles | Inline module imports `api.js`, `guard.js`, `routes.js` |
| `record-signs.html` | Design tokens, vibrant theme, brand, components, no-motion | No script; static Stage 3 notice |

`frontend/js/api.js` exports all 54 bridge functions with matching names,
arity, and response envelopes; desktop-only operations return their API
contract's unsupported/error result and are not activated in browser UI.
`frontend/legacy/bridge.js` is not loaded. QWebChannel vendor assets remain
for the desktop app. The backend bridge and its implementation were not
modified. Browser camera, MediaPipe execution, live prediction, and recording
remain out of scope and disabled.

Node's built-in `node:test` was selected to avoid adding a framework or build
step. Browser integration uses the existing PySide6 QtWebEngine dependency
with a temporary local API server. The accessibility check is limited to
accessible names on enabled, visible controls; it is not an axe-core audit.
Playwright and axe-core are not installed. No claim is made for compositor
repaint behavior beyond the measured DOM mutation count.

After implementation, the latest targeted browser run passed **2 tests**,
including the 15-second idle test (**0 dashboard child-list mutations after
reset**) and auth, styles, preferences/history, offline, responsive layout,
and mobile nav checks. Node API tests previously passed **13 tests**. Full
pytest, Ruff check/format, and a final Node run remain required before the
Stage 2 results are final. No backend API contract or desktop bridge change
was made.
