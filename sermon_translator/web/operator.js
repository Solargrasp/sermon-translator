import { connectFeed, CaptionList, el } from "/static/common.js";
import { ensureReady } from "/static/offline.js";
import { lang, setLanguage } from "/static/i18n.js";

const $ = (id) => document.getElementById(id);
let state = null;
let pipelineState = "idle";
const latencies = [];
const speeds = [];

const captions = new CaptionList($("captions"), {
  lang: "en", showSource: true, showNotes: true,
  onRemove: (id) => api("/api/remove-line", { id }).catch((e) => addWarning(e.message)),
});

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
  return res.json();
}

// ---------- 한국어 / English ----------
{
  const b = $("langBtn");
  b.textContent = lang === "ko" ? "English" : "한국어";
  b.title = lang === "ko" ? "앱을 영어로 표시 (Show the app in English)" : "Show the app in Korean (앱을 한국어로 표시)";
  b.lang = lang === "ko" ? "en" : "ko";
  b.addEventListener("click", () => setLanguage(lang === "ko" ? "en" : "ko"));
}

// ---------- tabs ----------
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("active", x === b));
  document.querySelectorAll(".tab").forEach((t) => (t.hidden = t.id !== `tab-${b.dataset.tab}`));
}));

// ---------- state ----------
async function refresh() {
  state = await api("/api/state");
  const s = state.settings;
  document.querySelectorAll("#modes button").forEach((b) => b.classList.toggle("active", b.dataset.mode === s.mode));

  const dev = $("device");
  dev.replaceChildren(el("option", "", "System default input"));
  dev.firstChild.value = "";
  for (const d of state.devices) {
    const o = el("option", "", d.name + (d.default ? " (default)" : ""));
    o.value = d.index;
    dev.append(o);
  }
  dev.value = s.input_device ?? "";

  const cm = $("claude_model");
  cm.replaceChildren(...state.claude_models.map((m) => { const o = el("option", "", m); o.value = m; return o; }));
  for (const id of ["local_asr_model", "local_asr_engine", "claude_model", "claude_effort", "ollama_model", "ollama_url"])
    $(id).value = s[id];
  renderTiming(s);
  if (document.activeElement !== $("sermon_passage")) $("sermon_passage").value = s.sermon_passage || "";
  if (document.activeElement !== $("sermon_topic")) $("sermon_topic").value = s.sermon_topic || "";
  for (const id of ["fallback_to_local", "lan_access", "save_transcripts"]) $(id).checked = s[id];
  document.querySelector('[data-lang="ja"]').checked = s.target_langs.includes("ja");

  renderKeysSummary(s);
  renderVoice(s);
  const hw = state.hardware || {};
  $("hardwareInfo").textContent = hw.engine
    ? `Detected: ${hw.gpus.length ? hw.gpus.join(", ") : "no graphics card reported"}. Speech recognition will run on: ${hw.engine_label}.`
    : "";
  $("cloud_asr_provider").value = s.cloud_asr_provider;
  $("elevenlabs_model").value = s.elevenlabs_model;
  for (const k of ["anthropic", "openai", "elevenlabs"]) {
    const ks = $(`ks-${k}`);
    ks.textContent = state.keys[k] ? "✓ Key saved" : "No key saved";
    ks.className = "keystate " + (state.keys[k] ? "ok" : "missing");
  }
  $("viewerUrl").textContent = state.viewer_url;
  $("overlayUrl").textContent = state.viewer_url.replace("/view", "/overlay");
  renderDisplay(state.display);
  renderPresenter(state.presenter);
  $("transcriptDir").textContent = s.save_transcripts ? `Saved to ${state.transcript_dir}` : "Transcript saving is off.";
  renderStatus(state.status);
}

function renderStatus(st) {
  pipelineState = st.state;
  const pill = $("status");
  pill.className = "pill " + st.state;
  pill.textContent = { idle: "Idle", loading: st.message || "Loading…", running: "● Live", error: "Error: " + st.message }[st.state] || st.state;
  pill.title = st.message || "";
  const btn = $("startBtn");
  const active = st.state === "running" || st.state === "loading";
  btn.textContent = active ? "Stop" : "Start";
  btn.className = active ? "danger" : "primary";
  document.querySelectorAll("#modes button").forEach((b) => (b.disabled = active));
  $("usageSection").hidden = active;  // cost info is for after the service, not during it
  const e = st.engines || {};
  $("asrEngine").textContent = e.asr || "–";
  $("mtEngine").textContent = e.mt || "–";
  $("fbEngine").textContent = e.fallback || "none";
}

function addWarning(msg) {
  const w = $("warnings");
  const d = el("div", "", "⚠ " + msg);
  w.prepend(d);
  while (w.children.length > 4) w.lastChild.remove();
  setTimeout(() => d.remove(), 20000);
}

// ---------- actions ----------
document.querySelectorAll("#modes button").forEach((b) => b.addEventListener("click", async () => {
  try { await api("/api/settings", { mode: b.dataset.mode }); await refresh(); }
  catch (e) { addWarning(e.message); }
}));

$("device").addEventListener("change", async (e) => {
  try { await api("/api/settings", { input_device: e.target.value === "" ? null : Number(e.target.value) }); }
  catch (err) { addWarning(err.message); refresh(); }
});

// Why Start didn't work, shown in the red banner above the captions (not in the side panel,
// where it's easy to miss), with a button that goes straight to the fix.
function startProblem(message, tab) {
  problems.start = message;
  problemTabs.start = tab || null;
  renderProblems();
}

$("startBtn").addEventListener("click", async () => {
  if (pipelineState === "running" || pipelineState === "loading") return api("/api/stop", {});
  startProblem(null);
  const s0 = state.settings;
  const keyName = { anthropic: "Anthropic (Claude)", elevenlabs: "ElevenLabs", openai: "OpenAI" };
  const modeName = { local: "Full Local", hybrid: "Hybrid", cloud: "Full Cloud" }[s0.mode];
  // Keys first: no point downloading anything if the mode can't run anyway.
  const missing = [];
  if (s0.mode !== "local" && !state.keys.anthropic) missing.push("anthropic");
  if (s0.mode === "cloud" && !state.keys[s0.cloud_asr_provider]) missing.push(s0.cloud_asr_provider);
  if (missing.length) {
    const names = missing.map((k) => keyName[k]).join(" and ");
    startProblem(`${modeName} mode needs an API key for ${names}, and none is saved. `
      + `Add it in the API keys tab, or switch to Full Local mode (no keys needed).`, "keys");
    return;
  }
  // Ask before anything is downloaded (Ollama, translation model, speech model).
  const ready = await ensureReady(() => state.settings);
  if (ready === "cancel") return;
  if (ready === "settings-changed") await refresh();
  $("empty").hidden = true;
  try { await api("/api/start", {}); }
  catch (e) { startProblem(e.message); }
});

$("saveSettings").addEventListener("click", async () => {
  const body = {
    target_langs: ["en", ...(document.querySelector('[data-lang="ja"]').checked ? ["ja"] : [])],
    local_asr_model: $("local_asr_model").value,
    local_asr_engine: $("local_asr_engine").value,
    claude_model: $("claude_model").value,
    claude_effort: $("claude_effort").value,
    ollama_model: $("ollama_model").value.trim(),
    ollama_url: $("ollama_url").value.trim(),
    fallback_to_local: $("fallback_to_local").checked,
    lan_access: $("lan_access").checked,
    save_transcripts: $("save_transcripts").checked,
  };
  try { await api("/api/settings", body); $("saveMsg").textContent = "Saved ✓"; await refresh(); }
  catch (e) { $("saveMsg").textContent = e.message; }
  setTimeout(() => ($("saveMsg").textContent = ""), 3000);
});

async function testTranslation(engine) {
  const r = $("testResult");
  r.hidden = false;
  r.textContent = "Translating…";
  const res = await api("/api/test-translation", { engine, text: $("testText").value });
  r.textContent = res.ok ? `${res.text}\n\n— ${res.engine}, ${res.ms} ms` : "✗ " + res.error;
}
$("testClaude").addEventListener("click", () => testTranslation("claude"));
$("testOllama").addEventListener("click", () => testTranslation("ollama"));

$("saveKeys").addEventListener("click", async () => {
  const body = {};
  for (const k of ["anthropic", "openai", "elevenlabs"]) {
    const v = $(`key-${k}`).value.trim();
    if (v) body[k] = v;
    $(`key-${k}`).value = "";
  }
  await api("/api/keys", body);
  await refresh();
});

// ---------- API keys: what's needed for the current mode ----------
function renderKeysSummary(s) {
  const k = state.keys;
  const asrName = s.cloud_asr_provider === "elevenlabs" ? "ElevenLabs" : "OpenAI";
  const need = { local: [], hybrid: ["anthropic"], cloud: ["anthropic", s.cloud_asr_provider] }[s.mode] || [];
  const label = { anthropic: "Anthropic", openai: "OpenAI", elevenlabs: "ElevenLabs" };
  const missing = need.filter((n) => !k[n]);
  const modeName = { local: "Full Local", hybrid: "Hybrid", cloud: "Full Cloud" }[s.mode];
  let text = `Current mode: ${modeName}. `;
  if (!need.length) text += "No API keys needed: everything runs on this computer.";
  else if (!missing.length) text += `All needed keys are saved (${need.map((n) => label[n]).join(" + ")}). ✓`;
  else text += `Still needed: ${missing.map((n) => label[n]).join(" and ")}.`;
  if (s.mode === "cloud") text += ` Speech recognition: ${asrName}.`;
  $("keysSummary").textContent = text;
  $("keysSummary").classList.toggle("warn-text", missing.length > 0);
}

$("elevenlabs_model").addEventListener("change", async (e) => {
  try { await api("/api/settings", { elevenlabs_model: e.target.value.trim() || "scribe_v2" }); await refresh(); }
  catch (err) { addWarning(err.message); refresh(); }
});

async function runTest(button, resultId, call) {
  const r = $(resultId);
  r.hidden = false;
  r.classList.remove("warn-text");
  r.textContent = "Testing…";
  button.disabled = true;
  try {
    const res = await call();
    r.textContent = res.ok ? res.message : "✗ " + res.error;
    r.classList.toggle("warn-text", !res.ok);
  } catch (e) { r.textContent = "✗ " + e.message; r.classList.add("warn-text"); }
  button.disabled = false;
}
$("testSpeechKey").addEventListener("click", (e) => runTest(e.target, "testSpeechKeyResult", async () => {
  const res = await api("/api/test-speech", { provider: $("cloud_asr_provider").value });
  return res.ok ? { ok: true, message: `✓ Works: ${res.engine} answered in ${res.ms} ms.` } : res;
}));
$("testClaudeKey").addEventListener("click", (e) => runTest(e.target, "testClaudeKeyResult", async () => {
  const res = await api("/api/test-translation", { engine: "claude" });
  return res.ok ? { ok: true, message: `✓ Works (${res.ms} ms): ${res.text}` } : res;
}));

// ---------- voice detection threshold ----------
const toDb = (rms) => 20 * Math.log10(Math.max(rms, 1e-6));
const dbPct = (db) => Math.max(0, Math.min(100, (db + 60) / 60 * 100));  // meter shows -60..0 dB
let dragging = false;

function renderVoice(s) {
  const manual = s.voice_threshold_mode === "manual";
  document.querySelectorAll("#voiceSeg button").forEach((b) => {
    const on = b.dataset.v === s.voice_threshold_mode;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", String(on));
  });
  $("voiceManual").hidden = !manual;
  if (!dragging) $("voiceDb").value = s.voice_threshold_db;
  $("voiceDbLabel").textContent = `${Math.round(s.voice_threshold_db)} dB`;
  $("voiceHint").textContent = manual
    ? "Sound louder than the line counts as voice. Set it just above where the bar sits when nobody is speaking, and below where it goes when the pastor speaks."
    : "Learns the room's background noise by itself. The line shows the current threshold; switch to Manual if speech is missed or noise gets through.";
  if (manual) $("thresholdMark").style.left = dbPct(s.voice_threshold_db) + "%";
}

async function setVoice(change) {
  const r = await api("/api/voice", change);
  Object.assign(state.settings, r);
  renderVoice(state.settings);
}
$("voiceSeg").addEventListener("click", (e) => e.target.dataset.v && setVoice({ voice_threshold_mode: e.target.dataset.v }));
$("voiceDb").addEventListener("input", (e) => {
  dragging = true;
  $("voiceDbLabel").textContent = `${e.target.value} dB`;
  $("thresholdMark").style.left = dbPct(Number(e.target.value)) + "%";
});
$("voiceDb").addEventListener("change", async (e) => {
  await setVoice({ voice_threshold_db: Number(e.target.value) });
  dragging = false;
});

// ---------- this sermon (passage & topic, live) ----------
async function saveSermon(change) {
  try {
    const r = await api("/api/sermon", change);
    state.settings.sermon_passage = r.passage;
    state.settings.sermon_topic = r.topic;
    $("sermonMsg").textContent = "Saved ✓";
    setTimeout(() => ($("sermonMsg").textContent = ""), 2500);
  } catch (e) { addWarning(e.message); }
}
for (const [id, key] of [["sermon_passage", "passage"], ["sermon_topic", "topic"]]) {
  $(id).addEventListener("change", () => saveSermon({ [key]: $(id).value.trim() }));
  $(id).addEventListener("keydown", (e) => e.key === "Enter" && $(id).blur());
}
$("sermonClear").addEventListener("click", () => {
  $("sermon_passage").value = $("sermon_topic").value = "";
  saveSermon({ passage: "", topic: "" });
});

// ---------- caption length (live) ----------
const TIMING_DEFAULTS = { soft_max_seconds: 4, max_chunk_seconds: 7, silence_ms: 450, min_caption_words: 4 };
function timingLabel(input) {
  const v = Number(input.value), unit = input.dataset.unit;
  if (input.id === "min_caption_words") return v <= 1 ? "— (off)" : `${v} words`;
  return unit === "ms" ? `${v} ms` : `${v} s`;
}
function renderTiming(s) {
  document.querySelectorAll("[data-timing]").forEach((i) => {
    if (s[i.id] !== undefined) i.value = s[i.id];
    $(i.id + "Val").textContent = timingLabel(i);
  });
}
async function setTiming(change) {
  try {
    const r = await api("/api/timing", change);
    Object.assign(state.settings, r);
    renderTiming(state.settings);
  } catch (e) { addWarning(e.message); }
}
document.querySelectorAll("[data-timing]").forEach((i) => {
  i.addEventListener("input", () => ($(i.id + "Val").textContent = timingLabel(i)));
  i.addEventListener("change", () => setTiming({ [i.id]: Number(i.value) }));
});
$("timingReset").addEventListener("click", () => setTiming(TIMING_DEFAULTS));

// ---------- lasting problems (shown above the captions until they're fixed) ----------
const problems = {};
const problemTabs = {};  // stage -> settings tab that fixes it
function renderProblems() {
  const box = $("problems");
  box.replaceChildren(...Object.entries(problems).filter(([, m]) => m).map(([stage, m]) => {
    const d = el("div", "problem");
    const title = { speech: "Nothing is being recognised. ", translation: "Nothing is being translated. ",
                    listening: "No speech detected. ", start: "Couldn't start. ",
                    speed: "Falling behind. " }[stage] || "";
    d.append(el("b", "", title), el("span", "", m));
    const tab = problemTabs[stage] || (stage === "speed" ? "settings" : /API key/.test(m) ? "keys" : null);
    if (tab) {
      const b = el("button", "problem-fix", tab === "keys" ? "Open API keys" : "Open settings");
      b.addEventListener("click", () => document.querySelector(`.tabs button[data-tab="${tab}"]`).click());
      d.append(b);
    }
    return d;
  }));
}

$("cloud_asr_provider").addEventListener("change", async (e) => {
  try { await api("/api/settings", { cloud_asr_provider: e.target.value }); await refresh(); }
  catch (err) { addWarning(err.message); refresh(); }
});

// ---------- audience screen ----------
let display = {};
let presenter = { desktop: false, open: false, screens: 0 };
let browserAudience = null;  // fallback window when running in a browser instead of the app

function renderDisplay(d) {
  if (!d) return;
  display = d;
  document.querySelectorAll("#spacingSeg button").forEach((b) => b.classList.toggle("active", b.dataset.v === d.spacing));
  document.querySelectorAll("#sizeSeg button").forEach((b) => b.classList.toggle("active", b.dataset.v === d.size));
  $("showKorean").checked = d.show_korean;
  $("showQr").checked = d.show_qr;
  $("blankBtn").classList.toggle("blank-on", d.blank);
  $("blankBtn").textContent = d.blank ? "Blanked" : "Blank";
  $("preview").classList.toggle("blanked", d.blank);
}

function renderPresenter(p) {
  if (p) presenter = p;
  const open = presenter.open || (browserAudience && !browserAudience.closed);
  $("presentBtn").classList.toggle("on", !!open);
  $("presentBtn").textContent = open ? "Audience screen: On" : "Audience screen";
  let hint;
  if (!presenter.desktop) hint = "Running in a browser: the audience screen opens as a new window — drag it to the projector and press F11.";
  else if (presenter.screens > 1) hint = `${presenter.screens} screens detected. The audience screen opens full-screen on the projector. Press Esc on it to close.`;
  else hint = "Only one screen detected. Press Windows + P and choose “Extend” (Mac: System Settings → Displays → Extended), then open the audience screen.";
  $("presentHint").textContent = hint;
}

async function setDisplay(change) {
  renderDisplay(await api("/api/display", change));
}

$("presentBtn").addEventListener("click", async () => {
  if (!presenter.desktop) {
    if (browserAudience && !browserAudience.closed) { browserAudience.close(); browserAudience = null; }
    else browserAudience = window.open("/present", "audience", "popup,width=960,height=540");
    renderPresenter();
    return;
  }
  renderPresenter(await api("/api/presenter", { open: !presenter.open }));
});
$("blankBtn").addEventListener("click", () => setDisplay({ blank: !display.blank }));
$("clearBtn").addEventListener("click", () => api("/api/clear", {}));
document.addEventListener("keydown", (e) => {
  if (e.key.toLowerCase() === "b" && !document.querySelector("dialog[open]")
      && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
    setDisplay({ blank: !display.blank });
  }
});
$("spacingSeg").addEventListener("click", (e) => e.target.dataset.v && setDisplay({ spacing: e.target.dataset.v }));
$("sizeSeg").addEventListener("click", (e) => e.target.dataset.v && setDisplay({ size: e.target.dataset.v }));
$("showKorean").addEventListener("change", (e) => setDisplay({ show_korean: e.target.checked }));
$("showQr").addEventListener("change", (e) => setDisplay({ show_qr: e.target.checked }));

// Scale the 1920x1080 audience page down to fit the preview box.
function fitPreview() {
  const box = $("preview");
  box.querySelector("iframe").style.transform = `scale(${box.clientWidth / 1920})`;
}
new ResizeObserver(fitPreview).observe($("preview"));
// Keep the button state right if the audience window is closed some other way (e.g. Esc).
setInterval(async () => {
  if (presenter.desktop) renderPresenter(await api("/api/presenter"));
  else renderPresenter();
}, 3000);

// ---------- live feed ----------
connectFeed((ev) => {
  switch (ev.type) {
    case "status":
      renderStatus(ev);
      if (ev.state === "error") startProblem(ev.message);
      else if (ev.state === "running") startProblem(null);
      break;
    case "level":
      $("level").style.width = dbPct(toDb(ev.rms)) + "%";
      $("level").classList.toggle("over", ev.threshold != null && ev.rms >= ev.threshold);
      if (ev.threshold != null && !dragging) $("thresholdMark").style.left = dbPct(toDb(ev.threshold)) + "%";
      break;
    case "warning": addWarning(ev.message); break;
    case "display": renderDisplay(ev); break;
    case "clear": captions.clear(); latencies.length = 0; speeds.length = 0; break;
    case "remove": captions.remove(ev.id); break;
    case "problem": problems[ev.stage] = ev.message; renderProblems(); break;
    case "source":
    case "translation":
      $("empty").hidden = true;
      captions.handle(ev);
      if (ev.type === "translation" && ev.lang === "en") {
        latencies.push(ev.latency);
        if (latencies.length > 10) latencies.shift();
        const avg = latencies.reduce((a, b) => a + b, 0) / latencies.length;
        $("avgLatency").textContent = avg.toFixed(1) + " s";
        if (ev.rtf != null) {
          speeds.push(ev.rtf);
          if (speeds.length > 10) speeds.shift();
          const sp = speeds.reduce((a, b) => a + b, 0) / speeds.length;
          $("asrSpeed").textContent = `${sp.toFixed(2)}× ${sp < 0.9 ? "(keeping up)" : "(too slow)"}`;
          $("asrSpeed").classList.toggle("warn-text", sp >= 0.9);
        }
      }
      break;
  }
});

refresh();
