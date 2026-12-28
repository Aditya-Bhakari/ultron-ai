/**
 * ULTRON Organic Plasma Core — Procedural Canvas 2D Molten Energy Entity.
 *
 * STRICT DESIGN RULES:
 * - NO circular AI reactor, NO sphere, NO rotating rings, NO static icon.
 * - Asymmetric, irregular, continuously morphing red-orange molten plasma body.
 * - Smooth exponential interpolation driven by real audio telemetry (AnalyserNode / TTS boundary).
 * - Low-Performance Mode tailored for 2 GB RAM laptops (Micromax Canvas Lapbook L1160).
 */

export const PLASMA_STATES = {
  IDLE: "IDLE",
  LISTENING: "LISTENING",
  THINKING: "THINKING",
  SPEAKING: "SPEAKING",
  HIGH_INTENSITY: "HIGH_INTENSITY",
  ERROR: "ERROR",
  SILENT: "SILENT",
};

const STATE_TARGETS = {
  IDLE: { speed: 0.42, amp: 0.22, glow: 0.56, scale: 1.0, turbulence: 0.32, coreHeat: 0.52 },
  LISTENING: { speed: 0.78, amp: 0.38, glow: 0.78, scale: 1.06, turbulence: 0.52, coreHeat: 0.72 },
  THINKING: { speed: 1.48, amp: 0.46, glow: 0.84, scale: 1.02, turbulence: 0.88, coreHeat: 0.82 },
  SPEAKING: { speed: 1.02, amp: 0.42, glow: 0.86, scale: 1.09, turbulence: 0.62, coreHeat: 0.88 },
  HIGH_INTENSITY: { speed: 2.05, amp: 0.62, glow: 1.15, scale: 1.16, turbulence: 1.05, coreHeat: 1.0 },
  ERROR: { speed: 2.35, amp: 0.54, glow: 0.92, scale: 0.98, turbulence: 1.25, coreHeat: 0.45 },
  SILENT: { speed: 0.28, amp: 0.14, glow: 0.38, scale: 0.96, turbulence: 0.2, coreHeat: 0.35 },
};

function lerp(a, b, t) {
  return a + (b - a) * t;
}

export class OrganicPlasmaCore {
  constructor(canvas, options = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d", { alpha: true });
    this.state = PLASMA_STATES.IDLE;
    this.lowPerf = Boolean(options.lowPerf);
    this.staticMode = Boolean(options.staticMode);
    this.intensityMultiplier = Number(options.intensity ?? 1.0);
    this.paused = false;

    this.width = 400;
    this.height = 400;
    this.dpr = 1;
    this.time = Math.random() * 100;
    this.lastFrameTs = 0;
    this.rafId = null;

    // Live audio input bands (0..1)
    this.audioTarget = { level: 0, bass: 0, mid: 0, treble: 0, active: false };
    this.audioSmooth = { level: 0, bass: 0, mid: 0, treble: 0 };

    // Smoothly interpolated visual parameters
    this.cur = { ...STATE_TARGETS.IDLE };

    // Pre-allocated ember motes (subtle drifting sparks, disabled in low-perf)
    this.motes = Array.from({ length: 18 }, (_, i) => ({
      angle: (i / 18) * Math.PI * 2 + Math.random() * 0.4,
      dist: 0.72 + Math.random() * 0.6,
      speed: 0.1 + Math.random() * 0.24,
      size: 0.9 + Math.random() * 2.2,
      phase: Math.random() * Math.PI * 2,
      alpha: 0.16 + Math.random() * 0.48,
    }));

    // Handle visibility pause for CPU savings
    this._onVisibility = () => {
      this.paused = document.hidden;
      if (!this.paused && !this.staticMode && this.rafId === null) {
        this.lastFrameTs = performance.now();
        this.rafId = requestAnimationFrame(this._tick);
      }
    };
    this._onResize = () => {
      this.resize();
      if (this.staticMode) this._render();
    };
    document.addEventListener("visibilitychange", this._onVisibility);
    window.addEventListener("resize", this._onResize);

    this.resize();
    if (this.staticMode) this._render();
    else this.start();
  }

  setState(nextState) {
    if (STATE_TARGETS[nextState]) {
      this.state = nextState;
      if (this.staticMode) {
        this.cur = { ...STATE_TARGETS[nextState] };
        this._render();
      }
    }
  }

  setLowPerf(enabled) {
    this.lowPerf = Boolean(enabled);
    this.resize();
    if (this.staticMode) this._render();
  }

  setStaticMode(enabled) {
    this.staticMode = Boolean(enabled);
    if (this.staticMode) {
      if (this.rafId !== null) {
        cancelAnimationFrame(this.rafId);
        this.rafId = null;
      }
      this._render();
    } else if (!this.paused) {
      this.start();
    }
  }

  setIntensity(val) {
    this.intensityMultiplier = Math.max(0.3, Math.min(1.4, Number(val) || 1.0));
    if (this.staticMode) this._render();
  }

  setAudioBands({ level = 0, bass = 0, mid = 0, treble = 0, active = false } = {}) {
    this.audioTarget.level = Math.max(0, Math.min(1, level));
    this.audioTarget.bass = Math.max(0, Math.min(1, bass));
    this.audioTarget.mid = Math.max(0, Math.min(1, mid));
    this.audioTarget.treble = Math.max(0, Math.min(1, treble));
    this.audioTarget.active = Boolean(active);
  }

  resize() {
    if (!this.canvas) return;
    const rect = this.canvas.getBoundingClientRect();
    const w = Math.max(120, Math.round(rect.width));
    const h = Math.max(120, Math.round(rect.height));
    const rawDpr = window.devicePixelRatio || 1;
    this.dpr = this.lowPerf ? 1 : Math.min(2, rawDpr);
    this.width = w;
    this.height = h;
    if (this.canvas.width !== Math.round(w * this.dpr) || this.canvas.height !== Math.round(h * this.dpr)) {
      this.canvas.width = Math.round(w * this.dpr);
      this.canvas.height = Math.round(h * this.dpr);
    }
  }

  start() {
    if (this.rafId !== null || this.staticMode) return;
    this.lastFrameTs = performance.now();
    this.rafId = requestAnimationFrame(this._tick);
  }

  destroy() {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    document.removeEventListener("visibilitychange", this._onVisibility);
    window.removeEventListener("resize", this._onResize);
  }

  /**
   * Compute an intentionally ASYMMETRIC, NON-CIRCULAR organic polar contour.
   * Uses skewed elliptical axes + multi-octave non-harmonic angular waves +
   * drifting lobe protrusions so it never collapses into a sphere or ring.
   */
  _buildContourPoints(cx, cy, baseRx, baseRy, phase, scaleMod, deformAmp, turb, vertexCount, layerLag = 0) {
    const pts = [];
    const t = phase - layerLag;
    const skewX = 0.22 * Math.sin(t * 0.41) + 0.14 * Math.cos(t * 0.23);
    const skewY = 0.18 * Math.cos(t * 0.37) - 0.1 * Math.sin(t * 0.19);
    const bassBoost = this.audioSmooth.bass;
    const midBoost = this.audioSmooth.mid;
    const trebleBoost = this.audioSmooth.treble;
    const isErr = this.state === PLASMA_STATES.ERROR;

    for (let i = 0; i < vertexCount; i++) {
      const a = (i / vertexCount) * Math.PI * 2;

      // Permanent asymmetric tri-lobe + kidney warp so it is unmistakably irregular
      const asymBase =
        0.16 * Math.sin(a * 2 + 0.65 + t * 0.29) +
        0.21 * Math.cos(a * 3 - 0.42 - t * 0.34) +
        0.11 * Math.sin(a * 5 + 1.2 + t * 0.52);

      // Living molten waves reacting to real frequency bands
      const waveLow = (0.14 + bassBoost * 0.34) * Math.sin(a * 2 - t * 0.85 + Math.cos(t * 0.47));
      const waveMid = (0.09 + midBoost * 0.28) * Math.sin(a * 4 + t * 1.18 + Math.sin(a * 3 - t * 0.6));
      const waveHigh = (0.04 + trebleBoost * 0.22) * turb * Math.cos(a * 7 - t * 2.15 + Math.sin(t * 1.4));
      const flareLobe =
        0.13 * Math.pow(Math.max(0, Math.sin(a * 1.0 + t * 0.31 + 0.9)), 3) +
        0.09 * Math.pow(Math.max(0, Math.cos(a * 2.0 - t * 0.44)), 4);

      const errJitter = isErr ? 0.09 * Math.sin(a * 13 + t * 16.0) * Math.cos(t * 9.0) : 0;

      const radial = Math.max(0.46, 0.92 + (asymBase + waveLow + waveMid + waveHigh + flareLobe + errJitter) * deformAmp * scaleMod);

      // Skew & rotate slightly for fluid floating silhouette
      let x = Math.cos(a) * baseRx * radial;
      let y = Math.sin(a) * baseRy * radial;

      // Apply organic shear (prevents radial symmetry)
      const sx = x + y * skewX;
      const sy = y + x * skewY;

      // Subtle vertical pinch on one side to resemble liquid flame/ferrofluid
      const pinch = 1 + 0.1 * Math.sin(a - t * 0.4);
      pts.push({
        x: cx + sx * scaleMod * pinch,
        y: cy + sy * scaleMod,
      });
    }
    return pts;
  }

  _traceSmoothClosedPath(ctx, pts) {
    const n = pts.length;
    if (n < 3) return;
    const mid0x = (pts[n - 1].x + pts[0].x) * 0.5;
    const mid0y = (pts[n - 1].y + pts[0].y) * 0.5;
    ctx.beginPath();
    ctx.moveTo(mid0x, mid0y);
    for (let i = 0; i < n; i++) {
      const next = pts[(i + 1) % n];
      const mx = (pts[i].x + next.x) * 0.5;
      const my = (pts[i].y + next.y) * 0.5;
      ctx.quadraticCurveTo(pts[i].x, pts[i].y, mx, my);
    }
    ctx.closePath();
  }

  _drawFilaments(ctx, cx, cy, baseR, phase, heat, count) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const errShift = this.state === PLASMA_STATES.ERROR ? Math.sin(phase * 18) * 8 : 0;

    for (let f = 0; f < count; f++) {
      const offset = f * 1.45;
      ctx.beginPath();
      const steps = this.lowPerf ? 18 : 28;
      for (let s = 0; s <= steps; s++) {
        const u = s / steps;
        const a = u * Math.PI * 1.65 + phase * (0.45 + f * 0.18) + offset;
        const r =
          baseR *
          (0.14 + 0.58 * Math.sin(u * Math.PI)) *
          (0.76 + 0.34 * Math.sin(u * 6.0 - phase * 1.8 + f) + this.audioSmooth.mid * 0.3);
        const px = cx + Math.cos(a) * r * 1.18 + Math.sin(u * 5 + phase) * 14 + errShift * (u - 0.5);
        const py = cy + Math.sin(a * 1.12) * r * 0.84 + Math.cos(u * 4 - phase * 1.1) * 12;
        if (s === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }

      const alpha = (0.18 + heat * 0.3 + this.audioSmooth.level * 0.25) * (1 - f * 0.14);
      ctx.strokeStyle =
        this.state === PLASMA_STATES.ERROR
          ? `rgba(255, 84, 32, ${Math.max(0.08, alpha).toFixed(3)})`
          : `rgba(255, ${155 + f * 18}, ${64 + f * 16}, ${Math.max(0.08, alpha).toFixed(3)})`;
      ctx.lineWidth = (this.lowPerf ? 2.5 : 4.2) * (1 - f * 0.16) + this.audioSmooth.level * 3.0;
      ctx.lineCap = "round";
      ctx.stroke();

      // Thin incandescent spine inside the primary veins
      if (!this.lowPerf && f < 3) {
        ctx.strokeStyle = `rgba(255, 232, 178, ${(alpha * 0.55).toFixed(3)})`;
        ctx.lineWidth = 1.2 + this.audioSmooth.treble * 1.6;
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  _tick = (now) => {
    if (this.paused) {
      this.rafId = null;
      return;
    }

    const minFrameMs = this.lowPerf ? 33 : 16; // ~30fps in low-perf, ~60fps standard
    const dtMs = now - this.lastFrameTs;
    if (dtMs < minFrameMs) {
      this.rafId = requestAnimationFrame(this._tick);
      return;
    }
    this.lastFrameTs = now;
    const dt = Math.min(0.06, Math.max(0.008, dtMs / 1000));

    // Exponential smoothing for state transitions and audio energy (prevents jitter)
    const target = STATE_TARGETS[this.state] || STATE_TARGETS.IDLE;
    const smoothRate = 1 - Math.exp(-dt * 4.2);
    for (const k of Object.keys(this.cur)) {
      this.cur[k] = lerp(this.cur[k], target[k], smoothRate);
    }

    const audioAttack = this.audioTarget.level > this.audioSmooth.level ? 14 : 6.5;
    const aRate = 1 - Math.exp(-dt * audioAttack);
    this.audioSmooth.level = lerp(this.audioSmooth.level, this.audioTarget.level, aRate);
    this.audioSmooth.bass = lerp(this.audioSmooth.bass, this.audioTarget.bass, aRate);
    this.audioSmooth.mid = lerp(this.audioSmooth.mid, this.audioTarget.mid, aRate);
    this.audioSmooth.treble = lerp(this.audioSmooth.treble, this.audioTarget.treble, aRate);

    const effectiveSpeed = this.cur.speed * (1 + this.audioSmooth.level * 1.25);
    this.time += dt * effectiveSpeed;

    this._render();
    this.rafId = requestAnimationFrame(this._tick);
  };

  _render() {
    const ctx = this.ctx;
    const w = this.width;
    const h = this.height;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // Floating organic drift around center
    const floatX = Math.sin(this.time * 0.42) * 8 + Math.cos(this.time * 0.27) * 4;
    const floatY = Math.cos(this.time * 0.36) * 10 + Math.sin(this.time * 0.22) * 4;
    const cx = w * 0.5 + floatX;
    const cy = h * 0.5 + floatY;

    const minDim = Math.min(w, h);
    // Elongated asymmetric aspect ratio — strictly non-circular!
    const breathe = 1 + Math.sin(this.time * 0.65) * 0.035 + this.audioSmooth.level * 0.14;
    const baseRx = minDim * 0.275 * this.cur.scale * breathe * (0.96 + 0.07 * Math.sin(this.time * 0.3));
    const baseRy = minDim * 0.215 * this.cur.scale * breathe * (0.96 + 0.06 * Math.cos(this.time * 0.33));

    const glowPower = this.cur.glow * this.intensityMultiplier * (1 + this.audioSmooth.level * 0.55);
    const vertexCount = this.lowPerf ? 44 : 80;
    const deformAmp = (0.85 + this.cur.amp * 0.65) * (1 + this.audioSmooth.level * 0.35);

    const isErr = this.state === PLASMA_STATES.ERROR;
    const outerColor = isErr ? "255, 36, 18" : "255, 68, 12";
    const midColor = isErr ? "215, 22, 12" : "232, 42, 8";
    const hotColor = isErr ? "255, 118, 42" : "255, 212, 128";

    // 1. Deep Atmospheric Ember Halo (off-center molten bloom)
    ctx.save();
    ctx.globalCompositeOperation = "screen";
    const haloGrad = ctx.createRadialGradient(
      cx + Math.sin(this.time * 0.3) * 14,
      cy - Math.cos(this.time * 0.25) * 10,
      minDim * 0.04,
      cx,
      cy,
      minDim * 0.52 * (0.94 + glowPower * 0.1)
    );
    haloGrad.addColorStop(0, `rgba(${outerColor}, ${Math.min(0.36, 0.22 * glowPower).toFixed(3)})`);
    haloGrad.addColorStop(0.42, `rgba(${midColor}, ${Math.min(0.14, 0.09 * glowPower).toFixed(3)})`);
    haloGrad.addColorStop(0.82, "rgba(60, 4, 0, 0.0)");
    haloGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = haloGrad;
    ctx.fillRect(0, 0, w, h);
    ctx.restore();

    // 2. Outer Phase-Lagged Crimson Corona Body
    const coronaPts = this._buildContourPoints(
      cx,
      cy,
      baseRx * 1.24,
      baseRy * 1.26,
      this.time * 0.92,
      1.03,
      deformAmp * 1.18,
      this.cur.turbulence,
      vertexCount,
      0.8
    );
    ctx.save();
    ctx.globalCompositeOperation = "screen";
    this._traceSmoothClosedPath(ctx, coronaPts);
    const coronaGrad = ctx.createRadialGradient(cx, cy, minDim * 0.03, cx, cy, minDim * 0.42);
    coronaGrad.addColorStop(0, `rgba(255, 92, 18, ${Math.min(0.42, 0.28 * glowPower).toFixed(3)})`);
    coronaGrad.addColorStop(0.55, `rgba(196, 26, 4, ${Math.min(0.28, 0.18 * glowPower).toFixed(3)})`);
    coronaGrad.addColorStop(1, "rgba(88, 6, 0, 0)");
    ctx.fillStyle = coronaGrad;
    ctx.fill();
    ctx.restore();

    // 3. Primary Living Molten Plasma Silhouette
    const corePts = this._buildContourPoints(
      cx,
      cy,
      baseRx,
      baseRy,
      this.time,
      1.0,
      deformAmp,
      this.cur.turbulence,
      vertexCount,
      0
    );

    ctx.save();
    this._traceSmoothClosedPath(ctx, corePts);

    // Subsurface molten gradient anchored off-center for dramatic light/shadow depth
    const hotX = cx + Math.sin(this.time * 0.55) * baseRx * 0.28;
    const hotY = cy - Math.cos(this.time * 0.48) * baseRy * 0.24;
    const coreGrad = ctx.createRadialGradient(hotX, hotY, minDim * 0.01, cx, cy, Math.max(baseRx, baseRy) * 1.28);
    coreGrad.addColorStop(0, `rgba(${hotColor}, ${Math.min(1, 0.72 + this.cur.coreHeat * 0.28).toFixed(3)})`);
    coreGrad.addColorStop(0.24, isErr ? "rgba(255, 76, 20, 0.96)" : "rgba(255, 118, 22, 0.96)");
    coreGrad.addColorStop(0.58, isErr ? "rgba(182, 16, 12, 0.92)" : "rgba(208, 30, 8, 0.94)");
    coreGrad.addColorStop(0.86, "rgba(96, 8, 2, 0.85)");
    coreGrad.addColorStop(1, "rgba(38, 2, 0, 0.35)");

    if (!this.lowPerf) {
      ctx.shadowColor = isErr ? "rgba(255, 36, 14, 0.75)" : "rgba(255, 78, 16, 0.65)";
      ctx.shadowBlur = 32 + this.audioSmooth.level * 26;
    }
    ctx.fillStyle = coreGrad;
    ctx.fill();
    ctx.shadowBlur = 0;

    // 4. Clip inside primary silhouette for internal flowing molten energy & shadows
    ctx.clip();

    // Subtle dark occlusion pocket for liquid 3D contrast
    const darkX = cx - Math.sin(this.time * 0.44) * baseRx * 0.45;
    const darkY = cy + Math.cos(this.time * 0.38) * baseRy * 0.45;
    const shadowGrad = ctx.createRadialGradient(darkX, darkY, 4, darkX, darkY, baseRx * 0.95);
    shadowGrad.addColorStop(0, "rgba(18, 2, 0, 0.56)");
    shadowGrad.addColorStop(1, "rgba(18, 2, 0, 0)");
    ctx.fillStyle = shadowGrad;
    ctx.fillRect(0, 0, w, h);

    // Secondary glowing molten sub-lobe floating inside
    const innerPts = this._buildContourPoints(
      cx + Math.cos(this.time * 0.6) * baseRx * 0.12,
      cy + Math.sin(this.time * 0.52) * baseRy * 0.11,
      baseRx * 0.58,
      baseRy * 0.48,
      this.time * 1.32,
      0.95,
      deformAmp * 1.05,
      this.cur.turbulence * 1.1,
      Math.max(28, Math.floor(vertexCount * 0.65)),
      -0.6
    );
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    this._traceSmoothClosedPath(ctx, innerPts);
    const innerGrad = ctx.createRadialGradient(hotX, hotY, 2, cx, cy, baseRx * 0.72);
    innerGrad.addColorStop(0, `rgba(255, 224, 152, ${(0.45 + this.cur.coreHeat * 0.38).toFixed(3)})`);
    innerGrad.addColorStop(0.45, `rgba(255, 96, 18, ${(0.36 + this.audioSmooth.level * 0.28).toFixed(3)})`);
    innerGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = innerGrad;
    ctx.fill();
    ctx.restore();

    // Internal plasma vein filaments
    this._drawFilaments(ctx, cx, cy, Math.max(baseRx, baseRy) * 0.92, this.time, this.cur.coreHeat, this.lowPerf ? 3 : 5);

    ctx.restore(); // exit clip

    // 5. Soft diffused volumetric glow veil (NO flat vector outline!)
    ctx.save();
    ctx.globalCompositeOperation = "screen";
    const veilPts = this._buildContourPoints(
      cx - Math.sin(this.time * 0.34) * 5,
      cy + Math.cos(this.time * 0.29) * 4,
      baseRx * 1.1,
      baseRy * 1.07,
      this.time * 1.06,
      1.02,
      deformAmp * 1.12,
      this.cur.turbulence,
      Math.max(36, Math.floor(vertexCount * 0.8)),
      0.38
    );
    this._traceSmoothClosedPath(ctx, veilPts);
    const veilGrad = ctx.createRadialGradient(hotX, hotY, minDim * 0.02, cx, cy, Math.max(baseRx, baseRy) * 1.24);
    veilGrad.addColorStop(0, `rgba(255, 148, 42, ${Math.min(0.28, 0.16 * glowPower).toFixed(3)})`);
    veilGrad.addColorStop(0.58, `rgba(232, 46, 8, ${Math.min(0.2, 0.12 * glowPower).toFixed(3)})`);
    veilGrad.addColorStop(1, "rgba(120, 8, 0, 0)");
    ctx.fillStyle = veilGrad;
    ctx.fill();

    this._traceSmoothClosedPath(ctx, corePts);
    ctx.strokeStyle = isErr
      ? `rgba(255, 72, 32, ${(0.2 + this.audioSmooth.level * 0.18).toFixed(3)})`
      : `rgba(255, 118, 38, ${(0.14 + this.cur.glow * 0.1 + this.audioSmooth.level * 0.16).toFixed(3)})`;
    ctx.lineWidth = this.lowPerf ? 3.5 : 5.5;
    ctx.stroke();
    ctx.restore();

    // 6. Sparse rising molten ember motes (disabled in low-perf mode)
    if (!this.lowPerf) {
      ctx.save();
      ctx.globalCompositeOperation = "lighter";
      for (const m of this.motes) {
        const orbit = m.angle + this.time * m.speed * 0.35;
        const radial = m.dist + Math.sin(this.time * 0.9 + m.phase) * 0.14 + this.audioSmooth.level * 0.16;
        const mx = cx + Math.cos(orbit) * baseRx * radial * 1.28;
        const my = cy + Math.sin(orbit) * baseRy * radial * 1.28 - (Math.sin(this.time * 0.7 + m.phase) + 1) * 10;
        const alpha = m.alpha * (0.35 + 0.65 * Math.abs(Math.sin(this.time * 1.2 + m.phase))) * glowPower;
        ctx.fillStyle = `rgba(255, 168, 72, ${Math.min(0.75, alpha).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(mx, my, m.size, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
  }
}
