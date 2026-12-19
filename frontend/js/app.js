export class RecognitionPresenter {
  constructor({ latest, word, ring, onCommit }) {
    this.latest = latest;
    this.word = word;
    this.ring = ring;
    this.onCommit = onCommit;
    this.threshold = 0.8;
    this.reset();
  }

  update(data) {
    if (!data?.ready || !data.label || !Number.isFinite(data.confidence)) return;
    const percent = Math.round(data.confidence * 100);
    this.word.textContent = `${data.label} ${percent}%`;
    this.latest.classList.toggle("low-confidence", data.confidence < this.threshold);
    const progress = Math.max(0, Math.min(1, data.hold_progress || 0));
    if (this.ring) {
      this.ring.style.strokeDashoffset = String(88 * (1 - progress));
      this.ring.setAttribute("aria-valuenow", String(Math.round(progress * 100)));
    }
    if (data.committed) this.onCommit(data.label, data.confidence);
  }

  setThreshold(value) {
    this.threshold = value;
  }

  reset() {
    if (!this.latest) return;
    this.word.textContent = "No sign yet";
    this.latest.classList.remove("low-confidence");
    if (this.ring) {
      this.ring.style.strokeDashoffset = "88";
      this.ring.setAttribute("aria-valuenow", "0");
    }
  }
}
