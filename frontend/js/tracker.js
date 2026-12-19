const CONNECTIONS = [
  [0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],
  [5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],
  [13,17],[17,18],[18,19],[19,20],[0,17]
];
const NUM_LANDMARKS = 21;
const FEATURE_LEN = NUM_LANDMARKS * 3;

export class HandTracker {
  constructor(video, canvas, classify, onStatus) {
    this.video = video;
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.classify = classify;
    this.onStatus = onStatus || (() => {});
    this.landmarker = null;
    this.loading = null;
    this.active = false;
    this.paused = false;
    this.raf = 0;
    this.lastRun = 0;
    this.lastVideoTime = -1;
    this.sendPending = false;
    this.sendCount = 0;
    this.hasDrawn = false;
    this.visibilityListening = false;
    this.lastStatusKey = null;
    this.onVisibilityChange = () => {
      if (document.hidden) {
        this.clear();
        this.emitStatus("empty", "No hand");
      }
    };
    this.addVisibilityListener();
  }

  addVisibilityListener() {
    if (this.visibilityListening) return;
    document.addEventListener("visibilitychange", this.onVisibilityChange);
    this.visibilityListening = true;
  }

  emitStatus(state, label, error = null) {
    const key = `${state}:${label}`;
    if (key === this.lastStatusKey) return;
    this.lastStatusKey = key;
    this.onStatus(state, label, error);
  }

  async ensure() {
    if (this.landmarker) return this.landmarker;
    if (!this.loading) {
      this.loading = (async () => {
        const moduleUrl = new URL(
          "../vendor/mediapipe/vision_bundle.mjs",
          import.meta.url,
        ).href;
        const wasmUrl = new URL("../vendor/mediapipe/wasm/", import.meta.url).href;
        const modelUrl = new URL(
          "../vendor/mediapipe/hand_landmarker.task",
          import.meta.url,
        ).href;
        const { FilesetResolver, HandLandmarker } = await import(moduleUrl);
        const vision = await FilesetResolver.forVisionTasks(wasmUrl);
        const options = {
          baseOptions: { modelAssetPath: modelUrl, delegate: "GPU" },
          runningMode: "VIDEO",
          numHands: 2,
        };
        try {
          this.landmarker = await HandLandmarker.createFromOptions(vision, options);
        } catch (gpuError) {
          options.baseOptions.delegate = "CPU";
          this.landmarker = await HandLandmarker.createFromOptions(vision, options);
        }
        return this.landmarker;
      })().catch((error) => {
        this.loading = null;
        throw error;
      });
    }
    return this.loading;
  }

  async start() {
    this.addVisibilityListener();
    if (this.active && this.landmarker) {
      this.paused = false;
      return this.landmarker;
    }
    this.stopLoop();
    this.active = true;
    this.emitStatus("loading", "Loading hand detector…");
    try {
      await this.ensure();
      if (!this.active) return;
      this.emitStatus("empty", "No hand");
      this.loop();
    } catch (error) {
      this.active = false;
      this.emitStatus("failed", "Tracker failed");
      this.emitStatus("error", "Tracker processing error", error);
    }
  }

  pause(value) {
    this.paused = Boolean(value);
  }

  stopLoop() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  stop() {
    this.active = false;
    this.stopLoop();
    this.clear();
    this.emitStatus("off", "Camera off");
  }

  close() {
    this.stop();
    if (this.visibilityListening) {
      document.removeEventListener("visibilitychange", this.onVisibilityChange);
      this.visibilityListening = false;
    }
    if (this.landmarker?.close) {
      this.landmarker.close();
    }
    this.landmarker = null;
    this.loading = null;
  }

  clear() {
    if (!this.hasDrawn) return;
    const rect = this.canvas.getBoundingClientRect();
    this.ctx.clearRect(0, 0, rect.width, rect.height);
    this.hasDrawn = false;
  }

  resize() {
    const rect = this.canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = Math.round(rect.width * dpr);
    this.canvas.height = Math.round(rect.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  draw(landmarks, mirrored, clearCanvas = true, handedness = "") {
    const rect = this.canvas.getBoundingClientRect();
    if (clearCanvas) this.ctx.clearRect(0, 0, rect.width, rect.height);
    if (!landmarks?.length) {
      this.hasDrawn = false;
      return;
    }
    this.hasDrawn = true;
    const videoRatio = this.video.videoWidth / this.video.videoHeight;
    const viewportRatio = rect.width / rect.height;
    const renderedWidth = videoRatio > viewportRatio ? rect.height * videoRatio : rect.width;
    const renderedHeight = videoRatio > viewportRatio ? rect.height : rect.width / videoRatio;
    const cropX = (renderedWidth - rect.width) / 2;
    const cropY = (renderedHeight - rect.height) / 2;
    const point = (landmark) => {
      const sourceX = landmark.x * renderedWidth - cropX;
      return {
        x: mirrored ? rect.width - sourceX : sourceX,
        y: landmark.y * renderedHeight - cropY,
      };
    };
    this.ctx.lineWidth = Math.max(2, Math.min(3, rect.width / 320));
    this.ctx.strokeStyle = "#2563eb";
    this.ctx.beginPath();
    CONNECTIONS.forEach(([from, to]) => {
      if (!landmarks[from] || !landmarks[to]) return;
      const a = point(landmarks[from]);
      const b = point(landmarks[to]);
      this.ctx.moveTo(a.x, a.y);
      this.ctx.lineTo(b.x, b.y);
    });
    this.ctx.stroke();
    landmarks.forEach((landmark, index) => {
      const p = point(landmark);
      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, index === 0 ? 5 : 3.5, 0, Math.PI * 2);
      this.ctx.fillStyle = "#22c55e";
      this.ctx.fill();
      this.ctx.lineWidth = 1.5;
      this.ctx.strokeStyle = "#052e16";
      this.ctx.stroke();
    });
    if (handedness) {
      const wrist = point(landmarks[0]);
      const fontSize = Math.max(13, Math.min(18, rect.width / 24));
      this.ctx.font = `700 ${fontSize}px system-ui, sans-serif`;
      this.ctx.textAlign = "left";
      this.ctx.textBaseline = "bottom";
      this.ctx.lineWidth = 3;
      this.ctx.strokeStyle = "#111827";
      this.ctx.fillStyle = "#facc15";
      this.ctx.strokeText(handedness, Math.max(4, wrist.x + 6), Math.max(fontSize + 4, wrist.y - 8));
      this.ctx.fillText(handedness, Math.max(4, wrist.x + 6), Math.max(fontSize + 4, wrist.y - 8));
    }
  }

  loop() {
    if (!this.active || !this.landmarker) return;
    const now = performance.now();
    if (
      !document.hidden &&
      !this.paused &&
      this.video.readyState >= 2 &&
      this.video.currentTime !== this.lastVideoTime &&
      now - this.lastRun >= 50
    ) {
      this.lastVideoTime = this.video.currentTime;
      this.lastRun = now;
      try {
        const result = this.landmarker.detectForVideo(this.video, now);
        const hands = result.landmarks || [];
        if (!hands.length) {
          this.clear();
          this.emitStatus("empty", "No hand");
        } else {
          this.emitStatus(
            "detected",
            hands.length > 1
              ? `${hands.length} hands detected · primary hand scan`
              : "Hand detected",
          );
          hands.forEach((landmarks, index) => {
            const handedness = result.handednesses?.[index]?.[0]?.categoryName || "";
            this.draw(landmarks, true, index === 0, handedness);
          });
          // Keep both hands visible, but pass one primary hand to the local
          // letter-suggestion pipeline, which accepts 21 points (63 values).
          const hand = hands[0];
          if (!this.sendPending) {
            const handedness = result.handednesses?.[0]?.[0]?.categoryName;
            if (handedness === "Left" || handedness === "Right") {
              const values = hand.flatMap((point) => [point.x, point.y, point.z]);
              if (
                values.length !== FEATURE_LEN
                || !values.every((value) =>
                  Number.isFinite(value) && value >= -5 && value <= 5
                )
              ) {
                this.emitStatus("failed", "Invalid hand data");
                this.sendPending = false;
                return;
              }
              this.sendPending = true;
              Promise.resolve(this.classify(values, handedness))
                .finally(() => { this.sendPending = false; });
            }
          }
        }
      } catch (error) {
        this.active = false;
        this.clear();
        this.emitStatus("failed", "Tracker failed");
        this.emitStatus("error", "Tracker processing error", error);
        return;
      }
    }
    this.raf = requestAnimationFrame(() => this.loop());
  }
}
