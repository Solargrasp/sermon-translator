import { connectFeed, CaptionList, el } from "/static/common.js";

const $ = (id) => document.getElementById(id);
let state = null;
let pipelineState = "idle";
const latencies = [];

const captions = new CaptionList($("captions"), { lang: "en", showSource: true });

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
  return res.json();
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
  for (const id of ["local_asr_model", "claude_model", "claude_effort", "ollama_model", "ollama_url",
                    "silence_ms", "soft_max_seconds", "max_chunk_seconds"]) $(id).value = s[id];
  for (const id of ["fallback_to_local", "lan_access", "save_transcripts"]) $(id).checked = s[id];
  document.querySelector('[data-lang="ja"]').checked = s.target_langs.includes("ja");

  for (const k of ["anthropic", "openai"]) {
    const ks = $(`ks-${k}`);
    ks.textContent = state.keys[k] ? "✓ Key saved" : "No key saved";
    ks.className = "keystate " + (state.keys[k] ? "ok" : "missing");
  }
  $("viewerUrl").textContent = state.viewer_url;
  $("overlayUrl").textContent = state.viewer_url.replace("/view", "/overlay");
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

$("startBtn").addEventListener("click", async () => {
  if (pipelineState === "running" || pipelineState === "loading") return api("/api/stop", {});
  const s = state.settings;
  if (s.mode !== "local" && !state.keys.anthropic) {
    addWarning("Add an Anthropic API key (API keys tab), or switch to Full Local mode.");
    return;
  }
  if (s.mode === "cloud" && !state.keys.openai) {
    addWarning("Full Cloud mode needs an OpenAI API key for speech recognition.");
    return;
  }
  captions.clear();
  $("empty").hidden = true;
  await api("/api/start", {});
});

$("saveSettings").addEventListener("click", async () => {
  const num = (id) => Number($(id).value);
  const body = {
    target_langs: ["en", ...(document.querySelector('[data-lang="ja"]').checked ? ["ja"] : [])],
    local_asr_model: $("local_asr_model").value,
    claude_model: $("claude_model").value,
    claude_effort: $("claude_effort").value,
    ollama_model: $("ollama_model").value.trim(),
    ollama_url: $("ollama_url").value.trim(),
    fallback_to_local: $("fallback_to_local").checked,
    lan_access: $("lan_access").checked,
    save_transcripts: $("save_transcripts").checked,
    silence_ms: num("silence_ms"),
    soft_max_seconds: num("soft_max_seconds"),
    max_chunk_seconds: num("max_chunk_seconds"),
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
  for (const k of ["anthropic", "openai"]) {
    const v = $(`key-${k}`).value.trim();
    if (v) body[k] = v;
    $(`key-${k}`).value = "";
  }
  await api("/api/keys", body);
  await refresh();
});

async function loadGlossary() { $("glossaryText").value = (await api("/api/glossary")).text; }
$("saveGlossary").addEventListener("click", async () => {
  const r = await api("/api/glossary", { text: $("glossaryText").value });
  $("glossaryMsg").textContent = `Saved ${r.entries} terms ✓ (applies on next Start)`;
  setTimeout(() => ($("glossaryMsg").textContent = ""), 4000);
});
$("resetGlossary").addEventListener("click", async () => {
  if (!confirm("Replace the glossary with the default list?")) return;
  $("glossaryText").value = (await api("/api/glossary/reset", {})).text;
});

// ---------- live feed ----------
connectFeed((ev) => {
  switch (ev.type) {
    case "status": renderStatus(ev); if (ev.state === "error") addWarning(ev.message); break;
    case "level": $("level").style.width = Math.min(100, Math.sqrt(ev.rms) * 220) + "%"; break;
    case "warning": addWarning(ev.message); break;
    case "source":
    case "translation":
      $("empty").hidden = true;
      captions.handle(ev);
      if (ev.type === "translation" && ev.lang === "en") {
        latencies.push(ev.latency);
        if (latencies.length > 10) latencies.shift();
        const avg = latencies.reduce((a, b) => a + b, 0) / latencies.length;
        $("avgLatency").textContent = avg.toFixed(1) + " s";
      }
      break;
  }
});

refresh();
loadGlossary();
