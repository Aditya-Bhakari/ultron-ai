/**
 * PROJECT ULTRON — Main Frontend Controller (v1.0 Complete Polish).
 * Connects all 10 dashboard views, OrganicPlasmaCore, UltronAudioEngine, and FastAPI backend.
 * Zero inline JS handlers (CSP compliant); zero fake integrations.
 */

import { api } from "/js/api.js";
import { UltronAudioEngine } from "/js/audio.js";
import { OrganicPlasmaCore, PLASMA_STATES } from "/js/plasma.js";
import { state } from "/js/state.js";
import { NAV_ITEMS, escapeHtml, formatBytes, formatTimeShort, renderSafeMarkdown, toast } from "/js/ui.js";

let activePlasma = null;
let lastAudioBands = { level: 0, bass: 0, mid: 0, treble: 0, active: false };
let errorResetTimer = null;
let memSearchTimer = null;
let docSearchTimer = null;
let clearHistoryArmed = false;

const audio = new UltronAudioEngine({
  onBands: (bands) => {
    lastAudioBands = bands;
    if (activePlasma) activePlasma.setAudioBands(bands);
    updateAudioMeters(bands);
    state.audioMode = bands.mode || "idle";
  },
  onSpeakingChange: (speaking) => {
    if (speaking) {
      setPlasmaState(PLASMA_STATES.SPEAKING);
    } else if (!state.isGenerating && !audio.isListening) {
      setPlasmaState(PLASMA_STATES.SILENT);
      setTimeout(() => {
        if (!audio.isSpeaking && !audio.isListening && !state.isGenerating) {
          setPlasmaState(PLASMA_STATES.IDLE);
        }
      }, 450);
    }
  },
  onListeningChange: (listening) => {
    document.querySelectorAll("[data-mic-toggle]").forEach((btn) => btn.classList.toggle("active", listening));
    if (listening) {
      setPlasmaState(PLASMA_STATES.LISTENING);
    } else if (!audio.isSpeaking && !state.isGenerating) {
      setPlasmaState(PLASMA_STATES.IDLE);
    }
  },
  onTranscript: ({ text, isFinal }) => {
    const input = document.getElementById("composer-input");
    if (input && text) input.value = text;
    if (isFinal && text) {
      audio.stopListening();
      handleSendMessage(text, true);
    }
  },
  onStatus: (msg) => {
    state.audioStatus = msg;
    const badge = document.getElementById("rail-voice-mode");
    if (badge) badge.textContent = msg.slice(0, 18);
    const sub = document.getElementById("plasma-substatus");
    if (sub && state.view !== "chat") sub.textContent = msg;
  },
});

function setPlasmaState(nextState, subText) {
  state.plasmaState = nextState;
  if (activePlasma) activePlasma.setState(nextState);
  const railAct = document.getElementById("rail-activity");
  if (railAct) railAct.textContent = nextState;
  const label = document.getElementById("plasma-state-line");
  if (label) label.textContent = nextState.replace("_", " ");
  if (subText) {
    const sub = document.getElementById("plasma-substatus");
    if (sub) sub.textContent = subText;
  }
  document.querySelectorAll("[data-state-preview]").forEach((el) => {
    el.classList.toggle("active", el.dataset.statePreview === nextState);
  });
}

function mountPlasma(canvasId) {
  if (activePlasma) {
    activePlasma.destroy();
    activePlasma = null;
  }
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  activePlasma = new OrganicPlasmaCore(canvas, {
    lowPerf: state.settings.low_perf_mode,
    staticMode: state.settings.plasma_static_mode,
    intensity: state.settings.plasma_intensity,
  });
  activePlasma.setState(state.plasmaState);
  activePlasma.setAudioBands(lastAudioBands);
}

function updateAudioMeters({ level = 0, bass = 0, mid = 0, treble = 0 }) {
  const map = [
    ["amp", level],
    ["bass", bass],
    ["mid", mid],
    ["treble", treble],
  ];
  for (const [k, v] of map) {
    const pct = Math.round(Math.min(1, Math.max(0, v)) * 100);
    const bar = document.getElementById(`meter-${k}`);
    const val = document.getElementById(`meter-${k}-val`);
    if (bar) bar.style.width = `${pct}%`;
    if (val) val.textContent = `${pct}%`;
  }
}

function flashPlasmaError(message) {
  setPlasmaState(PLASMA_STATES.ERROR, message);
  if (errorResetTimer) clearTimeout(errorResetTimer);
  errorResetTimer = setTimeout(() => {
    if (!audio.isListening && !audio.isSpeaking && !state.isGenerating) {
      setPlasmaState(PLASMA_STATES.IDLE, "Ready");
    }
  }, 3200);
}

function updateClock() {
  const el = document.getElementById("topbar-clock");
  if (!el) return;
  el.textContent =
    new Date().toLocaleTimeString("en-IN", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    }) + " IST";
}

function getGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning, Aditya";
  if (hour < 17) return "Good afternoon, Aditya";
  return "Good evening, Aditya";
}

async function copyText(text, label = "Copied") {
  try {
    await navigator.clipboard.writeText(text);
    toast(label, "ok");
  } catch {
    toast("Clipboard copy unavailable in this browser context", "error");
  }
}

/* ==================== BOOTSTRAP & SYNC ==================== */

async function bootstrap() {
  renderNav();
  bindShellControls();
  updateClock();
  setInterval(updateClock, 1000);

  try {
    const authData = await api.get("/api/auth/status");
    state.auth = authData;
    if (!authData.authenticated) {
      document.getElementById("lock-screen").hidden = false;
      return;
    }
    document.getElementById("lock-screen").hidden = true;
    await loadCoreData();
    renderCurrentView();
  } catch (err) {
    toast(`Initialization warning: ${err.message}`, "error");
    renderCurrentView();
  }
}

async function loadCoreData() {
  const [sys, cfg, convs, projects, tasks, models] = await Promise.all([
    api.get("/api/system/status"),
    api.get("/api/settings"),
    api.get("/api/conversations"),
    api.get("/api/projects"),
    api.get("/api/tasks"),
    api.get("/api/models"),
  ]);
  state.system = sys;
  state.settings = { ...state.settings, ...cfg.settings };
  state.voiceProfiles = cfg.voice_profiles || [];
  state.conversations = convs.conversations || [];
  state.projects = projects.projects || [];
  state.tasks = tasks.tasks || [];
  state.taskStats = tasks.stats || state.taskStats;
  state.modelsOverview = models;

  if (!state.activeConversationId && state.conversations.length) {
    state.activeConversationId = state.conversations[0].id;
    const msgRes = await api.get(`/api/conversations/${state.activeConversationId}/messages`);
    state.messages = msgRes.messages || [];
  }

  applySettingsToDom();
  updateRightRail();
  renderHistoryList();
}

function applySettingsToDom() {
  document.body.classList.toggle("low-perf", Boolean(state.settings.low_perf_mode));
  if (activePlasma) {
    activePlasma.setLowPerf(state.settings.low_perf_mode);
    activePlasma.setStaticMode(state.settings.plasma_static_mode);
    activePlasma.setIntensity(state.settings.plasma_intensity);
  }
  audio.applySettings({
    profile: state.settings.voice_profile,
    rate: state.settings.voice_rate,
    volume: state.settings.voice_volume,
    muted: state.settings.voice_muted,
    voiceName: state.settings.voice_name,
  });

  document.getElementById("seg-voice-prof")?.classList.toggle("active", state.settings.voice_profile === "professional");
  document.getElementById("seg-voice-cmd")?.classList.toggle("active", state.settings.voice_profile === "command");
  const muteBtn = document.getElementById("btn-rail-mute");
  if (muteBtn) muteBtn.textContent = state.settings.voice_muted ? "Unmute" : "Mute";
  const perfBadge = document.getElementById("rail-perf-badge");
  if (perfBadge) {
    perfBadge.textContent = state.settings.plasma_static_mode
      ? "Static"
      : state.settings.low_perf_mode
      ? "Low-Perf"
      : "Full FX";
    perfBadge.className = `badge ${state.settings.low_perf_mode || state.settings.plasma_static_mode ? "badge-ok" : "badge-ember"}`;
  }
}

function updateRightRail() {
  const sys = state.system;
  if (!sys) return;
  const route = sys.active_route;
  document.getElementById("rail-provider").textContent = route.provider;
  document.getElementById("rail-model").textContent = route.model;

  const connBadge = document.getElementById("rail-conn-badge");
  const topBadge = document.getElementById("topbar-route-badge");
  if (route.is_offline_core) {
    connBadge.textContent = "Offline Core";
    connBadge.className = "badge badge-warn";
    topBadge.innerHTML = `<span class="status-dot"></span>Offline Core`;
    topBadge.className = "badge badge-warn";
  } else {
    connBadge.textContent = "Connected";
    connBadge.className = "badge badge-ok";
    topBadge.innerHTML = `<span class="status-dot"></span>${escapeHtml(route.provider)}`;
    topBadge.className = "badge badge-ok";
  }

  document.getElementById("rail-ram").textContent = sys.host.backend_rss_mb ? `${sys.host.backend_rss_mb} MB` : "N/A";
  document.getElementById("rail-db").textContent = `${sys.host.db_size_kb} KB`;
  document.getElementById("rail-tasks").textContent = String(sys.counts.open_tasks);
  document.getElementById("rail-memories").textContent = String(sys.counts.memories);
  const ct = document.getElementById("rail-current-task");
  if (ct) {
    ct.textContent = sys.current_task
      ? `${sys.current_task.title}${sys.current_task.due_date ? " (due " + sys.current_task.due_date + ")" : ""}`
      : "No open tasks";
  }

  const stopBtn = document.getElementById("btn-emergency-stop");
  const stopBadge = document.getElementById("rail-stop-badge");
  if (sys.emergency_stop) {
    stopBtn.textContent = "Resume Tools (STOP ACTIVE)";
    stopBtn.classList.add("armed");
    stopBadge.textContent = "STOPPED";
    stopBadge.className = "badge badge-danger";
  } else {
    stopBtn.textContent = "Emergency Stop Tools";
    stopBtn.classList.remove("armed");
    stopBadge.textContent = "Guarded";
    stopBadge.className = "badge badge-ok";
  }
}

async function refreshSystemStatus() {
  try {
    state.system = await api.get("/api/system/status");
    updateRightRail();
  } catch {
    // ignore transient refresh failure
  }
}

/* ==================== SHELL & NAV ==================== */

function renderNav() {
  const nav = document.getElementById("primary-nav");
  nav.innerHTML = NAV_ITEMS.map(
    (item) => `
      <button class="nav-item ${state.view === item.id ? "active" : ""}" data-nav="${item.id}" type="button">
        ${item.icon}
        <span>${escapeHtml(item.label)}</span>
      </button>
    `
  ).join("");
  nav.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchView(btn.dataset.nav);
      closeDrawers();
    });
  });
}

function renderHistoryList(filterText = "") {
  const list = document.getElementById("history-list");
  if (!list) return;
  const q = filterText.trim().toLowerCase();
  const rows = state.conversations.filter((c) => !q || c.title.toLowerCase().includes(q));
  if (!rows.length) {
    list.innerHTML = `<div style="padding:8px;font-size:12px;color:var(--text-muted);">No matching conversations.</div>`;
    return;
  }
  list.innerHTML = rows
    .map(
      (c) => `
        <div class="history-row ${c.id === state.activeConversationId ? "active" : ""}">
          <button class="history-btn" data-open-conv="${escapeHtml(c.id)}" type="button" title="${escapeHtml(c.title)}">
            ${c.pinned ? "★ " : ""}${escapeHtml(c.title)}
          </button>
          <button class="history-del" data-pin-conv="${escapeHtml(c.id)}" data-pinned="${c.pinned ? "1" : "0"}" type="button" title="${c.pinned ? "Unpin" : "Pin"}" aria-label="Pin chat">★</button>
          <button class="history-del" data-del-conv="${escapeHtml(c.id)}" type="button" title="Delete chat" aria-label="Delete chat">×</button>
        </div>
      `
    )
    .join("");

  list.querySelectorAll("[data-open-conv]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await openConversation(btn.dataset.openConv);
      switchView("chat");
      closeDrawers();
    });
  });
  list.querySelectorAll("[data-pin-conv]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const nextPin = btn.dataset.pinned !== "1";
      try {
        await api.patch(`/api/conversations/${btn.dataset.pinConv}`, { pinned: nextPin });
        const convs = await api.get("/api/conversations");
        state.conversations = convs.conversations || [];
        renderHistoryList(document.getElementById("history-search")?.value || "");
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
  list.querySelectorAll("[data-del-conv]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        await api.del(`/api/conversations/${btn.dataset.delConv}`);
        state.conversations = state.conversations.filter((c) => c.id !== btn.dataset.delConv);
        if (state.activeConversationId === btn.dataset.delConv) {
          state.activeConversationId = state.conversations[0]?.id || null;
          state.messages = [];
          if (state.activeConversationId) {
            const res = await api.get(`/api/conversations/${state.activeConversationId}/messages`);
            state.messages = res.messages || [];
          }
        }
        renderHistoryList(document.getElementById("history-search")?.value || "");
        if (state.view === "chat") renderChatView();
        refreshSystemStatus();
        toast("Conversation deleted", "ok");
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}

function closeDrawers() {
  const shell = document.getElementById("app-shell");
  shell.classList.remove("open-left", "open-right");
}

function bindShellControls() {
  document.getElementById("btn-toggle-left").addEventListener("click", () => {
    document.getElementById("app-shell").classList.toggle("open-left");
  });
  document.getElementById("btn-toggle-right").addEventListener("click", () => {
    document.getElementById("app-shell").classList.toggle("open-right");
  });
  document.getElementById("drawer-backdrop").addEventListener("click", closeDrawers);

  document.getElementById("btn-immersive").addEventListener("click", () => {
    state.immersive = !state.immersive;
    document.getElementById("app-shell").classList.toggle("immersive", state.immersive);
    setTimeout(() => activePlasma?.resize(), 220);
  });

  document.getElementById("btn-new-chat").addEventListener("click", async () => {
    try {
      const res = await api.post("/api/conversations", {
        title: "New Conversation",
        language: state.settings.preferred_language,
      });
      state.conversations.unshift(res.conversation);
      state.activeConversationId = res.conversation.id;
      state.messages = [];
      renderHistoryList();
      switchView("chat");
      closeDrawers();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("history-search").addEventListener("input", (e) => {
    renderHistoryList(e.target.value);
  });

  document.getElementById("btn-rail-models").addEventListener("click", () => switchView("models"));

  document.getElementById("seg-voice-prof").addEventListener("click", () => saveSettings({ voice_profile: "professional" }));
  document.getElementById("seg-voice-cmd").addEventListener("click", () => saveSettings({ voice_profile: "command" }));
  document.getElementById("btn-rail-mute").addEventListener("click", () => {
    const nextMuted = !state.settings.voice_muted;
    if (nextMuted) audio.stopSpeaking();
    saveSettings({ voice_muted: nextMuted });
  });
  document.getElementById("btn-rail-stop-voice").addEventListener("click", () => {
    audio.stopSpeaking();
    toast("Speech stopped");
  });

  document.getElementById("btn-emergency-stop").addEventListener("click", async () => {
    const next = !state.system?.emergency_stop;
    try {
      await api.post("/api/tools/emergency-stop", { active: next });
      await refreshSystemStatus();
      if (state.view === "security") await renderSecurityView();
      toast(next ? "EMERGENCY STOP engaged — tools disabled." : "Emergency stop cleared.", next ? "error" : "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("lock-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pass = document.getElementById("lock-passphrase").value;
    const errEl = document.getElementById("lock-error");
    errEl.textContent = "";
    try {
      await api.post("/api/auth/login", { passphrase: pass });
      document.getElementById("lock-passphrase").value = "";
      document.getElementById("lock-screen").hidden = true;
      state.auth.authenticated = true;
      await loadCoreData();
      renderCurrentView();
      toast("ULTRON unlocked", "ok");
    } catch (err) {
      errEl.textContent = err.message;
    }
  });

  // Keyboard shortcuts: Ctrl/Cmd+K focuses input; Esc stops speech / closes drawers
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      const input = document.getElementById("composer-input");
      if (input) {
        e.preventDefault();
        input.focus();
      }
    } else if (e.key === "Escape") {
      closeDrawers();
      if (audio.isSpeaking) audio.stopSpeaking();
    }
  });
}

async function saveSettings(patch) {
  try {
    const res = await api.patch("/api/settings", patch);
    state.settings = { ...state.settings, ...res.settings };
    applySettingsToDom();
    if (state.view === "settings") renderSettingsView();
    if (state.view === "voice") renderVoiceView();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function openConversation(convId) {
  try {
    const res = await api.get(`/api/conversations/${convId}/messages`);
    state.activeConversationId = convId;
    state.messages = res.messages || [];
    renderHistoryList(document.getElementById("history-search")?.value || "");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function switchView(viewId) {
  state.view = viewId;
  clearHistoryArmed = false;
  renderNav();
  const meta = NAV_ITEMS.find((n) => n.id === viewId);
  document.getElementById("stage-heading").textContent = meta ? meta.label : "ULTRON";
  await renderCurrentView();
}

async function renderCurrentView() {
  switch (state.view) {
    case "home":
      renderHomeView();
      break;
    case "chat":
      renderChatView();
      break;
    case "voice":
      renderVoiceView();
      break;
    case "models":
      await renderModelsView();
      break;
    case "memory":
      await renderMemoryView();
      break;
    case "projects":
      await renderProjectsView();
      break;
    case "documents":
      await renderDocumentsView();
      break;
    case "tasks":
      await renderTasksView();
      break;
    case "settings":
      renderSettingsView();
      break;
    case "security":
      await renderSecurityView();
      break;
    default:
      renderHomeView();
  }
}

/* ==================== COMPOSER & CHAT LOGIC ==================== */

function composerMarkup(placeholder = "Message ULTRON in English, Hindi, or Marathi...") {
  return `
    <div class="composer-bar">
      <button class="icon-btn ${audio.isListening ? "active" : ""}" data-mic-toggle type="button" title="Voice input" aria-label="Toggle microphone">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3"/></svg>
      </button>
      <input id="composer-input" class="composer-input" type="text" placeholder="${escapeHtml(placeholder)}" autocomplete="off" />
      <button id="btn-stop-gen" class="icon-btn" type="button" title="Stop speaking / abort request" aria-label="Stop speaking or generation">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
      </button>
      <button id="btn-send-msg" class="btn btn-primary btn-sm" type="button" ${state.isGenerating ? "disabled" : ""}>Send</button>
    </div>
  `;
}

function bindComposer() {
  const input = document.getElementById("composer-input");
  const sendBtn = document.getElementById("btn-send-msg");
  const stopBtn = document.getElementById("btn-stop-gen");
  const micBtn = document.querySelector("[data-mic-toggle]");

  if (sendBtn && input) {
    sendBtn.addEventListener("click", () => handleSendMessage(input.value, state.settings.auto_speak));
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSendMessage(input.value, state.settings.auto_speak);
      }
    });
  }
  if (stopBtn) {
    stopBtn.addEventListener("click", () => {
      if (state.abortController) {
        state.abortController.abort();
        state.abortController = null;
      }
      state.isGenerating = false;
      audio.stopSpeaking();
      setPlasmaState(PLASMA_STATES.SILENT, "Stopped");
      if (state.view === "chat") renderChatView();
    });
  }
  if (micBtn) {
    micBtn.addEventListener("click", () => audio.toggleMicrophone(state.settings.preferred_language));
  }
}

async function handleSendMessage(rawText, speakReply = false) {
  const text = (rawText || "").trim();
  if (!text || state.isGenerating) return;

  const input = document.getElementById("composer-input");
  if (input) input.value = "";

  state.isGenerating = true;
  state.abortController = new AbortController();
  setPlasmaState(PLASMA_STATES.THINKING, "Retrieving memory & processing...");

  if (state.view === "home") {
    state.view = "chat";
    renderNav();
    document.getElementById("stage-heading").textContent = "AI Chat";
  }

  state.messages.push({
    id: "temp-user",
    role: "user",
    content: text,
    created_at: new Date().toISOString(),
  });
  if (state.view === "chat") renderChatView(true);

  try {
    const res = await api.post(
      "/api/chat",
      {
        conversation_id: state.activeConversationId,
        message: text,
        language: state.settings.preferred_language,
        provider: state.chatProviderOverride || undefined,
        model: state.chatModelOverride || undefined,
      },
      { signal: state.abortController.signal }
    );
    state.abortController = null;
    state.activeConversationId = res.conversation.id;

    state.messages = state.messages.filter((m) => m.id !== "temp-user");
    state.messages.push(res.user_message, res.assistant_message);

    const convs = await api.get("/api/conversations");
    state.conversations = convs.conversations || [];
    renderHistoryList(document.getElementById("history-search")?.value || "");

    state.isGenerating = false;
    if (state.view === "chat") renderChatView(true);
    if (speakReply || state.view === "voice") {
      audio.speak(res.assistant_message.content, state.settings.preferred_language);
    } else {
      setPlasmaState(PLASMA_STATES.IDLE, "Ready");
    }
    refreshSystemStatus();
  } catch (err) {
    state.abortController = null;
    state.isGenerating = false;
    state.messages = state.messages.filter((m) => m.id !== "temp-user");
    if (err.name === "AbortError") {
      if (state.view === "chat") renderChatView();
      toast("Generation canceled");
      return;
    }
    if (state.view === "chat") renderChatView();
    flashPlasmaError(err.message);
    toast(err.message, "error");
  }
}

/* ==================== VIEW 1: HOME ==================== */

function renderHomeView() {
  const c = document.getElementById("view-container");
  const openTasks = state.tasks.filter((t) => !t.completed);
  const topTask = openTasks[0]?.title || "All tasks completed";
  const states = Object.keys(PLASMA_STATES);

  c.innerHTML = `
    <div class="hero-view">
      <div class="hero-greeting">
        <h1>${escapeHtml(getGreeting())}</h1>
        <p>More than an assistant. An intelligent system built around its owner.</p>
      </div>

      <div class="plasma-stage">
        <canvas id="plasma-canvas-home" class="plasma-canvas" aria-label="ULTRON organic plasma core"></canvas>
        <div class="plasma-caption">
          <div class="plasma-wordmark">ULTRON</div>
          <div id="plasma-state-line" class="plasma-state-line">${escapeHtml(state.plasmaState.replace("_", " "))}</div>
          <div id="plasma-substatus" class="plasma-substatus">${escapeHtml(state.audioStatus)}</div>
          <div class="state-preview-row" aria-label="Preview plasma states">
            ${states
              .map(
                (st) =>
                  `<button class="state-chip ${state.plasmaState === st ? "active" : ""}" data-state-preview="${st}" type="button">${st.replace("_", " ")}</button>`
              )
              .join("")}
          </div>
        </div>
      </div>

      <div class="home-strip">
        <button class="mini-card" data-jump="projects" type="button">
          <div class="mini-card-label">Active Projects</div>
          <div class="mini-card-val">${state.projects.length} tracked</div>
          <div class="mini-card-sub">CosmoSpend · System Tracker · Automatic Barrier Gate</div>
        </button>
        <button class="mini-card" data-jump="tasks" type="button">
          <div class="mini-card-label">Today's Focus</div>
          <div class="mini-card-val">${openTasks.length} open task${openTasks.length === 1 ? "" : "s"}</div>
          <div class="mini-card-sub">${escapeHtml(topTask)}</div>
        </button>
        <button class="mini-card" data-jump="models" type="button">
          <div class="mini-card-label">AI Brain</div>
          <div class="mini-card-val">${state.system?.active_route?.is_offline_core ? "Offline Core" : escapeHtml(state.system?.active_route?.provider || "Local")}</div>
          <div class="mini-card-sub">${state.system?.active_route?.is_offline_core ? "Add GEMINI_API_KEY in .env for cloud LLM" : escapeHtml(state.system?.active_route?.model || "")}</div>
        </button>
      </div>

      <div class="composer-dock">
        <div class="prompt-suggestions">
          <button class="suggestion-btn" data-prompt="Summarize my current projects" type="button">Summarize my projects</button>
          <button class="suggestion-btn" data-prompt="Help me improve CosmoSpend" type="button">Improve CosmoSpend</button>
          <button class="suggestion-btn" data-prompt="What should I learn next?" type="button">What should I learn next?</button>
          <button class="suggestion-btn" data-prompt="Explain Python loops in teaching mode" type="button">Teach Python loops</button>
        </div>
        ${composerMarkup()}
      </div>
    </div>
  `;

  mountPlasma("plasma-canvas-home");
  bindComposer();

  c.querySelectorAll("[data-state-preview]").forEach((btn) => {
    btn.addEventListener("click", () => {
      setPlasmaState(btn.dataset.statePreview, `Previewing ${btn.dataset.statePreview} state`);
    });
  });
  c.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.jump));
  });
  c.querySelectorAll("[data-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => handleSendMessage(btn.dataset.prompt, state.settings.auto_speak));
  });
}

/* ==================== VIEW 2: AI CHAT ==================== */

function renderChatView(scrollToLatestUser = false) {
  const c = document.getElementById("view-container");
  const activeConv = state.conversations.find((cv) => cv.id === state.activeConversationId);
  const providers = state.modelsOverview?.providers || [];

  c.innerHTML = `
    <div class="chat-view">
      <div class="chat-header-strip">
        <canvas id="plasma-canvas-chat" class="plasma-canvas compact" aria-label="ULTRON status core"></canvas>
        <div style="min-width:0;flex:1;">
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="font-family:var(--font-display);font-weight:600;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(activeConv?.title || "New Conversation")}</span>
            ${
              activeConv
                ? `<button id="btn-rename-conv" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10px;" type="button">Rename</button>`
                : ""
            }
          </div>
          <div id="plasma-state-line" class="plasma-state-line" style="font-size:10px;">${escapeHtml(state.plasmaState.replace("_", " "))}</div>
        </div>
        <select id="chat-provider-override" class="select" style="width:auto;padding:5px 8px;font-size:11.5px;" aria-label="Model override">
          <option value="" ${!state.chatProviderOverride ? "selected" : ""}>Auto / Default</option>
          ${providers
            .map(
              (p) =>
                `<option value="${escapeHtml(p.id)}" ${state.chatProviderOverride === p.id ? "selected" : ""}>${escapeHtml(p.id)}${p.configured ? "" : " (unset)"}</option>`
            )
            .join("")}
        </select>
        <select id="chat-lang-select" class="select" style="width:auto;padding:5px 8px;font-size:11.5px;" aria-label="Response language">
          <option value="en" ${state.settings.preferred_language === "en" ? "selected" : ""}>EN</option>
          <option value="hi" ${state.settings.preferred_language === "hi" ? "selected" : ""}>HI</option>
          <option value="mr" ${state.settings.preferred_language === "mr" ? "selected" : ""}>MR</option>
          <option value="de" ${state.settings.preferred_language === "de" ? "selected" : ""}>DE</option>
        </select>
      </div>

      <div id="chat-messages" class="chat-messages">
        ${
          state.messages.length
            ? state.messages
                .map((m, idx) => {
                  const isLastUser = m.role === "user" && idx >= state.messages.length - 2;
                  const anchorAttr = isLastUser ? `id="latest-user-anchor"` : "";
                  if (m.role === "user") {
                    return `
                      <div ${anchorAttr} class="msg-bubble msg-user">
                        <div class="msg-content">${escapeHtml(m.content)}</div>
                        ${
                          m.id !== "temp-user"
                            ? `<div class="msg-meta" style="border-top-color:rgba(255,255,255,0.08);margin-top:6px;padding-top:4px;justify-content:flex-end;">
                                <button class="btn btn-ghost btn-sm" style="padding:1px 6px;font-size:10px;" data-copy-msg="${escapeHtml(m.id)}" type="button">Copy</button>
                                <button class="btn btn-ghost btn-sm" style="padding:1px 6px;font-size:10px;" data-del-msg="${escapeHtml(m.id)}" type="button">Delete</button>
                              </div>`
                            : ""
                        }
                      </div>`;
                  }
                  const badge = m.is_offline_core
                    ? `<span class="badge badge-warn">Offline Core</span>`
                    : `<span class="badge badge-ok">${escapeHtml(m.provider)} · ${escapeHtml(m.model)}</span>`;
                  const memNote = m.memories_used?.length ? `<span>Memory: ${m.memories_used.length}</span>` : "";
                  const docNote = m.docs_used?.length ? `<span>Docs: ${m.docs_used.length}</span>` : "";
                  const lat = m.latency_ms ? `<span>${m.latency_ms} ms</span>` : "";
                  return `
                    <div class="msg-bubble msg-assistant">
                      <div class="msg-content">${renderSafeMarkdown(m.content)}</div>
                      <div class="msg-meta">
                        ${badge} ${memNote} ${docNote} ${lat}
                        <span style="margin-left:auto;display:inline-flex;gap:4px;">
                          <button class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10px;" data-speak-msg="${escapeHtml(m.id)}" type="button">Speak</button>
                          <button class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10px;" data-copy-msg="${escapeHtml(m.id)}" type="button">Copy</button>
                          <button class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10px;" data-del-msg="${escapeHtml(m.id)}" type="button">Delete</button>
                        </span>
                      </div>
                    </div>
                  `;
                })
                .join("")
            : `<div style="margin:auto;text-align:center;color:var(--text-muted);font-size:13px;">Start speaking or type a message below.</div>`
        }
        ${state.isGenerating ? `<div class="msg-bubble msg-assistant" style="color:var(--text-secondary);">Analyzing owner memory &amp; composing reply...</div>` : ""}
      </div>

      <div class="chat-footer">
        <div class="composer-dock">${composerMarkup()}</div>
      </div>
    </div>
  `;

  mountPlasma("plasma-canvas-chat");
  bindComposer();

  const scroller = document.getElementById("chat-messages");
  const anchor = document.getElementById("latest-user-anchor");
  if (scroller) {
    if (scrollToLatestUser && anchor) {
      requestAnimationFrame(() => {
        const delta = anchor.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
        scroller.scrollTop = Math.max(0, scroller.scrollTop + delta - 18);
      });
    } else {
      scroller.scrollTop = scroller.scrollHeight;
    }
  }

  document.getElementById("chat-lang-select").addEventListener("change", (e) => {
    saveSettings({ preferred_language: e.target.value });
  });
  document.getElementById("chat-provider-override").addEventListener("change", (e) => {
    state.chatProviderOverride = e.target.value;
    state.chatModelOverride = "";
    toast(state.chatProviderOverride ? `Override: ${state.chatProviderOverride}` : "Using default routing");
  });

  const renameBtn = document.getElementById("btn-rename-conv");
  if (renameBtn && activeConv) {
    renameBtn.addEventListener("click", async () => {
      const next = window.prompt("Rename conversation:", activeConv.title);
      if (!next || !next.trim()) return;
      try {
        await api.patch(`/api/conversations/${activeConv.id}`, { title: next.trim() });
        const convs = await api.get("/api/conversations");
        state.conversations = convs.conversations || [];
        renderHistoryList(document.getElementById("history-search")?.value || "");
        renderChatView();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  c.querySelectorAll("[data-speak-msg]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const msg = state.messages.find((m) => m.id === btn.dataset.speakMsg);
      if (msg) audio.speak(msg.content, state.settings.preferred_language);
    });
  });
  c.querySelectorAll("[data-copy-msg]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const msg = state.messages.find((m) => m.id === btn.dataset.copyMsg);
      if (msg) copyText(msg.content, "Message copied");
    });
  });
  c.querySelectorAll("[data-del-msg]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.del(`/api/conversations/${state.activeConversationId}/messages/${btn.dataset.delMsg}`);
        state.messages = state.messages.filter((m) => m.id !== btn.dataset.delMsg);
        renderChatView();
        refreshSystemStatus();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}

/* ==================== VIEW 3: VOICE ASSISTANT ==================== */

function renderVoiceView() {
  const c = document.getElementById("view-container");
  const voices = audio.getAvailableVoices();
  const prof = state.voiceProfiles.find((p) => p.id === state.settings.voice_profile);
  const hasWebAudio = Boolean(window.AudioContext || window.webkitAudioContext);
  const hasSynth = "speechSynthesis" in window;
  const hasRec = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  const hasMic = Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);

  c.innerHTML = `
    <div class="hero-view" style="justify-content:center;">
      <div class="plasma-stage" style="max-width:560px;">
        <canvas id="plasma-canvas-voice" class="plasma-canvas large" aria-label="Voice-reactive organic plasma core"></canvas>
        <div class="plasma-caption">
          <div class="plasma-wordmark">ULTRON</div>
          <div id="plasma-state-line" class="plasma-state-line">${escapeHtml(state.plasmaState.replace("_", " "))}</div>
          <div id="plasma-substatus" class="plasma-substatus">${escapeHtml(state.audioStatus)}</div>
        </div>
      </div>

      <div class="row-actions" style="justify-content:center;">
        <button class="btn btn-primary ${audio.isListening ? "active" : ""}" data-mic-toggle type="button">
          ${audio.isListening ? "Stop Listening" : "Start Microphone"}
        </button>
        <button id="btn-voice-preview" class="btn" type="button">Preview ${escapeHtml(prof?.name || "Voice")}</button>
        <button id="btn-fft-test" class="btn" type="button">Acoustic FFT Test</button>
        <button id="btn-voice-stop" class="btn btn-danger" type="button">Stop Speech</button>
      </div>

      <div class="panel-card" style="width:100%;max-width:680px;">
        <div class="tag-row">
          <span class="badge ${hasWebAudio ? "badge-ok" : "badge-warn"}">Web Audio FFT: ${hasWebAudio ? "Yes" : "No"}</span>
          <span class="badge ${hasSynth ? "badge-ok" : "badge-warn"}">TTS: ${hasSynth ? "Yes" : "No"}</span>
          <span class="badge ${hasRec ? "badge-ok" : "badge-warn"}">STT: ${hasRec ? "Yes" : "No"}</span>
          <span class="badge ${hasMic ? "badge-ok" : "badge-warn"}">Mic API: ${hasMic ? "Yes" : "No"}</span>
        </div>
        <div class="card-grid" style="grid-template-columns:repeat(auto-fit,minmax(220px,1fr));">
          <div class="field">
            <label>Voice Personality</label>
            <div class="segmented">
              <button id="vp-prof" class="seg-btn ${state.settings.voice_profile === "professional" ? "active" : ""}" type="button">Professional</button>
              <button id="vp-cmd" class="seg-btn ${state.settings.voice_profile === "command" ? "active" : ""}" type="button">Command</button>
            </div>
            <span style="font-size:11.5px;color:var(--text-muted);">${escapeHtml(prof?.tagline || "")}</span>
          </div>
          <div class="field">
            <label for="voice-system-select">Browser Speech Voice (${voices.length} detected)</label>
            <select id="voice-system-select" class="select">
              <option value="">Auto-select best match</option>
              ${voices
                .map(
                  (v) =>
                    `<option value="${escapeHtml(v.name)}" ${state.settings.voice_name === v.name ? "selected" : ""}>${escapeHtml(v.name)} (${escapeHtml(v.lang)})</option>`
                )
                .join("")}
            </select>
          </div>
        </div>
        <div class="form-grid">
          <div class="field">
            <label>Speech Speed: <span id="lbl-rate">${state.settings.voice_rate.toFixed(2)}x</span></label>
            <input id="range-rate" type="range" min="0.6" max="1.5" step="0.05" value="${state.settings.voice_rate}" />
          </div>
          <div class="field">
            <label>Volume: <span id="lbl-vol">${Math.round(state.settings.voice_volume * 100)}%</span></label>
            <input id="range-vol" type="range" min="0" max="1" step="0.05" value="${state.settings.voice_volume}" />
          </div>
        </div>
        <div class="kv-row">
          <span style="font-size:12px;color:var(--text-secondary);">Auto-speak chat replies aloud</span>
          <button id="btn-toggle-autospeak" class="btn btn-sm ${state.settings.auto_speak ? "btn-primary" : ""}" type="button">${state.settings.auto_speak ? "ON" : "OFF"}</button>
        </div>
        <p style="font-size:11.5px;color:var(--text-muted);">
          <strong>Audio sync note:</strong> Microphone input &amp; Acoustic FFT Test use live Web Audio <code>AnalyserNode</code> FFT frequency bands. Browser <code>speechSynthesis</code> does not expose raw PCM, so TTS replies sync strictly to real utterance word-boundary events.
        </p>
      </div>
    </div>
  `;

  mountPlasma("plasma-canvas-voice");

  c.querySelector("[data-mic-toggle]").addEventListener("click", () => audio.toggleMicrophone(state.settings.preferred_language));
  document.getElementById("btn-voice-preview").addEventListener("click", () => audio.speak(prof?.preview_text || "ULTRON voice check complete, Aditya.", state.settings.preferred_language));
  document.getElementById("btn-fft-test").addEventListener("click", () => audio.playAcousticFftTest());
  document.getElementById("btn-voice-stop").addEventListener("click", () => {
    audio.stopSpeaking();
    audio.stopListening();
  });
  document.getElementById("vp-prof").addEventListener("click", () => saveSettings({ voice_profile: "professional" }));
  document.getElementById("vp-cmd").addEventListener("click", () => saveSettings({ voice_profile: "command" }));
  document.getElementById("voice-system-select").addEventListener("change", (e) => saveSettings({ voice_name: e.target.value }));
  document.getElementById("btn-toggle-autospeak").addEventListener("click", () => saveSettings({ auto_speak: !state.settings.auto_speak }));

  const rateInput = document.getElementById("range-rate");
  rateInput.addEventListener("input", (e) => {
    document.getElementById("lbl-rate").textContent = `${parseFloat(e.target.value).toFixed(2)}x`;
  });
  rateInput.addEventListener("change", (e) => saveSettings({ voice_rate: parseFloat(e.target.value) }));

  const volInput = document.getElementById("range-vol");
  volInput.addEventListener("input", (e) => {
    document.getElementById("lbl-vol").textContent = `${Math.round(parseFloat(e.target.value) * 100)}%`;
  });
  volInput.addEventListener("change", (e) => saveSettings({ voice_volume: parseFloat(e.target.value) }));
}

/* ==================== VIEW 4: AI MODELS ==================== */

async function renderModelsView() {
  const c = document.getElementById("view-container");
  try {
    state.modelsOverview = await api.get("/api/models");
  } catch (err) {
    toast(err.message, "error");
    return;
  }
  const ov = state.modelsOverview;

  const modelsForSelected = (pid) => {
    const p = ov.providers.find((item) => item.id === pid);
    return p ? p.models : [];
  };

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Multi-AI Model Orchestration</h2>
          <p>API keys stay strictly inside backend <code>.env</code> — never exposed to browser storage or frontend code.</p>
        </div>
      </div>

      <div class="panel-card">
        <h3>Routing Configuration</h3>
        <div class="form-grid">
          <div class="field">
            <label for="sel-provider">Default Provider</label>
            <select id="sel-provider" class="select">
              <option value="auto" ${ov.selected_provider === "auto" ? "selected" : ""}>Auto (Task-based routing)</option>
              ${ov.providers
                .map(
                  (p) =>
                    `<option value="${escapeHtml(p.id)}" ${ov.selected_provider === p.id ? "selected" : ""}>${escapeHtml(p.name)}${p.configured ? "" : " (Key unset)"}</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label for="sel-model">Specific Model (Optional)</label>
            <select id="sel-model" class="select">
              <option value="">Default for provider</option>
              ${modelsForSelected(ov.selected_provider)
                .map((m) => `<option value="${escapeHtml(m)}" ${ov.selected_model === m ? "selected" : ""}>${escapeHtml(m)}</option>`)
                .join("")}
            </select>
          </div>
          <div class="field">
            <label for="sel-fallback">Fallback Provider</label>
            <select id="sel-fallback" class="select">
              ${ov.providers
                .map((p) => `<option value="${escapeHtml(p.id)}" ${ov.fallback_provider === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`)
                .join("")}
            </select>
          </div>
        </div>
        <div class="row-actions">
          <button id="btn-save-routing" class="btn btn-primary btn-sm" type="button">Save Routing</button>
        </div>
      </div>

      <div class="card-grid">
        ${ov.providers
          .map(
            (p) => `
              <div class="panel-card">
                <div class="panel-card-head">
                  <h3>${escapeHtml(p.name)}</h3>
                  <span class="badge ${p.configured ? (p.is_cloud_llm ? "badge-ok" : "badge-warn") : ""}">
                    ${p.configured ? (p.is_cloud_llm ? "Configured" : "Offline Active") : "Key Missing"}
                  </span>
                </div>
                <div style="font-size:12px;color:var(--text-secondary);">${escapeHtml(p.pricing_note)}</div>
                <div class="kv-row"><span class="kv-label">Default Model</span><span class="kv-val">${escapeHtml(p.default_model)}</span></div>
                ${p.env_var ? `<div class="kv-row"><span class="kv-label">Backend Env</span><span class="kv-val">${escapeHtml(p.env_var)}</span></div>` : ""}
                <div class="row-actions"><button class="btn btn-sm" data-test-provider="${escapeHtml(p.id)}" type="button">Test Connection</button></div>
                <div id="test-res-${escapeHtml(p.id)}" style="font-size:11.5px;color:var(--text-muted);min-height:14px;"></div>
              </div>
            `
          )
          .join("")}
      </div>

      <div class="panel-card">
        <h3>Task-Based Routing Order</h3>
        <table class="data-table">
          <thead><tr><th>Task Category</th><th>Priority Order</th></tr></thead>
          <tbody>
            ${ov.routing_rules
              .map((r) => `<tr><td>${escapeHtml(r.task)}</td><td style="font-family:var(--font-mono);font-size:11.5px;color:var(--text-secondary);">${escapeHtml(r.preference)}</td></tr>`)
              .join("")}
          </tbody>
        </table>
      </div>

      <div class="panel-card">
        <div class="panel-card-head">
          <h3>Token Usage &amp; Estimated Cost Ledger</h3>
          <span class="badge">${ov.usage_totals.requests} req · ${ov.usage_totals.total_tokens} tok · est. $${Number(ov.usage_totals.estimated_cost_usd || 0).toFixed(4)}</span>
        </div>
        ${
          ov.provider_breakdown?.length
            ? `<div class="tag-row">${ov.provider_breakdown
                .map((b) => `<span class="badge">${escapeHtml(b.provider)}: ${b.requests} req / ${b.total_tokens} tok</span>`)
                .join("")}</div>`
            : ""
        }
        ${
          ov.recent_usage.length
            ? `<table class="data-table">
                <thead><tr><th>Time</th><th>Provider / Model</th><th>Task</th><th>Tokens</th><th>Latency</th><th>Status</th></tr></thead>
                <tbody>
                  ${ov.recent_usage
                    .slice(0, 12)
                    .map(
                      (u) => `
                        <tr>
                          <td>${escapeHtml(formatTimeShort(u.created_at))}</td>
                          <td><code>${escapeHtml(u.provider)}</code> / ${escapeHtml(u.model)}</td>
                          <td>${escapeHtml(u.task_type)}</td>
                          <td>${u.total_tokens}</td>
                          <td>${u.latency_ms} ms</td>
                          <td><span class="badge ${u.status === "ok" ? "badge-ok" : "badge-danger"}">${escapeHtml(u.status)}</span></td>
                        </tr>
                      `
                    )
                    .join("")}
                </tbody>
              </table>`
            : `<p style="font-size:12.5px;color:var(--text-muted);">No usage recorded yet.</p>`
        }
      </div>
    </div>
  `;

  const selProv = document.getElementById("sel-provider");
  const selModel = document.getElementById("sel-model");
  selProv.addEventListener("change", () => {
    const models = modelsForSelected(selProv.value);
    selModel.innerHTML =
      `<option value="">Default for provider</option>` +
      models.map((m) => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join("");
  });

  document.getElementById("btn-save-routing").addEventListener("click", async () => {
    try {
      await api.put("/api/models/selection", {
        selected_provider: selProv.value,
        selected_model: selModel.value,
        fallback_provider: document.getElementById("sel-fallback").value,
      });
      await refreshSystemStatus();
      toast("Routing configuration saved", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  c.querySelectorAll("[data-test-provider]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pid = btn.dataset.testProvider;
      const out = document.getElementById(`test-res-${pid}`);
      out.textContent = "Testing...";
      out.style.color = "var(--text-secondary)";
      try {
        const res = await api.post("/api/models/test", { provider: pid });
        out.textContent = res.ok ? `✓ ${res.message} (${res.latency_ms} ms)` : `✕ ${res.message}`;
        out.style.color = res.ok ? "var(--status-ok)" : "var(--status-danger)";
      } catch (err) {
        out.textContent = `✕ ${err.message}`;
        out.style.color = "var(--status-danger)";
      }
    });
  });
}

/* ==================== VIEW 5: MEMORY ==================== */

async function renderMemoryView(searchQuery = state.memorySearch) {
  state.memorySearch = searchQuery;
  const c = document.getElementById("view-container");
  const layerParam = state.memoryLayer === "all" ? "" : `layer=${encodeURIComponent(state.memoryLayer)}`;
  const qParam = searchQuery ? `q=${encodeURIComponent(searchQuery)}` : "";
  const qs = [layerParam, qParam].filter(Boolean).join("&");
  try {
    state.memoryData = await api.get(`/api/memory${qs ? "?" + qs : ""}`);
  } catch (err) {
    toast(err.message, "error");
    return;
  }
  const { memories, counts, conflicts } = state.memoryData;
  const editing = memories.find((m) => m.id === state.editingMemoryId) || null;

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Three-Layer Personal Memory</h2>
          <p>Only relevant top matches enter AI prompts. Passwords &amp; API keys are actively blocked.</p>
        </div>
        <button id="btn-export-mem" class="btn btn-sm" type="button">Export JSON</button>
      </div>

      ${
        conflicts.length
          ? `<div class="notice-banner danger"><strong>Conflict detected:</strong> ${conflicts
              .map((cf) => `${escapeHtml(cf.key)} (${cf.titles.map(escapeHtml).join(" vs ")})`)
              .join("; ")}. Edit or delete the outdated entry below.</div>`
          : ""
      }

      <div class="row-actions" style="justify-content:space-between;">
        <div class="tab-bar">
          ${[
            ["all", `All (${(counts.profile || 0) + (counts.long_term || 0) + (counts.knowledge || 0)})`],
            ["profile", `Owner Profile (${counts.profile || 0})`],
            ["long_term", `Long-Term (${counts.long_term || 0})`],
            ["knowledge", `Knowledge (${counts.knowledge || 0})`],
          ]
            .map(([id, label]) => `<button class="tab-btn ${state.memoryLayer === id ? "active" : ""}" data-mem-layer="${id}" type="button">${escapeHtml(label)}</button>`)
            .join("")}
        </div>
        <input id="mem-search" class="input" style="max-width:240px;padding:6px 10px;" type="search" value="${escapeHtml(searchQuery)}" placeholder="Search memories..." />
      </div>

      <form id="mem-add-form" class="panel-card">
        <div class="panel-card-head">
          <h3>${editing ? "Edit Memory" : "Add Memory"}</h3>
          ${editing ? `<button id="mem-cancel-edit" class="btn btn-ghost btn-sm" type="button">Cancel</button>` : ""}
        </div>
        <div class="form-grid">
          <div class="field">
            <label for="mem-layer-in">Layer</label>
            <select id="mem-layer-in" class="select">
              <option value="long_term" ${(editing?.layer || "long_term") === "long_term" ? "selected" : ""}>Long-Term Memory</option>
              <option value="profile" ${editing?.layer === "profile" ? "selected" : ""}>Owner Profile</option>
              <option value="knowledge" ${editing?.layer === "knowledge" ? "selected" : ""}>Knowledge Base</option>
            </select>
          </div>
          <div class="field">
            <label for="mem-cat-in">Category</label>
            <input id="mem-cat-in" class="input" value="${escapeHtml(editing?.category || "General")}" required />
          </div>
          <div class="field">
            <label for="mem-conf-in">Confidence</label>
            <select id="mem-conf-in" class="select">
              <option value="confirmed" ${(editing?.confidence || "confirmed") === "confirmed" ? "selected" : ""}>Confirmed Fact</option>
              <option value="inferred" ${editing?.confidence === "inferred" ? "selected" : ""}>Inferred</option>
              <option value="needs_verification" ${editing?.confidence === "needs_verification" ? "selected" : ""}>Needs Verification</option>
            </select>
          </div>
        </div>
        <div class="form-grid">
          <div class="field"><label for="mem-title-in">Title</label><input id="mem-title-in" class="input" value="${escapeHtml(editing?.title || "")}" placeholder="Short title" required /></div>
          <div class="field"><label for="mem-key-in">Conflict Key (optional)</label><input id="mem-key-in" class="input" value="${escapeHtml(editing?.memory_key || "")}" placeholder="e.g. german_level" /></div>
        </div>
        <div class="field">
          <label for="mem-content-in">Content</label>
          <textarea id="mem-content-in" class="textarea" placeholder="Never store passwords or API keys here." required>${escapeHtml(editing?.content || "")}</textarea>
        </div>
        <div class="row-actions">
          <input id="mem-tags-in" class="input" style="max-width:300px;" value="${escapeHtml((editing?.tags || []).join(", "))}" placeholder="Tags (comma-separated)" />
          <button class="btn btn-primary btn-sm" type="submit">${editing ? "Update Memory" : "Save Memory"}</button>
        </div>
      </form>

      <div class="card-grid">
        ${memories
          .map(
            (m) => `
              <div class="panel-card">
                <div class="panel-card-head">
                  <div>
                    <div style="font-size:10px;font-family:var(--font-mono);color:var(--text-muted);text-transform:uppercase;">${escapeHtml(m.layer)} · ${escapeHtml(m.category)}</div>
                    <h3>${m.pinned ? "★ " : ""}${escapeHtml(m.title)}</h3>
                  </div>
                  <span class="badge ${m.confidence === "confirmed" ? "badge-ok" : "badge-warn"}">${escapeHtml(m.confidence)}</span>
                </div>
                <p style="font-size:12.5px;color:var(--text-secondary);">${escapeHtml(m.content)}</p>
                <div class="tag-row">${(m.tags || []).map((t) => `<span class="badge">${escapeHtml(t)}</span>`).join("")}</div>
                <div class="row-actions" style="justify-content:flex-end;">
                  <button class="btn btn-ghost btn-sm" data-edit-mem="${escapeHtml(m.id)}" type="button">Edit</button>
                  <button class="btn btn-ghost btn-sm" data-pin-mem="${escapeHtml(m.id)}" data-pinned="${m.pinned ? "1" : "0"}" type="button">${m.pinned ? "Unpin" : "Pin"}</button>
                  <button class="btn btn-danger btn-sm" data-del-mem="${escapeHtml(m.id)}" type="button">Delete</button>
                </div>
              </div>
            `
          )
          .join("")}
      </div>
    </div>
  `;

  c.querySelectorAll("[data-mem-layer]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.memoryLayer = btn.dataset.memLayer;
      renderMemoryView(state.memorySearch);
    });
  });

  const searchInput = document.getElementById("mem-search");
  searchInput.addEventListener("input", () => {
    clearTimeout(memSearchTimer);
    memSearchTimer = setTimeout(() => renderMemoryView(searchInput.value), 260);
  });

  document.getElementById("mem-cancel-edit")?.addEventListener("click", () => {
    state.editingMemoryId = null;
    renderMemoryView(state.memorySearch);
  });

  document.getElementById("btn-export-mem").addEventListener("click", async () => {
    try {
      const data = await api.get("/api/memory/export");
      downloadJson("ultron-memory-export.json", data);
      toast("Memory exported", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("mem-add-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      layer: document.getElementById("mem-layer-in").value,
      category: document.getElementById("mem-cat-in").value,
      memory_key: document.getElementById("mem-key-in").value,
      confidence: document.getElementById("mem-conf-in").value,
      title: document.getElementById("mem-title-in").value,
      content: document.getElementById("mem-content-in").value,
      tags: document.getElementById("mem-tags-in").value.split(",").map((s) => s.trim()).filter(Boolean),
    };
    try {
      if (state.editingMemoryId) {
        await api.patch(`/api/memory/${state.editingMemoryId}`, payload);
        state.editingMemoryId = null;
        toast("Memory updated", "ok");
      } else {
        await api.post("/api/memory", payload);
        toast("Memory saved", "ok");
      }
      await refreshSystemStatus();
      await renderMemoryView(state.memorySearch);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  c.querySelectorAll("[data-edit-mem]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.editingMemoryId = btn.dataset.editMem;
      renderMemoryView(state.memorySearch);
    });
  });

  c.querySelectorAll("[data-pin-mem]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.patch(`/api/memory/${btn.dataset.pinMem}`, { pinned: btn.dataset.pinned !== "1" });
      await renderMemoryView(state.memorySearch);
    });
  });

  c.querySelectorAll("[data-del-mem]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.del(`/api/memory/${btn.dataset.delMem}`);
      if (state.editingMemoryId === btn.dataset.delMem) state.editingMemoryId = null;
      await refreshSystemStatus();
      await renderMemoryView(state.memorySearch);
      toast("Memory deleted", "ok");
    });
  });
}

/* ==================== VIEW 6: PROJECTS ==================== */

async function renderProjectsView() {
  const c = document.getElementById("view-container");
  try {
    const res = await api.get("/api/projects");
    state.projects = res.projects || [];
  } catch (err) {
    toast(err.message, "error");
  }
  const editing = state.projects.find((p) => p.id === state.editingProjectId) || null;

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Projects</h2>
          <p>Seeded with CosmoSpend, System Tracker, and Automatic Barrier Gate.</p>
        </div>
      </div>

      <div class="card-grid">
        ${state.projects
          .map(
            (p) => `
              <div class="panel-card">
                <div class="panel-card-head">
                  <div>
                    <div style="font-size:10px;font-family:var(--font-mono);color:var(--text-muted);text-transform:uppercase;">${escapeHtml(p.category)}</div>
                    <h3>${escapeHtml(p.name)}</h3>
                  </div>
                  <span class="badge badge-ember">${p.progress}%</span>
                </div>
                <span class="badge" style="align-self:flex-start;">${escapeHtml(p.status)}</span>
                <p style="font-size:12.5px;color:var(--text-secondary);">${escapeHtml(p.description)}</p>
                <div class="progress-track"><div class="progress-fill" style="width:${p.progress}%;"></div></div>
                <div class="tag-row">${(p.tech_stack || []).map((t) => `<span class="badge">${escapeHtml(t)}</span>`).join("")}</div>
                ${p.inspection_note ? `<div class="notice-banner" style="font-size:11.5px;">${escapeHtml(p.inspection_note)}</div>` : ""}
                <div class="row-actions">
                  <button class="btn btn-primary btn-sm" data-ask-project="${escapeHtml(p.name)}" type="button">Ask ULTRON</button>
                  <button class="btn btn-ghost btn-sm" data-edit-project="${escapeHtml(p.id)}" type="button">Edit</button>
                  <button class="btn btn-danger btn-sm" data-del-project="${escapeHtml(p.id)}" type="button">Delete</button>
                </div>
              </div>
            `
          )
          .join("")}
      </div>

      <form id="proj-add-form" class="panel-card">
        <div class="panel-card-head">
          <h3>${editing ? "Edit Project" : "Register New Project"}</h3>
          ${editing ? `<button id="pj-cancel-edit" class="btn btn-ghost btn-sm" type="button">Cancel</button>` : ""}
        </div>
        <div class="form-grid">
          <div class="field"><label for="pj-name">Name</label><input id="pj-name" class="input" value="${escapeHtml(editing?.name || "")}" required /></div>
          <div class="field"><label for="pj-cat">Category</label><input id="pj-cat" class="input" value="${escapeHtml(editing?.category || "Web Development")}" /></div>
          <div class="field"><label for="pj-status">Status</label><input id="pj-status" class="input" value="${escapeHtml(editing?.status || "Active")}" /></div>
          <div class="field"><label for="pj-prog">Progress (%)</label><input id="pj-prog" class="input" type="number" min="0" max="100" value="${editing ? editing.progress : 10}" /></div>
        </div>
        <div class="field"><label for="pj-desc">Description</label><textarea id="pj-desc" class="textarea" required>${escapeHtml(editing?.description || "")}</textarea></div>
        <div class="field"><label for="pj-stack">Tech Stack (comma-separated)</label><input id="pj-stack" class="input" value="${escapeHtml((editing?.tech_stack || []).join(", "))}" placeholder="Python, HTML, CSS" /></div>
        <div class="row-actions"><button class="btn btn-primary btn-sm" type="submit">${editing ? "Update Project" : "Add Project"}</button></div>
      </form>
    </div>
  `;

  c.querySelectorAll("[data-ask-project]").forEach((btn) => {
    btn.addEventListener("click", () => handleSendMessage(`Help me improve my ${btn.dataset.askProject} project`, state.settings.auto_speak));
  });
  c.querySelectorAll("[data-edit-project]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.editingProjectId = btn.dataset.editProject;
      renderProjectsView();
    });
  });
  c.querySelectorAll("[data-del-project]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.del(`/api/projects/${btn.dataset.delProject}`);
        if (state.editingProjectId === btn.dataset.delProject) state.editingProjectId = null;
        await refreshSystemStatus();
        await renderProjectsView();
        toast("Project deleted", "ok");
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
  document.getElementById("pj-cancel-edit")?.addEventListener("click", () => {
    state.editingProjectId = null;
    renderProjectsView();
  });

  document.getElementById("proj-add-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      name: document.getElementById("pj-name").value,
      category: document.getElementById("pj-cat").value,
      status: document.getElementById("pj-status").value,
      progress: Number(document.getElementById("pj-prog").value) || 0,
      description: document.getElementById("pj-desc").value,
      tech_stack: document.getElementById("pj-stack").value.split(",").map((s) => s.trim()).filter(Boolean),
    };
    try {
      if (state.editingProjectId) {
        await api.patch(`/api/projects/${state.editingProjectId}`, payload);
        state.editingProjectId = null;
        toast("Project updated", "ok");
      } else {
        await api.post("/api/projects", payload);
        toast("Project added", "ok");
      }
      await refreshSystemStatus();
      await renderProjectsView();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

/* ==================== VIEW 7: DOCUMENTS ==================== */

async function renderDocumentsView(searchQuery = state.docSearch) {
  state.docSearch = searchQuery;
  const c = document.getElementById("view-container");
  try {
    const qs = searchQuery ? `?q=${encodeURIComponent(searchQuery)}` : "";
    const res = await api.get(`/api/documents${qs}`);
    state.documents = res.documents || [];
  } catch (err) {
    toast(err.message, "error");
  }

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Documents &amp; Knowledge Base</h2>
          <p>Source code, notes, CSV/JSON &amp; <code>.docx</code> are extracted locally with zero external packages. Treated strictly as untrusted data.</p>
        </div>
        <input id="doc-search" class="input" style="max-width:240px;padding:6px 10px;" type="search" value="${escapeHtml(searchQuery)}" placeholder="Search documents..." />
      </div>

      <form id="doc-upload-form" class="dropzone">
        <div class="row-actions" style="justify-content:space-between;">
          <input id="doc-file-input" type="file" required />
          <button class="btn btn-primary btn-sm" type="submit">Upload &amp; Index</button>
        </div>
        <div style="font-size:11.5px;color:var(--text-muted);margin-top:8px;">Drag &amp; drop a file here or browse. Max 5 MB. Binary <code>.pdf</code> files are stored safely and honestly flagged as awaiting optional <code>pypdf</code>.</div>
      </form>

      <div class="panel-card">
        <h3>Stored Documents (${state.documents.length})</h3>
        ${
          state.documents.length
            ? `<table class="data-table">
                <thead><tr><th>Filename</th><th>Size</th><th>Status</th><th>Actions</th></tr></thead>
                <tbody>
                  ${state.documents
                    .map(
                      (d) => `
                        <tr>
                          <td>${escapeHtml(d.original_name)}<div style="font-size:11px;color:var(--text-muted);">${escapeHtml(d.parse_note)}</div></td>
                          <td>${formatBytes(d.size_bytes)}</td>
                          <td><span class="badge ${d.parse_status === "indexed" ? "badge-ok" : "badge-warn"}">${escapeHtml(d.parse_status)}</span></td>
                          <td>
                            <div class="row-actions">
                              <button class="btn btn-ghost btn-sm" data-view-doc="${escapeHtml(d.id)}" type="button">Inspect</button>
                              <button class="btn btn-danger btn-sm" data-del-doc="${escapeHtml(d.id)}" type="button">Delete</button>
                            </div>
                          </td>
                        </tr>
                      `
                    )
                    .join("")}
                </tbody>
              </table>`
            : `<p style="font-size:12.5px;color:var(--text-muted);">No matching documents stored yet. Upload System Tracker files or Automatic Barrier Gate <code>.ino</code> sketches anytime.</p>`
        }
      </div>

      <div id="doc-preview-panel"></div>
    </div>
  `;

  const uploadDoc = async (fileObj) => {
    const fd = new FormData();
    fd.append("file", fileObj);
    try {
      await api.upload("/api/documents/upload", fd);
      await refreshSystemStatus();
      await renderDocumentsView(state.docSearch);
      toast("Document uploaded", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const dz = document.getElementById("doc-upload-form");
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", async (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    if (e.dataTransfer?.files?.length) await uploadDoc(e.dataTransfer.files[0]);
  });
  dz.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fi = document.getElementById("doc-file-input");
    if (fi.files.length) await uploadDoc(fi.files[0]);
  });

  const docSearch = document.getElementById("doc-search");
  docSearch.addEventListener("input", () => {
    clearTimeout(docSearchTimer);
    docSearchTimer = setTimeout(() => renderDocumentsView(docSearch.value), 260);
  });

  c.querySelectorAll("[data-view-doc]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const res = await api.get(`/api/documents/${btn.dataset.viewDoc}`);
        const d = res.document;
        document.getElementById("doc-preview-panel").innerHTML = `
          <div class="panel-card">
            <div class="panel-card-head">
              <h3>${escapeHtml(d.original_name)} (${d.char_count} chars indexed)</h3>
              <button id="btn-ask-doc" class="btn btn-primary btn-sm" type="button">Ask ULTRON</button>
            </div>
            <pre style="background:#08080b;border:1px solid var(--border-subtle);padding:12px;border-radius:8px;overflow:auto;max-height:280px;font-family:var(--font-mono);font-size:12px;color:var(--text-secondary);">${escapeHtml(d.preview || d.parse_note)}</pre>
          </div>
        `;
        document.getElementById("btn-ask-doc").addEventListener("click", () => {
          handleSendMessage(`Summarize and review my uploaded document ${d.original_name}`, state.settings.auto_speak);
        });
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  c.querySelectorAll("[data-del-doc]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.del(`/api/documents/${btn.dataset.delDoc}`);
      await refreshSystemStatus();
      await renderDocumentsView(state.docSearch);
      toast("Document deleted", "ok");
    });
  });
}

/* ==================== VIEW 8: TASKS & REMINDERS ==================== */

async function renderTasksView() {
  const c = document.getElementById("view-container");
  try {
    const res = await api.get("/api/tasks");
    state.tasks = res.tasks || [];
    state.taskStats = res.stats || state.taskStats;
  } catch (err) {
    toast(err.message, "error");
  }
  const filtered = state.tasks.filter((t) => {
    if (state.taskFilter === "open") return !t.completed;
    if (state.taskFilter === "done") return t.completed;
    return true;
  });
  const editing = state.tasks.find((t) => t.id === state.editingTaskId) || null;
  const st = state.taskStats;

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Tasks &amp; Reminders</h2>
          <p>Stored locally in SQLite. OS background push notifications are not active in Phase 1.</p>
        </div>
      </div>

      <div class="stat-strip">
        <div class="stat-box"><div class="stat-box-label">Open</div><div class="stat-box-val">${st.open || 0}</div></div>
        <div class="stat-box"><div class="stat-box-label">Completed</div><div class="stat-box-val">${st.completed || 0}</div></div>
        <div class="stat-box"><div class="stat-box-label">High Priority</div><div class="stat-box-val" style="color:var(--ember-bright);">${st.high_priority_open || 0}</div></div>
        <div class="stat-box"><div class="stat-box-label">Due Today</div><div class="stat-box-val">${st.due_today_open || 0}</div></div>
      </div>

      <form id="task-quick-form" class="panel-card">
        <h3>Natural-Language Quick Add</h3>
        <div class="row-actions">
          <input id="task-quick-input" class="input" style="flex:1;" placeholder='e.g. "ULTRON, remind me to practise Python tomorrow"' required />
          <button class="btn btn-primary btn-sm" type="submit">Quick Add</button>
        </div>
      </form>

      <form id="task-manual-form" class="panel-card">
        <div class="panel-card-head">
          <h3>${editing ? "Edit Task" : "Add Detailed Task"}</h3>
          ${editing ? `<button id="task-cancel-edit" class="btn btn-ghost btn-sm" type="button">Cancel</button>` : ""}
        </div>
        <div class="form-grid">
          <div class="field"><label for="tk-title">Title</label><input id="tk-title" class="input" value="${escapeHtml(editing?.title || "")}" required /></div>
          <div class="field"><label for="tk-cat">Category</label><input id="tk-cat" class="input" value="${escapeHtml(editing?.category || "Learning")}" /></div>
          <div class="field">
            <label for="tk-prio">Priority</label>
            <select id="tk-prio" class="select">
              <option value="low" ${editing?.priority === "low" ? "selected" : ""}>Low</option>
              <option value="normal" ${(editing?.priority || "normal") === "normal" ? "selected" : ""}>Normal</option>
              <option value="high" ${editing?.priority === "high" ? "selected" : ""}>High</option>
            </select>
          </div>
          <div class="field"><label for="tk-due">Due Date</label><input id="tk-due" class="input" type="date" value="${escapeHtml(editing?.due_date || "")}" /></div>
        </div>
        <div class="row-actions">
          <input id="tk-notes" class="input" style="flex:1;" value="${escapeHtml(editing?.notes || "")}" placeholder="Notes (optional)" />
          <button class="btn btn-sm" type="submit">${editing ? "Save Task" : "Create Task"}</button>
        </div>
      </form>

      <div class="tab-bar">
        ${[
          ["open", `Open (${state.tasks.filter((t) => !t.completed).length})`],
          ["done", `Completed (${state.tasks.filter((t) => t.completed).length})`],
          ["all", `All (${state.tasks.length})`],
        ]
          .map(([id, label]) => `<button class="tab-btn ${state.taskFilter === id ? "active" : ""}" data-task-tab="${id}" type="button">${escapeHtml(label)}</button>`)
          .join("")}
      </div>

      <div style="display:flex;flex-direction:column;gap:8px;">
        ${
          filtered.length
            ? filtered
                .map(
                  (t) => `
                    <div class="task-row ${t.completed ? "done" : ""}">
                      <div style="display:flex;gap:10px;align-items:flex-start;flex:1;min-width:0;">
                        <input class="task-check" type="checkbox" data-toggle-task="${escapeHtml(t.id)}" ${t.completed ? "checked" : ""} />
                        <div style="min-width:0;">
                          <div class="task-title" style="font-weight:500;">${escapeHtml(t.title)}</div>
                          ${t.notes ? `<div style="font-size:12px;color:var(--text-secondary);">${escapeHtml(t.notes)}</div>` : ""}
                          <div class="tag-row" style="margin-top:5px;">
                            <span class="badge ${t.priority === "high" ? "badge-ember" : ""}">${escapeHtml(t.priority)}</span>
                            <span class="badge">${escapeHtml(t.category)}</span>
                            ${t.due_date ? `<span class="badge badge-warn">Due ${escapeHtml(t.due_date)}</span>` : ""}
                          </div>
                        </div>
                      </div>
                      <div class="row-actions">
                        <button class="btn btn-ghost btn-sm" data-edit-task="${escapeHtml(t.id)}" type="button">Edit</button>
                        <button class="btn btn-ghost btn-sm" data-del-task="${escapeHtml(t.id)}" type="button">Delete</button>
                      </div>
                    </div>
                  `
                )
                .join("")
            : `<p style="font-size:12.5px;color:var(--text-muted);">No tasks in this view.</p>`
        }
      </div>
    </div>
  `;

  document.getElementById("task-quick-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/tasks/quick-add", { command: document.getElementById("task-quick-input").value });
      await refreshSystemStatus();
      await renderTasksView();
      toast("Task scheduled in dashboard", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("task-cancel-edit")?.addEventListener("click", () => {
    state.editingTaskId = null;
    renderTasksView();
  });

  document.getElementById("task-manual-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      title: document.getElementById("tk-title").value,
      category: document.getElementById("tk-cat").value,
      priority: document.getElementById("tk-prio").value,
      due_date: document.getElementById("tk-due").value || null,
      notes: document.getElementById("tk-notes").value,
    };
    try {
      if (state.editingTaskId) {
        await api.patch(`/api/tasks/${state.editingTaskId}`, payload);
        state.editingTaskId = null;
        toast("Task updated", "ok");
      } else {
        await api.post("/api/tasks", payload);
        toast("Task created", "ok");
      }
      await refreshSystemStatus();
      await renderTasksView();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  c.querySelectorAll("[data-task-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.taskFilter = btn.dataset.taskTab;
      renderTasksView();
    });
  });
  c.querySelectorAll("[data-edit-task]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.editingTaskId = btn.dataset.editTask;
      renderTasksView();
    });
  });
  c.querySelectorAll("[data-toggle-task]").forEach((chk) => {
    chk.addEventListener("change", async () => {
      await api.patch(`/api/tasks/${chk.dataset.toggleTask}`, { completed: chk.checked });
      await refreshSystemStatus();
      await renderTasksView();
    });
  });
  c.querySelectorAll("[data-del-task]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api.del(`/api/tasks/${btn.dataset.delTask}`);
      if (state.editingTaskId === btn.dataset.delTask) state.editingTaskId = null;
      await refreshSystemStatus();
      await renderTasksView();
      toast("Task deleted", "ok");
    });
  });
}

/* ==================== VIEW 9: SETTINGS ==================== */

function renderSettingsView() {
  const c = document.getElementById("view-container");
  const s = state.settings;

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Settings &amp; Hardware Optimization</h2>
          <p>Tuned by default for Aditya's reported Micromax Canvas Lapbook L1160 (~2 GB RAM, ~30 GB storage).</p>
        </div>
      </div>

      <div class="panel-card">
        <h3>Performance &amp; Plasma Entity</h3>
        <div class="kv-row">
          <div>
            <div style="font-weight:500;">Low-Performance Mode (Recommended for 2 GB RAM)</div>
            <div style="font-size:12px;color:var(--text-secondary);">Caps plasma at ~30 FPS, DPR 1, fewer vertices, and disables backdrop blur/embers.</div>
          </div>
          <button id="btn-toggle-lowperf" class="btn ${s.low_perf_mode ? "btn-primary" : ""}" type="button">${s.low_perf_mode ? "ON" : "OFF"}</button>
        </div>
        <div class="kv-row">
          <div>
            <div style="font-weight:500;">Disable Plasma Animation (Static Minimal Mode)</div>
            <div style="font-size:12px;color:var(--text-secondary);">Renders a single static frame with 0 continuous animation CPU/GPU usage.</div>
          </div>
          <button id="btn-toggle-static" class="btn ${s.plasma_static_mode ? "btn-primary" : ""}" type="button">${s.plasma_static_mode ? "Static ON" : "Animated"}</button>
        </div>
        <div class="field" style="margin-top:8px;">
          <label>Plasma Glow Intensity: <span id="lbl-intensity">${Math.round(s.plasma_intensity * 100)}%</span></label>
          <input id="range-intensity" type="range" min="0.4" max="1.35" step="0.05" value="${s.plasma_intensity}" />
        </div>
      </div>

      <div class="panel-card">
        <h3>Assistant Behavior &amp; Language</h3>
        <div class="form-grid">
          <div class="field">
            <label for="set-lang">Primary Language</label>
            <select id="set-lang" class="select">
              <option value="en" ${s.preferred_language === "en" ? "selected" : ""}>English</option>
              <option value="hi" ${s.preferred_language === "hi" ? "selected" : ""}>हिंदी (Hindi)</option>
              <option value="mr" ${s.preferred_language === "mr" ? "selected" : ""}>मराठी (Marathi)</option>
              <option value="de" ${s.preferred_language === "de" ? "selected" : ""}>German (Learning)</option>
              <option value="kn" ${s.preferred_language === "kn" ? "selected" : ""}>Kannada</option>
            </select>
          </div>
          <div class="field">
            <label>Personalized Teaching Mode</label>
            <button id="btn-toggle-teach" class="btn ${s.teaching_mode ? "btn-primary" : ""}" type="button">${s.teaching_mode ? "Enabled" : "Disabled"}</button>
          </div>
          <div class="field">
            <label>Auto-Speak Replies</label>
            <button id="btn-set-autospeak" class="btn ${s.auto_speak ? "btn-primary" : ""}" type="button">${s.auto_speak ? "Enabled" : "Disabled"}</button>
          </div>
        </div>
      </div>

      <div class="panel-card">
        <h3>Keyboard Shortcuts</h3>
        <div class="kv-row"><span class="kv-label">Focus chat box</span><span class="kv-val">Ctrl + K / Cmd + K</span></div>
        <div class="kv-row"><span class="kv-label">Stop speech / close drawers</span><span class="kv-val">Escape</span></div>
        <div class="kv-row"><span class="kv-label">Send message</span><span class="kv-val">Enter</span></div>
      </div>

      <div class="panel-card">
        <h3>Data Export &amp; Privacy</h3>
        <p style="font-size:12.5px;color:var(--text-secondary);">Export a JSON backup of memories, projects, tasks, conversations, and document metadata. API keys and hashes are never included.</p>
        <div class="row-actions">
          <button id="btn-download-backup" class="btn" type="button">Export Full Backup (JSON)</button>
          <button id="btn-clear-chats" class="btn btn-danger" type="button">${clearHistoryArmed ? "Confirm Delete ALL Chats" : "Clear Conversation History"}</button>
        </div>
      </div>
    </div>
  `;

  document.getElementById("btn-toggle-lowperf").addEventListener("click", () => saveSettings({ low_perf_mode: !state.settings.low_perf_mode }));
  document.getElementById("btn-toggle-static").addEventListener("click", () => saveSettings({ plasma_static_mode: !state.settings.plasma_static_mode }));
  document.getElementById("btn-toggle-teach").addEventListener("click", () => saveSettings({ teaching_mode: !state.settings.teaching_mode }));
  document.getElementById("btn-set-autospeak").addEventListener("click", () => saveSettings({ auto_speak: !state.settings.auto_speak }));
  document.getElementById("set-lang").addEventListener("change", (e) => saveSettings({ preferred_language: e.target.value }));

  const intRange = document.getElementById("range-intensity");
  intRange.addEventListener("input", (e) => {
    document.getElementById("lbl-intensity").textContent = `${Math.round(parseFloat(e.target.value) * 100)}%`;
  });
  intRange.addEventListener("change", (e) => saveSettings({ plasma_intensity: parseFloat(e.target.value) }));

  document.getElementById("btn-download-backup").addEventListener("click", async () => {
    try {
      const data = await api.get("/api/export/backup");
      downloadJson("ultron-backup.json", data);
      toast("Backup downloaded", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("btn-clear-chats").addEventListener("click", async () => {
    if (!clearHistoryArmed) {
      clearHistoryArmed = true;
      renderSettingsView();
      toast("Click again to confirm clearing all conversations", "error");
      return;
    }
    try {
      const res = await api.del("/api/conversations");
      clearHistoryArmed = false;
      state.conversations = [];
      state.activeConversationId = null;
      state.messages = [];
      renderHistoryList();
      await refreshSystemStatus();
      renderSettingsView();
      toast(`Deleted ${res.deleted} conversation(s)`, "ok");
    } catch (err) {
      clearHistoryArmed = false;
      toast(err.message, "error");
    }
  });
}

/* ==================== VIEW 10: ACTIVITY & SECURITY ==================== */

async function renderSecurityView() {
  const c = document.getElementById("view-container");
  const sevQs = state.activitySeverity === "all" ? "" : `?severity=${encodeURIComponent(state.activitySeverity)}`;
  try {
    const [auth, tools, act] = await Promise.all([
      api.get("/api/auth/status"),
      api.get("/api/tools"),
      api.get(`/api/activity${sevQs}`),
    ]);
    state.auth = auth;
    state.tools = tools;
    state.activity = act.events || [];
  } catch (err) {
    toast(err.message, "error");
    return;
  }

  const sec = state.system?.security || {};

  c.innerHTML = `
    <div class="page-body">
      <div class="page-header">
        <div>
          <h2>Activity &amp; Security</h2>
          <p>Zero unrestricted shell access. Server-side secrets only. Explicit emergency kill switch.</p>
        </div>
        <button id="sec-emergency-btn" class="btn btn-danger ${state.tools.emergency_stop ? "armed" : ""}" type="button">
          ${state.tools.emergency_stop ? "Resume Tools (STOP ACTIVE)" : "Emergency Stop Tools"}
        </button>
      </div>

      ${state.auth.warning ? `<div class="notice-banner">${escapeHtml(state.auth.warning)}</div>` : `<div class="notice-banner" style="border-color:rgba(56,193,114,0.35);background:rgba(56,193,114,0.08);color:#a4eac1;">Owner passphrase protection is active.</div>`}

      <div class="panel-card">
        <h3>Live Security Posture</h3>
        <div class="tag-row">
          <span class="badge badge-ok">Shell Access: Disabled</span>
          <span class="badge badge-ok">API Keys: Backend .env Only</span>
          <span class="badge badge-ok">Strict CSP: Active</span>
          <span class="badge ${sec.loopback_default ? "badge-ok" : "badge-warn"}">Host: ${sec.loopback_default ? "Loopback" : "Exposed"}</span>
          <span class="badge ${state.auth.passphrase_configured ? "badge-ok" : "badge-warn"}">Passphrase: ${state.auth.passphrase_configured ? "Enabled" : "Not Set"}</span>
        </div>
      </div>

      <form id="sec-pass-form" class="panel-card">
        <h3>${state.auth.passphrase_configured ? "Rotate Owner Passphrase" : "Set Owner Passphrase (Recommended)"}</h3>
        <div class="row-actions">
          <input id="sec-pass-in" class="input" style="max-width:300px;" type="password" minlength="8" placeholder="Minimum 8 characters" required />
          <button class="btn btn-primary btn-sm" type="submit">Save Passphrase</button>
          ${state.auth.passphrase_configured ? `<button id="sec-lock-btn" class="btn btn-sm" type="button">Lock Session</button>` : ""}
          <button id="sec-revoke-btn" class="btn btn-ghost btn-sm" type="button">Revoke All Sessions</button>
        </div>
      </form>

      <div class="panel-card">
        <h3>Three-Level Permission Registry</h3>
        <table class="data-table">
          <thead><tr><th>Tool</th><th>Level</th><th>Phase</th><th>Runtime</th><th>Description</th></tr></thead>
          <tbody>
            ${state.tools.tools
              .map(
                (t) => `
                  <tr>
                    <td><code>${escapeHtml(t.id)}</code></td>
                    <td><span class="badge ${t.level === "EXECUTE" ? "badge-danger" : t.level === "PROPOSE" ? "badge-warn" : "badge-ok"}">${escapeHtml(t.level)}</span></td>
                    <td style="white-space:nowrap;">${escapeHtml(t.phase)}</td>
                    <td style="white-space:nowrap;">${t.runtime_enabled ? "Enabled" : "Blocked / Planned"}</td>
                    <td style="color:var(--text-secondary);">${escapeHtml(t.description)}</td>
                  </tr>
                `
              )
              .join("")}
          </tbody>
        </table>
      </div>

      <div class="panel-card">
        <div class="panel-card-head">
          <h3>Recent Activity Log</h3>
          <div class="tab-bar">
            ${["all", "info", "warn", "error", "security"]
              .map((sev) => `<button class="tab-btn ${state.activitySeverity === sev ? "active" : ""}" data-sev-filter="${sev}" type="button">${sev}</button>`)
              .join("")}
          </div>
        </div>
        <table class="data-table">
          <thead><tr><th>Time</th><th>Event</th><th>Severity</th><th>Message</th></tr></thead>
          <tbody>
            ${
              state.activity.length
                ? state.activity
                    .slice(0, 30)
                    .map(
                      (ev) => `
                        <tr>
                          <td style="white-space:nowrap;">${escapeHtml(formatTimeShort(ev.created_at))}</td>
                          <td><code>${escapeHtml(ev.event_type)}</code></td>
                          <td><span class="badge ${ev.severity === "security" || ev.severity === "error" ? "badge-danger" : ev.severity === "warn" ? "badge-warn" : ""}">${escapeHtml(ev.severity)}</span></td>
                          <td style="color:var(--text-secondary);">${escapeHtml(ev.message)}</td>
                        </tr>
                      `
                    )
                    .join("")
                : `<tr><td colspan="4" style="color:var(--text-muted);">No events matching filter.</td></tr>`
            }
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById("sec-emergency-btn").addEventListener("click", async () => {
    await api.post("/api/tools/emergency-stop", { active: !state.tools.emergency_stop });
    await refreshSystemStatus();
    await renderSecurityView();
  });
  document.getElementById("sec-pass-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/auth/setup", { passphrase: document.getElementById("sec-pass-in").value });
      document.getElementById("sec-pass-in").value = "";
      toast("Owner passphrase configured", "ok");
      await refreshSystemStatus();
      await renderSecurityView();
    } catch (err) {
      toast(err.message, "error");
    }
  });
  document.getElementById("sec-lock-btn")?.addEventListener("click", async () => {
    await api.post("/api/auth/logout");
    await bootstrap();
  });
  document.getElementById("sec-revoke-btn").addEventListener("click", async () => {
    await api.post("/api/auth/revoke-all");
    toast("All sessions revoked", "ok");
    await bootstrap();
  });
  c.querySelectorAll("[data-sev-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activitySeverity = btn.dataset.sevFilter;
      renderSecurityView();
    });
  });
}

function downloadJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

bootstrap();
