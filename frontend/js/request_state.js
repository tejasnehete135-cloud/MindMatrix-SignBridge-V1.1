let networkBanner;
let toastHost;

function ensureNetworkBanner() {
  if (typeof document === "undefined") return null;
  if (networkBanner?.isConnected) return networkBanner;

  networkBanner = document.querySelector("#networkStatusBanner");
  if (!networkBanner) {
    networkBanner = document.createElement("div");
    networkBanner.id = "networkStatusBanner";
    networkBanner.className = "network-status-banner";
    networkBanner.setAttribute("role", "status");
    networkBanner.setAttribute("aria-live", "polite");
    networkBanner.hidden = true;
    document.body.prepend(networkBanner);
  }
  return networkBanner;
}

function ensureToastHost() {
  if (typeof document === "undefined") return null;
  if (toastHost?.isConnected) return toastHost;
  toastHost = document.querySelector("#toasts");
  return toastHost;
}

function showApiError(detail) {
  const host = ensureToastHost();
  if (!host || !detail?.message) return;

  const toast = document.createElement("div");
  toast.className = "toast error";
  toast.setAttribute("role", "alert");
  const title = document.createElement("strong");
  title.textContent = detail.status === 429 ? "Please wait" : "Request failed";
  const message = document.createElement("span");
  const retryAfter = Number(detail.retryAfter);
  message.textContent =
    detail.status === 429 && Number.isFinite(retryAfter) && retryAfter > 0
      ? `${detail.message} Try again in ${Math.ceil(retryAfter)} seconds.`
      : detail.message;
  toast.append(title, message);
  host.append(toast);
  window.setTimeout(() => toast.remove(), 6000);
}

export function initializeRequestState() {
  if (typeof window === "undefined" || initializeRequestState.initialized) return;
  initializeRequestState.initialized = true;

  const setOffline = (offline) => {
    const banner = ensureNetworkBanner();
    if (!banner) return;
    banner.textContent = offline
      ? "You are offline. Data changes may not be saved."
      : "Connection restored.";
    banner.hidden = false;
    if (!offline) {
      window.setTimeout(() => {
        if (navigator.onLine !== false) banner.hidden = true;
      }, 2500);
    }
  };

  window.addEventListener("offline", () => setOffline(true));
  window.addEventListener("online", () => setOffline(false));
  window.addEventListener("mindmatrix:api-error", (event) =>
    showApiError(event.detail),
  );
  if (navigator.onLine === false) setOffline(true);
}

export function setRequestState(element, state, message = "") {
  if (!element) return;
  element.dataset.requestState = state;
  element.setAttribute("aria-busy", String(state === "loading"));
  if (message) element.textContent = message;
}

export async function runWithRequestState(element, operation, options = {}) {
  const { loading = "Loading…", error = "Could not load this section." } = options;
  setRequestState(element, "loading", loading);
  try {
    const result = await operation();
    if (result?.ok) {
      setRequestState(element, "success");
      return result;
    }
    setRequestState(
      element,
      result?.error?.code === "NETWORK_ERROR" ? "offline" : "error",
      result?.error?.message || error,
    );
    return result;
  } catch (cause) {
    setRequestState(element, "error", cause?.message || error);
    return {
      ok: false,
      error: { code: "REQUEST_FAILED", message: cause?.message || error },
    };
  }
}

initializeRequestState();
