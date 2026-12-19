# Phase 8 verification report

## Phase 7 reliability verification

The Phase 7 source-mode regression run passed with 142 tests passing and 2 tests
skipped. Added coverage verifies idempotent local-server shutdown and TTS
shutdown, SQLite timeout/busy-timeout configuration, and existing LM Studio
configuration behavior. `ruff check .` and `ruff format --check .` passed.

## Phase 8 landmark pipeline verification

The Phase 8 source-mode regression run passed with 149 tests passing and 2 tests
skipped. Added coverage verifies shared 21-landmark/63-feature constants,
malformed and nonfinite landmark rejection, handedness rejection, tracker
one-hand configuration, status/listener lifecycle markers and existing ONNX
input compatibility. No MediaPipe API migration or model-feature change was
made. `ruff check .` and `ruff format --check .` passed.

## Automated checks

Windows, Python 3.11.9, PyInstaller 6.14.2.

The final complete test run reported:

```text
133 passed, 2 skipped
```

The two skipped modules are the offline ML data/training tests, which require
scikit-learn and are intentionally not installed in the application
environment. `ruff check .` and `ruff format --check .` both passed.

Coverage was not measured during this run. The offscreen Qt/WebChannel tests
exercise source-mode startup, local routes, onboarding/auth bridge calls,
camera permission decisions, phrase loading and missing-model behavior.
They do not substitute for manual packaged-app testing.

## Packaging

`build.bat` completed the default onedir build after running the tests and
Ruff gates. The onefile executable was also produced. Current artifact sizes:

| Mode | Artifact | Size |
|---|---|---:|
| Onedir | `dist\MindMatrixSignBridge\MindMatrixSignBridge.exe` | 8,098,591 bytes |
| Onedir | Complete `dist\MindMatrixSignBridge` tree | 703,356,536 bytes |
| Onefile | `dist\MindMatrixSignBridge.exe` | 267,004,010 bytes |

The onefile archive contains the frontend, vendored MediaPipe task, database
migrations, phrase translations, model labels, Qt WebEngine helper and
resources. The archive audit found no `.env`, recordings, tests, `ml/`,
torch, scikit-learn or pandas payload. Neither build contains
`models/static_model.onnx`; the model files in the tree are labels and card
only. Both executables are unsigned.

One WebEngine integration test timed out once during a repeated build-gate
run while advancing from disability onboarding to language selection. A
separate full test run and the onedir build gate passed. Treat this integration
path as intermittently failing until it passes repeatedly.

## Packaged runtime verification

Isolated headless launch attempts for both packaged executables were blocked
by the host Windows Application Control policy; it was not bypassed.
Therefore these checks remain unverified:

| Check | Result |
|---|---|
| Packaged startup, no-console behavior and cold-start timing | Unverified |
| Registration through disability, language, dashboard, logout, guest and delete-my-data | Unverified in packaged app |
| Camera, offline tracker, and scoped camera permission in packaged app | Unverified |
| Prediction using a shipped model | Not possible; no ONNX model is shipped |
| Sentences, phrases, speech, emergency control and persistence across packaged restarts | Unverified |
| Memory use, child-process shutdown and orphan-process check | Unverified |
| Clean-machine/PATH-independent install | No |
| Runtime measurements | Cold start and memory not measured |

The source-mode offscreen smoke test passes, but does not establish these
packaged-runtime results.

## Release checklist

| Requirement | Status | Evidence |
|---|---|---|
| No Firebase/auth service or runtime CDN dependency | Pass | Frontend external-host test and source scan; vendored MediaPipe assets are bundled locally |
| Argon2-only password hashing | Pass | Authentication implementation uses argon2-cffi; password tests pass |
| Bridge methods listed | Pass | `getAppInfo`, `openExternalUrl`, `registerUser`, `loginUser`, `continueAsGuest`, `logout`, `getProfile`, `saveProfile`, `deleteMyData`, `getSettings`, `saveSettings`, `buildSentence`, `getLlmStatus`, `getPhrases`, `addPhrase`, `deletePhrase`, `speak`, `classifyLandmarks`, `getModelStatus`, `resetRecognition`, `startRecording`, `saveSample`, `stopRecording`, `getRecordingStats`, `deleteLastBatch`; `asyncCompleted` signal |
| Camera permission scoped to app origin | Pass by source inspection and smoke test | Only the configured local app origin receives video permission; audio and other origins are denied |
| `core/` imports nothing from `backend/` | Pass | Import-boundary regression test |
| Backend does not import torch | Pass | AST regression test |
| Model is not marked `NOT FOR USE` | **Fail** | No ONNX model is shipped; `models/model_card.json` status is `NO MODEL - NOT FOR USE` |
| Tests and Ruff gates | Pass with caveat | 133 passed, 2 skipped; one intermittent onboarding WebEngine timeout also observed |
| Onedir and onefile artifacts | Pass, runtime unverified | Onedir build gate passed; both expected artifacts exist and onefile archive audit passed |
| Clean-machine test | No | Not performed |
| User data location | Pass by path tests | App data uses `%APPDATA%\MindMatrixSignBridge`, outside the frozen bundle |
| Code signing and SmartScreen | Not done | Artifacts are unsigned; SmartScreen was not tested |

The release is not ready for general distribution until the missing reviewed
model and packaged manual/clean-machine verification are addressed.

## Phase 9 dataset verification

The Phase 9 source-mode regression run passed with 151 tests passing and 2 tests
skipped. Coverage includes additive migration reruns, dataset/category/sample
creation, exact duplicate warnings, review approval, quality reporting and
approved-only export metadata/CSV creation. The existing QWebChannel bridge slot
test and route/bridge static integration checks pass. `ruff check .` and
`ruff format --check .` passed.

## Phase 10 custom recognition verification

The Phase 10 source-mode regression run passed with 155 tests passing and 3 tests
skipped. Coverage includes migration reruns, Phase 9 export loading and
checksum verification, train/validation/test session-integrity checks,
model-registry round trips, bridge/static integration, and backend/no-Torch
boundary checks. `ruff check .` and `ruff format --check .` passed.

The real PyTorch dry-run and ONNX parity run were not executed because this host
blocks `.venv-ml` PyTorch native DLL loading under Application Control. A direct
`.venv-ml` import reported an `ImportError: DLL load failed ... blocked by
Application Control`. Therefore no real or synthetic performance metrics,
ONNX output parity result, model file size or inference latency are reported.
No real dataset export was available for a real training run.

## Phase 11 platform verification

The Phase 11 source-mode regression run passed with 160 tests passing and 3 tests
skipped. Coverage includes additive migration reruns, platform preferences,
history opt-in/delete/JSON-CSV-TXT export, practice attempt result logic,
per-user history isolation, diagnostics read-only status and static route/bridge
integration. `ruff check .` and `ruff format --check .` passed.
