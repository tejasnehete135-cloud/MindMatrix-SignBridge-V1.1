import { initializeRequestState } from "./request_state.js";

const API_PREFIX = "/api";
const DEFAULT_TIMEOUT_MS = 15000;
const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const AUTH_ENTRY_PATHS = new Set(["/login.html", "/register.html"]);
let csrfToken = null;
let csrfPromise = null;

initializeRequestState();

function errorResult(code, message, extra = {}) {
  return { ok: false, error: { code, message, ...extra } };
}

function parseJson(response) {
  return response
    .json()
    .catch(() => null);
}

function statusCode(status, body) {
  if (body?.error?.code) return body.error.code;
  return {
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    413: "REQUEST_TOO_LARGE",
    422: "VALIDATION",
    429: "RATE_LIMITED",
  }[status] || "REQUEST_FAILED";
}

function dispatchApiError(status, body, retryAfter) {
  if (typeof window === "undefined" || status < 400) return;
  const message = body?.error?.message || "The request could not be completed.";
  window.dispatchEvent(
    new CustomEvent("mindmatrix:api-error", {
      detail: { status, code: statusCode(status, body), message, retryAfter },
    }),
  );
}

function redirectToLogin() {
  if (typeof window === "undefined") return;
  if (AUTH_ENTRY_PATHS.has(window.location.pathname)) return;
  const target = new URL("./login.html?session=expired", window.location.href);
  window.location.assign(target.href);
}

async function getCsrfToken(signal) {
  if (csrfToken) return { token: csrfToken };
  if (!csrfPromise) {
    csrfPromise = fetch(`${API_PREFIX}/csrf`, {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
      signal,
    })
      .then(async (response) => {
        const body = await parseJson(response);
        if (!response.ok || !body?.ok || typeof body.data?.token !== "string") {
          return {
            error: errorResult(
              statusCode(response.status, body),
              body?.error?.message || "Could not obtain a CSRF token.",
            ),
          };
        }
        csrfToken = body.data.token;
        return { token: csrfToken };
      })
      .catch((cause) => ({
        error: errorResult(
          cause?.name === "AbortError" ? "TIMEOUT" : "NETWORK_ERROR",
          cause?.name === "AbortError"
            ? "The request timed out."
            : "Could not connect to MindMatrix.",
        ),
      }))
      .finally(() => {
        csrfPromise = null;
      });
  }
  return csrfPromise;
}

function createAbortController(signal, timeoutMs) {
  const controller = new AbortController();
  let timedOut = false;
  const abortFromCaller = () => controller.abort(signal.reason);
  if (signal?.aborted) abortFromCaller();
  else signal?.addEventListener("abort", abortFromCaller, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  return {
    controller,
    timedOut: () => timedOut,
    cleanup() {
      clearTimeout(timer);
      signal?.removeEventListener("abort", abortFromCaller);
    },
  };
}

export async function request(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const controller = createAbortController(
    options.signal,
    options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  );
  const headers = new Headers({ Accept: "application/json" });
  const init = {
    method,
    credentials: "same-origin",
    headers,
    signal: controller.controller.signal,
  };
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    init.body = JSON.stringify(options.body);
  }

  try {
    if (MUTATING_METHODS.has(method)) {
      const csrf = await getCsrfToken(controller.controller.signal);
      if (csrf.error) return csrf.error;
      headers.set("X-CSRF-Token", csrf.token);
    }

    const response = await fetch(`${API_PREFIX}${path}`, init);
    const body = await parseJson(response);
    if (options.raw && response.ok) return body;

    if (response.ok && body && typeof body.ok === "boolean") return body;
    if (!response.ok) {
      const code = statusCode(response.status, body);
      const retryAfter = response.headers.get("Retry-After");
      const result = errorResult(
        code,
        body?.error?.message || "The request could not be completed.",
        retryAfter ? { retryAfter } : {},
      );
      dispatchApiError(response.status, body, retryAfter);
      if (response.status === 401 && options.authRequired) redirectToLogin();
      return result;
    }
    return errorResult("INVALID_RESPONSE", "The server returned an invalid response.");
  } catch (cause) {
    if (controller.timedOut()) {
      return errorResult("TIMEOUT", "The request timed out. Please try again.");
    }
    if (options.signal?.aborted) {
      return errorResult("ABORTED", "The request was cancelled.");
    }
    if (typeof window !== "undefined") {
      window.dispatchEvent(new Event("offline"));
    }
    return errorResult("NETWORK_ERROR", "Could not connect to MindMatrix.");
  } finally {
    controller.cleanup();
  }
}

function query(values) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== null && value !== "") {
      params.set(key, String(value));
    }
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

const protectedRequest = (path, options = {}) =>
  request(path, { ...options, authRequired: true });

export const registerUser = (name, email, password) =>
  request("/auth/register", {
    method: "POST",
    body: { name, email, password },
  });
export const loginUser = (email, password) =>
  request("/auth/login", { method: "POST", body: { email, password } });
export const continueAsGuest = () =>
  request("/auth/guest", { method: "POST", body: {} });
export const logout = () =>
  request("/auth/logout", { method: "POST", body: {} });
export const getProfile = () => protectedRequest("/profile");
export const saveProfile = (fields) =>
  protectedRequest("/profile", { method: "PUT", body: fields });
export const deleteMyData = (confirm, password = null) =>
  protectedRequest("/profile/data", {
    method: "DELETE",
    body: { confirm, password },
  });
export const getSettings = () => protectedRequest("/settings");
export const saveSettings = (values) =>
  protectedRequest("/settings", { method: "PUT", body: { values } });
export const classifyLandmarks = (landmarks, handedness) =>
  protectedRequest("/recognition/classify", {
    method: "POST",
    body: { landmarks, handedness },
  });
export const getModelStatus = () =>
  protectedRequest("/recognition/model-status");
export const resetRecognition = () =>
  protectedRequest("/recognition/reset", { method: "POST", body: {} });
export const listDatasets = () => protectedRequest("/datasets");
export const createDataset = (identifier, name, description = "") =>
  protectedRequest("/datasets", {
    method: "POST",
    body: { identifier, name, description },
  });
export const updateDataset = (datasetId, fields) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}`, {
    method: "PATCH",
    body: fields,
  });
export const getDataset = (datasetId) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}`);
export const listDatasetCategories = (datasetId) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}/categories`);
export const createDatasetCategory = (
  datasetId,
  identifier,
  label,
  description = "",
) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}/categories`, {
    method: "POST",
    body: { identifier, label, description },
  });
export const updateDatasetCategory = (categoryId, fields) =>
  protectedRequest(`/dataset-categories/${encodeURIComponent(categoryId)}`, {
    method: "PATCH",
    body: fields,
  });
export const deleteDatasetCategory = (categoryId) =>
  protectedRequest(`/dataset-categories/${encodeURIComponent(categoryId)}`, {
    method: "DELETE",
  });
export const startDatasetCollection = (datasetId, categoryId) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}/collections`, {
    method: "POST",
    body: { category_id: categoryId },
  });
export const stopDatasetCollection = (datasetId, sessionUuid) =>
  protectedRequest(
    `/datasets/${encodeURIComponent(datasetId)}/collections/${encodeURIComponent(sessionUuid)}/stop`,
    { method: "POST", body: {} },
  );
export const saveDatasetSample = (
  datasetId,
  sessionUuid,
  categoryId,
  handedness,
  features,
) =>
  protectedRequest(
    `/datasets/${encodeURIComponent(datasetId)}/collections/${encodeURIComponent(sessionUuid)}/samples`,
    {
      method: "POST",
      body: { category_id: categoryId, handedness, features },
    },
  );
export const listDatasetSamples = (datasetId, status = "", limit = 200) =>
  protectedRequest(
    `/datasets/${encodeURIComponent(datasetId)}/samples${query({ status, limit })}`,
  );
export const reviewDatasetSample = (
  sampleId,
  action,
  categoryId,
  note = "",
) =>
  protectedRequest(
    `/dataset-samples/${encodeURIComponent(sampleId)}/review`,
    {
      method: "PATCH",
      body: { action, category_id: categoryId, note },
    },
  );
export const getDatasetQuality = (datasetId) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}/quality`);
export const exportDataset = (
  datasetId,
  trainRatio,
  validationRatio,
  testRatio,
  seed,
) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}/exports`, {
    method: "POST",
    body: {
      train_ratio: trainRatio,
      validation_ratio: validationRatio,
      test_ratio: testRatio,
      seed,
    },
  });
export const listDatasetExports = (datasetId) =>
  protectedRequest(`/datasets/${encodeURIComponent(datasetId)}/exports`);
export const listModelVersions = () => protectedRequest("/models");
export const getModelMetrics = (modelVersionId) =>
  protectedRequest(`/models/${encodeURIComponent(modelVersionId)}/metrics`);
export const setActiveModel = (modelVersionId) =>
  protectedRequest("/models/active", {
    method: "PUT",
    body: { model_version_id: modelVersionId },
  });
export const getPlatformPreferences = () => protectedRequest("/preferences");
export const savePlatformPreferences = (values) =>
  protectedRequest("/preferences", { method: "PUT", body: { values } });
export const saveRecognitionHistory = (
  recognizedSigns,
  compiledSentence,
  startedAt,
  endedAt,
) =>
  protectedRequest("/history", {
    method: "POST",
    body: {
      recognized_signs: recognizedSigns,
      compiled_sentence: compiledSentence,
      started_at: startedAt,
      ended_at: endedAt,
    },
  });
export const listRecognitionHistory = (limit = 100) =>
  protectedRequest(`/history${query({ limit })}`);
export const deleteRecognitionHistory = (sessionId) =>
  protectedRequest(`/history/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
export const exportRecognitionHistory = (formatName) =>
  protectedRequest(`/history/export${query({ format: formatName })}`);
export const listPracticePrompts = () => protectedRequest("/practice");
export const savePracticeAttempt = (
  promptLabel,
  recognizedLabel,
  confidence,
) =>
  protectedRequest("/practice/attempts", {
    method: "POST",
    body: {
      prompt_label: promptLabel,
      recognized_label: recognizedLabel,
      confidence,
    },
  });
export const getPlatformDiagnostics = (cameraStatus = "unknown") =>
  protectedRequest(`/diagnostics${query({ camera_status: cameraStatus })}`);
export const saveFeedbackNote = (note) =>
  protectedRequest("/feedback", { method: "POST", body: { note } });
export const buildSentence = (words, options = {}) =>
  protectedRequest("/sentence/build", {
    method: "POST",
    body: { words, options },
  });
export const getLlmStatus = () =>
  protectedRequest("/sentence/llm-status");
export const recognizeLetter = (landmarks, handedness) =>
  protectedRequest("/sentence/recognize-letter", {
    method: "POST",
    body: { landmarks, handedness },
  });
export const generateSentenceFromSpelling = (word, language) =>
  protectedRequest("/sentence/from-spelling", {
    method: "POST",
    body: { word, language },
  });
export const getPhrases = () => protectedRequest("/phrases");
export const addPhrase = (text, language) =>
  protectedRequest("/phrases", { method: "POST", body: { text, language } });
export const deletePhrase = (id) =>
  protectedRequest(`/phrases/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
export async function getAppInfo() {
  return request("/app-info", { raw: true });
}

export async function openExternalUrl(url) {
  if (
    typeof url !== "string"
    || url.trim() !== url
    || /[\u0000-\u0020\u007f\\]/.test(url)
  ) return false;
  try {
    const target = new URL(url);
    if (
      !["http:", "https:"].includes(target.protocol)
      || !target.hostname
      || target.username
      || target.password
    ) return false;
    return window.open(target.href, "_blank", "noopener") !== null;
  } catch {
    return false;
  }
}
