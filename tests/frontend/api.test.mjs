import assert from "node:assert/strict";
import { test } from "node:test";

const events = [];
const redirects = [];
globalThis.window = {
  location: {
    pathname: "/sign-to-text.html",
    href: "http://localhost/sign-to-text.html",
    assign: (url) => redirects.push(url),
  },
  addEventListener: () => {},
  dispatchEvent: (event) => {
    events.push(event);
    return true;
  },
};

const api = await import("../../frontend/js/api.js");

function jsonResponse(payload, status = 200, headers = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

test("exports website authentication, preferences, dataset and model APIs", () => {
  for (const name of [
    "loginUser",
    "registerUser",
    "getProfile",
    "getPlatformPreferences",
    "savePlatformPreferences",
    "listRecognitionHistory",
    "listPracticePrompts",
    "getPlatformDiagnostics",
    "listDatasets",
    "createDataset",
    "startDatasetCollection",
    "saveDatasetSample",
    "reviewDatasetSample",
    "exportDataset",
    "listModelVersions",
    "setActiveModel",
    "recognizeLetter",
    "generateSentenceFromSpelling",
  ]) {
    assert.equal(typeof api[name], "function", name + " must be available");
  }
});

test("GET uses the same-origin cookie and returns the API envelope", async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, "/api/profile");
    assert.equal(options.credentials, "same-origin");
    return jsonResponse({ ok: true, data: { name: "Guest" } });
  };
  assert.deepEqual(await api.getProfile(), {
    ok: true,
    data: { name: "Guest" },
  });
});

test("mutating requests fetch CSRF and attach the header", async () => {
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    if (url === "/api/csrf") {
      return jsonResponse({ ok: true, data: { token: "csrf-test" } });
    }
    return jsonResponse({ ok: true, data: { userId: 7 } });
  };
  assert.equal((await api.loginUser("user@example.test", "password")).ok, true);
  assert.equal(calls[0].url, "/api/csrf");
  assert.equal(calls[1].url, "/api/auth/login");
  assert.equal(calls[1].options.headers.get("X-CSRF-Token"), "csrf-test");
  assert.equal(calls[1].options.credentials, "same-origin");
});

test("maps 403, 404, 422, and 429 while retaining retry-after", async (t) => {
  const cases = [
    [403, "FORBIDDEN"],
    [404, "NOT_FOUND"],
    [422, "VALIDATION"],
    [429, "RATE_LIMITED"],
  ];
  for (const [status, code] of cases) {
    await t.test(String(status), async () => {
      globalThis.fetch = async () =>
        jsonResponse(
          { ok: false, error: { code, message: `status ${status}` } },
          status,
          status === 429 ? { "Retry-After": "9" } : {},
        );
      const result = await api.getProfile();
      assert.equal(result.ok, false);
      assert.equal(result.error.code, code);
      if (status === 429) assert.equal(result.error.retryAfter, "9");
    });
  }
});

test("401 redirects protected pages but not the login form", async () => {
  globalThis.fetch = async () =>
    jsonResponse(
      { ok: false, error: { code: "NO_SESSION", message: "Sign in required." } },
      401,
    );
  redirects.length = 0;
  await api.getProfile();
  assert.match(redirects[0], /login\.html\?session=expired$/);

  window.location.pathname = "/login.html";
  redirects.length = 0;
  await api.loginUser("user@example.test", "wrong-password");
  assert.equal(redirects.length, 0);
});

test("timeout and caller abort return stable error envelopes", async (t) => {
  await t.test("timeout", async () => {
    globalThis.fetch = (_url, { signal }) =>
      new Promise((_resolve, reject) =>
        signal.addEventListener("abort", () =>
          reject(new DOMException("Aborted", "AbortError")),
        ),
      );
    const result = await api.request("/profile", {
      authRequired: true,
      timeoutMs: 5,
    });
    assert.equal(result.error.code, "TIMEOUT");
  });

  await t.test("caller abort", async () => {
    const caller = new AbortController();
    globalThis.fetch = (_url, { signal }) =>
      new Promise((_resolve, reject) =>
        signal.addEventListener("abort", () =>
          reject(new DOMException("Aborted", "AbortError")),
        ),
      );
    const pending = api.request("/profile", {
      authRequired: true,
      signal: caller.signal,
      timeoutMs: 1000,
    });
    caller.abort();
    assert.equal((await pending).error.code, "ABORTED");
  });
});

test("network failure emits offline state and returns an envelope", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("fetch failed");
  };
  events.length = 0;
  const result = await api.getProfile();
  assert.equal(result.error.code, "NETWORK_ERROR");
  assert.ok(events.some((event) => event.type === "offline"));
});
