import test from "node:test";
import assert from "node:assert/strict";
import { RecognitionSmoother } from "../../frontend/js/recognition_smoother.js";

test("commits a stable prediction after the hold period", () => {
  const smoother = new RecognitionSmoother();
  const prediction = { label: "Hello", confidence: 0.95 };
  assert.equal(smoother.update(prediction, 0).committed, false);
  assert.equal(smoother.update(prediction, 600).committed, true);
  assert.equal(smoother.update(prediction, 700).committed, false);
});

test("low confidence does not commit and reset clears the hold", () => {
  const smoother = new RecognitionSmoother();
  assert.equal(smoother.update({ label: "Yes", confidence: 0.5 }, 900).committed, false);
  smoother.update({ label: "Yes", confidence: 0.9 }, 1000);
  smoother.reset();
  assert.equal(smoother.update({ label: "Yes", confidence: 0.9 }, 2000).committed, false);
});
