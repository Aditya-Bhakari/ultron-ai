/**
 * ULTRON Audio & Two-Voice Engine.
 *
 * - Real microphone analysis via Web Audio API (AudioContext + AnalyserNode FFT).
 * - Optional real Web Audio acoustic pulse preview routed through AnalyserNode.
 * - Browser Web Speech API SpeechSynthesis (Professional & Command voice profiles)
 *   with honest boundary-event synchronization (since browsers do not expose
 *   SpeechSynthesis raw PCM buffers to AnalyserNode).
 * - Browser SpeechRecognition supporting EN-IN, HI-IN, MR-IN, DE-DE, KN-IN.
 */

const LANG_TO_LOCALE = {
  en: "en-IN",
  hi: "hi-IN",
  mr: "mr-IN",
  de: "de-DE",
  kn: "kn-IN",
};

export class UltronAudioEngine {
  constructor({ onBands, onSpeakingChange, onListeningChange, onTranscript, onStatus }) {
    this.onBands = onBands || (() => {});
    this.onSpeakingChange = onSpeakingChange || (() => {});
    this.onListeningChange = onListeningChange || (() => {});
    this.onTranscript = onTranscript || (() => {});
    this.onStatus = onStatus || (() => {});

    this.audioCtx = null;
    this.analyser = null;
    this.micStream = null;
    this.micSource = null;
    this.freqData = null;
    this.meterRaf = null;
    this.sourceMode = "idle"; // idle | mic | tts-boundary | audio-test

    this.voiceProfile = "professional";
    this.rate = 1.0;
    this.volume = 0.92;
    this.muted = false;
    this.preferredVoiceName = "";
    this.voices = [];
    this.ttsEnergy = 0;
    this.ttsDecayTimer = null;
    this.isSpeaking = false;
    this.isListening = false;
    this.recognition = null;
    this.activeTestStop = null;

    this._loadVoices();
    if ("speechSynthesis" in window) {
      window.speechSynthesis.addEventListener("voiceschanged", () => this._loadVoices());
    }
  }

  _loadVoices() {
    if (!("speechSynthesis" in window)) {
      this.voices = [];
      return;
    }
    this.voices = window.speechSynthesis.getVoices() || [];
  }

  getAvailableVoices() {
    return this.voices.map((v) => ({ name: v.name, lang: v.lang, default: v.default }));
  }

  applySettings({ profile, rate, volume, muted, voiceName }) {
    if (profile) this.voiceProfile = profile;
    if (typeof rate === "number") this.rate = Math.max(0.6, Math.min(1.6, rate));
    if (typeof volume === "number") this.volume = Math.max(0, Math.min(1, volume));
    if (typeof muted === "boolean") this.muted = muted;
    if (typeof voiceName === "string") this.preferredVoiceName = voiceName;
  }

  _ensureAudioContext() {
    if (!this.audioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) throw new Error("Web Audio API not supported in this browser.");
      this.audioCtx = new AC();
      this.analyser = this.audioCtx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.78;
      this.freqData = new Uint8Array(this.analyser.frequencyBinCount);
    }
    if (this.audioCtx.state === "suspended") {
      this.audioCtx.resume().catch(() => {});
    }
  }

  _startAnalyserLoop() {
    if (this.meterRaf !== null) return;
    const sample = () => {
      if (this.sourceMode === "mic" || this.sourceMode === "audio-test") {
        if (this.analyser && this.freqData) {
          this.analyser.getByteFrequencyData(this.freqData);
          const n = this.freqData.length;
          let sum = 0;
          let bass = 0;
          let mid = 0;
          let treble = 0;
          const bEnd = Math.floor(n * 0.18);
          const mEnd = Math.floor(n * 0.58);
          for (let i = 0; i < n; i++) {
            const v = this.freqData[i] / 255;
            sum += v * v;
            if (i < bEnd) bass += v;
            else if (i < mEnd) mid += v;
            else treble += v;
          }
          const level = Math.min(1, Math.sqrt(sum / n) * 2.1);
          this.onBands({
            level,
            bass: Math.min(1, (bass / Math.max(1, bEnd)) * 1.45),
            mid: Math.min(1, (mid / Math.max(1, mEnd - bEnd)) * 1.55),
            treble: Math.min(1, (treble / Math.max(1, n - mEnd)) * 1.9),
            active: level > 0.03,
            mode: this.sourceMode,
          });
        }
        this.meterRaf = requestAnimationFrame(sample);
      } else {
        this.meterRaf = null;
      }
    };
    this.meterRaf = requestAnimationFrame(sample);
  }

  async toggleMicrophone(language = "en") {
    if (this.isListening) {
      this.stopListening();
      return false;
    }
    this.stopSpeaking();

    const startedMic = await this._startMicAnalyser();
    const startedStt = this._startSpeechRecognition(language);
    if (!startedMic && !startedStt) {
      this.onStatus("Microphone unavailable or denied in this browser environment.");
      return false;
    }
    this.isListening = true;
    this.onListeningChange(true);
    this.onStatus(
      startedMic
        ? "Listening — real AnalyserNode FFT active"
        : "Listening — SpeechRecognition active (no FFT stream)"
    );
    return true;
  }

  async _startMicAnalyser() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return false;
    try {
      this._ensureAudioContext();
      this.micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      this.micSource = this.audioCtx.createMediaStreamSource(this.micStream);
      this.micSource.connect(this.analyser);
      this.sourceMode = "mic";
      this._startAnalyserLoop();
      return true;
    } catch {
      return false;
    }
  }

  _startSpeechRecognition(language = "en") {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return false;
    try {
      const rec = new SR();
      rec.lang = LANG_TO_LOCALE[language] || "en-IN";
      rec.continuous = false;
      rec.interimResults = true;
      rec.onresult = (event) => {
        let finalText = "";
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const chunk = event.results[i][0].transcript;
          if (event.results[i].isFinal) finalText += chunk;
          else interim += chunk;
        }
        this.onTranscript({ text: (finalText || interim).trim(), isFinal: Boolean(finalText) });
      };
      rec.onerror = (event) => {
        this.onStatus(`Speech recognition error: ${event.error}`);
      };
      rec.onend = () => {
        if (this.isListening) {
          this.stopListening();
        }
      };
      this.recognition = rec;
      rec.start();
      return true;
    } catch {
      return false;
    }
  }

  stopListening() {
    this.isListening = false;
    if (this.recognition) {
      try {
        this.recognition.stop();
      } catch {
        // ignore
      }
      this.recognition = null;
    }
    if (this.micSource) {
      try {
        this.micSource.disconnect();
      } catch {
        // ignore
      }
      this.micSource = null;
    }
    if (this.micStream) {
      this.micStream.getTracks().forEach((t) => t.stop());
      this.micStream = null;
    }
    if (this.sourceMode === "mic") this.sourceMode = "idle";
    this.onBands({ level: 0, bass: 0, mid: 0, treble: 0, active: false, mode: "idle" });
    this.onListeningChange(false);
    this.onStatus("Ready");
  }

  _pickSpeechVoice(language = "en") {
    if (!this.voices.length) this._loadVoices();
    if (this.preferredVoiceName) {
      const exact = this.voices.find((v) => v.name === this.preferredVoiceName);
      if (exact) return exact;
    }
    const prefix = (LANG_TO_LOCALE[language] || "en").slice(0, 2);
    const matching = this.voices.filter((v) => v.lang.toLowerCase().startsWith(prefix));
    const pool = matching.length ? matching : this.voices;
    if (!pool.length) return null;

    if (this.voiceProfile === "command") {
      const deepHint = pool.find((v) => /david|mark|rishi|daniel|george|male|deep/i.test(v.name));
      return deepHint || pool[pool.length - 1];
    }
    const cleanHint = pool.find((v) => /google|natural|aria|samantha|neerja|prabhat|english/i.test(v.name));
    return cleanHint || pool[0];
  }

  _stripMarkdownForSpeech(text) {
    return (text || "")
      .replace(/```[\s\S]*?```/g, " code block omitted. ")
      .replace(/[*_`>#\[\]]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 900);
  }

  speak(text, language = "en") {
    if (this.muted) {
      this.onStatus("Audio muted");
      return false;
    }
    if (!("speechSynthesis" in window)) {
      this.onStatus("SpeechSynthesis unavailable in this browser");
      return false;
    }
    this.stopSpeaking();

    const clean = this._stripMarkdownForSpeech(text);
    if (!clean) return false;

    const utter = new SpeechSynthesisUtterance(clean);
    const profilePitch = this.voiceProfile === "command" ? 0.78 : 1.0;
    const profileRate = this.voiceProfile === "command" ? 0.88 : 1.0;
    utter.pitch = profilePitch;
    utter.rate = Math.max(0.6, Math.min(1.5, this.rate * profileRate));
    utter.volume = this.volume;
    utter.lang = LANG_TO_LOCALE[language] || "en-IN";
    const chosen = this._pickSpeechVoice(language);
    if (chosen) utter.voice = chosen;

    utter.onstart = () => {
      this.isSpeaking = true;
      this.sourceMode = "tts-boundary";
      this.onSpeakingChange(true);
      this.onStatus(`Speaking (${this.voiceProfile}) — utterance boundary sync`);
      this._pulseTtsEnvelope(0.55);
      this._startTtsDecay();
    };

    utter.onboundary = (evt) => {
      // Real word/syllable boundary peak (honest Web Speech API sync)
      const weight = evt.name === "sentence" ? 0.88 : 0.45 + Math.min(0.45, (evt.charLength || 4) / 14);
      this._pulseTtsEnvelope(weight);
    };

    const done = () => {
      this._stopTtsDecay();
      this.isSpeaking = false;
      if (this.sourceMode === "tts-boundary") this.sourceMode = "idle";
      this.onBands({ level: 0, bass: 0, mid: 0, treble: 0, active: false, mode: "idle" });
      this.onSpeakingChange(false);
      this.onStatus("Ready");
    };
    utter.onend = done;
    utter.onerror = done;

    window.speechSynthesis.speak(utter);
    return true;
  }

  _pulseTtsEnvelope(peak) {
    this.ttsEnergy = Math.max(this.ttsEnergy, peak);
    const bass = this.voiceProfile === "command" ? this.ttsEnergy * 0.95 : this.ttsEnergy * 0.65;
    const mid = this.ttsEnergy * 0.85;
    const treble = this.voiceProfile === "command" ? this.ttsEnergy * 0.48 : this.ttsEnergy * 0.72;
    this.onBands({
      level: this.ttsEnergy,
      bass,
      mid,
      treble,
      active: this.ttsEnergy > 0.05,
      mode: "tts-boundary",
    });
  }

  _startTtsDecay() {
    this._stopTtsDecay();
    this.ttsDecayTimer = setInterval(() => {
      if (!this.isSpeaking) {
        this._stopTtsDecay();
        return;
      }
      this.ttsEnergy = Math.max(0.18, this.ttsEnergy * 0.82);
      this._pulseTtsEnvelope(this.ttsEnergy);
    }, 85);
  }

  _stopTtsDecay() {
    if (this.ttsDecayTimer) {
      clearInterval(this.ttsDecayTimer);
      this.ttsDecayTimer = null;
    }
  }

  /**
   * Real Web Audio API synthesized harmonic sweep routed directly into AnalyserNode
   * so Aditya can verify true FFT-driven SPEAKING plasma deformation anytime.
   */
  playAcousticFftTest() {
    this.stopSpeaking();
    this._ensureAudioContext();
    const ctx = this.audioCtx;
    const now = ctx.currentTime;

    const oscA = ctx.createOscillator();
    const oscB = ctx.createOscillator();
    const lfo = ctx.createOscillator();
    const lfoGain = ctx.createGain();
    const masterGain = ctx.createGain();

    const baseFreq = this.voiceProfile === "command" ? 112 : 196;
    oscA.type = "triangle";
    oscA.frequency.setValueAtTime(baseFreq, now);
    oscA.frequency.exponentialRampToValueAtTime(baseFreq * 1.45, now + 0.9);
    oscA.frequency.exponentialRampToValueAtTime(baseFreq * 0.88, now + 1.8);

    oscB.type = "sine";
    oscB.frequency.setValueAtTime(baseFreq * 2.02, now);

    lfo.frequency.setValueAtTime(4.2, now);
    lfoGain.gain.setValueAtTime(0.18, now);
    lfo.connect(lfoGain);
    lfoGain.connect(masterGain.gain);

    masterGain.gain.setValueAtTime(0.001, now);
    masterGain.gain.linearRampToValueAtTime(this.muted ? 0.0 : 0.2 * this.volume, now + 0.14);
    masterGain.gain.linearRampToValueAtTime(this.muted ? 0.0 : 0.28 * this.volume, now + 1.0);
    masterGain.gain.exponentialRampToValueAtTime(0.001, now + 2.0);

    oscA.connect(masterGain);
    oscB.connect(masterGain);
    masterGain.connect(this.analyser);
    this.analyser.connect(ctx.destination);

    this.isSpeaking = true;
    this.sourceMode = "audio-test";
    this.onSpeakingChange(true);
    this.onStatus(`Acoustic FFT test (${this.voiceProfile}) — live AnalyserNode`);
    this._startAnalyserLoop();

    const cleanup = () => {
      try {
        oscA.stop();
        oscB.stop();
        lfo.stop();
        masterGain.disconnect();
        this.analyser.disconnect();
      } catch {
        // already stopped
      }
      this.activeTestStop = null;
      this.isSpeaking = false;
      if (this.sourceMode === "audio-test") this.sourceMode = "idle";
      this.onBands({ level: 0, bass: 0, mid: 0, treble: 0, active: false, mode: "idle" });
      this.onSpeakingChange(false);
      this.onStatus("Ready");
    };

    this.activeTestStop = cleanup;
    oscA.start(now);
    oscB.start(now);
    lfo.start(now);
    oscA.onended = cleanup;
    oscA.stop(now + 2.05);
    oscB.stop(now + 2.05);
    lfo.stop(now + 2.05);
  }

  stopSpeaking() {
    if (this.activeTestStop) {
      this.activeTestStop();
    }
    this._stopTtsDecay();
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
    this.isSpeaking = false;
    if (this.sourceMode === "tts-boundary") this.sourceMode = "idle";
    this.onBands({ level: 0, bass: 0, mid: 0, treble: 0, active: false, mode: "idle" });
    this.onSpeakingChange(false);
  }
}
