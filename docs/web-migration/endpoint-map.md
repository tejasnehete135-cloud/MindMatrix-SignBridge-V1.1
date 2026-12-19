# Stage 1 bridge-to-API endpoint map

All endpoints are prefixed with `/api`. Successful service endpoints retain
the bridge envelope (`{"ok": true, "data": ...}` or
`{"ok": false, "error": ...}`), except `getAppInfo`, which retains its raw
metadata object. `User` means a non-expired server-side cookie session;
`Admin` means an authenticated, non-guest administrator. User IDs are always
resolved from the server session. Mutating endpoints require the CSRF cookie
and `X-CSRF-Token` header described in `stage1-plan.md`.

| DesktopBridge method | HTTP endpoint | Request | Response | Auth | Service |
|---|---|---|---|---|---|
| `getAppInfo` | `GET /app-info` | none | `{name, origin, platform}` | Public | Web configuration |
| `openExternalUrl` | `POST /system/open-external-url` | `{url}` | `501` error envelope | Public + CSRF | Desktop-only; not ported |
| `registerUser` | `POST /auth/register` | `{name, email, password}` | Envelope; success includes `userId`, `role`, `session`; sets cookie | Public + CSRF | `AuthApi` |
| `loginUser` | `POST /auth/login` | `{email, password}` | Envelope; success includes `userId`, `role`, `session`; rotates cookie | Public + CSRF | `AuthApi` |
| `continueAsGuest` | `POST /auth/guest` | none | Envelope; creates isolated guest identity and cookie | Public + CSRF | Guest adapter / `users_repo` |
| `logout` | `POST /auth/logout` | none | Envelope; invalidates session | Optional session + CSRF | Web session manager |
| `getProfile` | `GET /profile` | none | Own profile envelope | User | `ProfileApi` |
| `saveProfile` | `PUT /profile` | Profile fields | Updated profile envelope | User + CSRF | `ProfileApi` |
| `deleteMyData` | `DELETE /profile/data` | `{confirm, password?}` | Envelope; invalidates session | User + CSRF | `AuthApi` |
| `getSettings` | `GET /settings` | none | Own settings envelope | User | `ProfileApi` |
| `saveSettings` | `PUT /settings` | `{values}` | Updated settings envelope | User + CSRF | `ProfileApi` |
| `buildSentence` | `POST /sentence/build` | `{words, options?}` | Sentence envelope; existing local-LLM/rules behavior | User + CSRF | `SentenceApi` |
| `getLlmStatus` | `GET /sentence/llm-status` | none | `{enabled, reachable, model_name?}` envelope | User | `SentenceApi` |
| `getPhrases` | `GET /phrases?language=` | Optional supported language | Defaults and own custom phrases envelope | User | `SentenceApi` |
| `addPhrase` | `POST /phrases` | `{text, language}` | Created phrase envelope | User + CSRF | `SentenceApi` |
| `deletePhrase` | `DELETE /phrases/{phrase_id}` | Positive integer path ID | `{deleted}` envelope | User + CSRF | `SentenceApi` |
| `speak` | `POST /speech/speak` | `{text, language, rate}` | `501` error envelope | User + CSRF | Browser speech deferred |
| `classifyLandmarks` | `POST /recognition/classify` | `{landmarks: number[63], handedness}` | `501` error envelope | User + CSRF | Browser recognition deferred |
| `getModelStatus` | `GET /recognition/model-status` | none | Existing predictor status envelope | User | `RecognitionApi` |
| `resetRecognition` | `POST /recognition/reset` | none | `501` error envelope | User + CSRF | Browser recognition deferred |
| `getPlatformPreferences` | `GET /preferences` | none | Own preferences envelope | User | `PlatformService` |
| `savePlatformPreferences` | `PUT /preferences` | `{values}` | Updated own preferences envelope | User + CSRF | `PlatformService` |
| `saveRecognitionHistory` | `POST /history` | Signs, sentence, start/end timestamps | Opt-in history result envelope | User + CSRF | `PlatformService` |
| `listRecognitionHistory` | `GET /history?limit=` | Optional limit | Own history sessions envelope | User | `PlatformService` |
| `deleteRecognitionHistory` | `DELETE /history/{session_id}` | Positive integer path ID | `{deleted}` envelope, own records only | User + CSRF | `PlatformService` |
| `exportRecognitionHistory` | `GET /history/export?format=` | `format=json\|csv\|txt` | Own export content envelope | User | `PlatformService` |
| `listPracticePrompts` | `GET /practice` | none | Shared prompts and own attempts envelope | User | `PlatformService` |
| `savePracticeAttempt` | `POST /practice/attempts` | Prompt, recognition, confidence | Own attempt result envelope | User + CSRF | `PlatformService` |
| `getPlatformDiagnostics` | `GET /diagnostics` | Optional camera status; server reports `unknown` | Read-only diagnostics envelope | User | `PlatformService` |
| `saveFeedbackNote` | `POST /feedback` | `{note}` | Own feedback ID envelope | User + CSRF | `PlatformService` |
| `listDatasets` | `GET /datasets` | none | Shared datasets; filesystem paths removed | Admin | `DatasetService` |
| `createDataset` | `POST /datasets` | `{identifier, name, description?}` | Dataset envelope | Admin + CSRF | `DatasetService` |
| `updateDataset` | `PATCH /datasets/{dataset_id}` | Optional dataset fields | Dataset envelope | Admin + CSRF | `DatasetService` |
| `getDataset` | `GET /datasets/{dataset_id}` | Positive integer path ID | Dataset, categories, quality, exports; paths removed | Admin | `DatasetService` |
| `listDatasetCategories` | `GET /datasets/{dataset_id}/categories` | Positive integer path ID | Categories envelope | Admin | `DatasetService` |
| `createDatasetCategory` | `POST /datasets/{dataset_id}/categories` | `{identifier, label, description?}` | Category envelope | Admin + CSRF | `DatasetService` |
| `updateDatasetCategory` | `PATCH /dataset-categories/{category_id}` | Optional category fields | Category envelope | Admin + CSRF | `DatasetService` |
| `deleteDatasetCategory` | `DELETE /dataset-categories/{category_id}` | Positive integer path ID | `{deleted}` envelope | Admin + CSRF | `DatasetService` |
| `startDatasetCollection` | `POST /datasets/{dataset_id}/collections` | `{category_id}` | Collection session envelope | Admin + CSRF | `DatasetService` |
| `stopDatasetCollection` | `POST /datasets/{dataset_id}/collections/{session_uuid}/stop` | Collection UUID path | Stop result envelope | Admin + CSRF | `DatasetService` |
| `saveDatasetSample` | `POST /datasets/{dataset_id}/collections/{session_uuid}/samples` | Category, handedness, 63 features | Sample envelope; paths removed | Admin + CSRF | `DatasetService` |
| `listDatasetSamples` | `GET /datasets/{dataset_id}/samples` | Optional status/limit | Samples envelope | Admin | `DatasetService` |
| `reviewDatasetSample` | `PATCH /dataset-samples/{sample_id}/review` | `{action, category_id?, note?}` | Review result envelope | Admin + CSRF | `DatasetService` |
| `getDatasetQuality` | `GET /datasets/{dataset_id}/quality` | Positive integer path ID | Quality report envelope | Admin | `DatasetService` |
| `exportDataset` | `POST /datasets/{dataset_id}/exports` | Split ratios and seed | Export metadata envelope; filesystem path removed | Admin + CSRF | `DatasetService` |
| `listDatasetExports` | `GET /datasets/{dataset_id}/exports` | Positive integer path ID | Export metadata envelope; filesystem paths removed | Admin | `DatasetService` |
| `listModelVersions` | `GET /models` | none | Model versions envelope; filesystem paths removed | User | Shared model registry |
| `getModelMetrics` | `GET /models/{model_version_id}/metrics` | Positive integer path ID | Model metrics envelope; filesystem paths removed | User | Shared model registry |
| `setActiveModel` | `PUT /models/active` | `{model_version_id}` | Activation result envelope | Admin + CSRF | Shared model registry |
| `startRecording` | `POST /recording/start` | `{label, person_id?}` | `501` error envelope | Admin + CSRF | Desktop-local recorder deferred |
| `saveSample` | `POST /recording/samples` | `{landmarks: number[63], handedness}` | `501` error envelope | Admin + CSRF | Desktop-local recorder deferred |
| `stopRecording` | `POST /recording/stop` | none | `501` error envelope | Admin + CSRF | Desktop-local recorder deferred |
| `getRecordingStats` | `GET /recording/stats` | none | `501` error envelope | Admin | Desktop-local CSV deferred |
| `deleteLastBatch` | `DELETE /recording/last-batch` | none | `501` error envelope | Admin + CSRF | Desktop-local recorder deferred |

Additional web-only routes: `GET /csrf` issues a double-submit token;
`GET /health` reports application, database, and migration status. OpenAPI
documentation is available at `/api/docs` in development only.
