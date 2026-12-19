// Stabilize successive predictions in the browser, separately for each tab.
export class RecognitionSmoother {
  constructor() {
    this.threshold = 0.8;
    this.reset();
  }

  reset() {
    this.window = [];
    this.candidate = null;
    this.since = 0;
    this.lastLabel = null;
    this.lastCommit = 0;
  }

  update(prediction, now = performance.now()) {
    const { label, confidence } = prediction;
    const state = (name, word, score, progress, committed = false) => ({
      ready: true, state: name, label: word, confidence: score,
      hold_progress: progress, committed,
    });
    if (!label || !Number.isFinite(confidence)) return null;
    if (confidence < this.threshold) return state("detecting", label, confidence, 0);
    this.window.push({ label, confidence });
    if (this.window.length > 8) this.window.shift();
    const counts = new Map();
    for (const item of this.window) counts.set(item.label, (counts.get(item.label) || 0) + 1);
    const [majority, count] = [...counts].sort((a, b) => b[1] - a[1])[0];
    if (count <= this.window.length / 2) {
      this.candidate = null;
      return state("detecting", label, confidence, 0);
    }
    const score = this.window.filter(item => item.label === majority)
      .reduce((sum, item) => sum + item.confidence, 0) / count;
    if (this.candidate !== majority) {
      this.candidate = majority;
      this.since = now;
    }
    const progress = Math.min(1, Math.max(0, (now - this.since) / 600));
    if (progress >= 1 && (this.lastLabel !== majority || now - this.lastCommit >= 800)) {
      this.lastLabel = majority;
      this.lastCommit = now;
      return state("committed", majority, score, 1, true);
    }
    return state("holding", majority, score, progress);
  }
}
