import assert from "node:assert/strict";
import { test } from "node:test";

globalThis.document = {
  addEventListener() {},
  removeEventListener() {},
};
globalThis.window = { devicePixelRatio: 1 };

const { HandTracker } = await import("../../frontend/js/tracker.js");

test("draws connected landmarks and a readable handedness label", () => {
  const calls = [];
  const context = new Proxy({}, {
    set(target, key, value) {
      target[key] = value;
      return true;
    },
    get(target, key) {
      if (key in target) return target[key];
      return (...args) => calls.push([key, ...args]);
    },
  });
  const canvas = {
    getContext: () => context,
    getBoundingClientRect: () => ({ width: 320, height: 200 }),
  };
  const tracker = new HandTracker(
    { videoWidth: 640, videoHeight: 480 },
    canvas,
    () => {},
  );
  const landmarks = Array.from({ length: 21 }, (_, index) => ({
    x: 0.2 + (index % 5) * 0.1,
    y: 0.2 + Math.floor(index / 5) * 0.1,
  }));

  tracker.draw(landmarks, true, true, "Right");

  assert.equal(tracker.hasDrawn, true);
  assert.ok(calls.some(([name]) => name === "lineTo"));
  assert.ok(calls.some(([name]) => name === "arc"));
  assert.ok(calls.some(([name, text]) => name === "strokeText" && text === "Right"));
  assert.ok(calls.some(([name, text]) => name === "fillText" && text === "Right"));
});
