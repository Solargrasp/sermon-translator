// "Before Start" checks: nothing is downloaded without asking.
// Shows a popup when Ollama (offline translation) or the speech model is missing.
const $ = (id) => document.getElementById(id);
const gb = (b) => (b / 1e9).toFixed(1) + " GB";
const dialog = $("offlineDialog");

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

function needs(st, settings) {
  const o = st.ollama;
  // Offline backup only makes sense in Hybrid: in Full Cloud, no internet means no speech recognition either.
  const wantsOllama = settings.mode === "local" || (settings.mode === "hybrid" && settings.fallback_to_local);
  return {
    speech: !st.speech_ready,
    ollama: wantsOllama && (!o.found || !o.model_ready),
    program: wantsOllama && !o.found,
  };
}

function button(label, sub, cls, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = cls || "";
  b.textContent = label;
  if (sub) { const s = document.createElement("small"); s.textContent = sub; b.append(s); }
  b.addEventListener("click", onClick);
  return b;
}

function para(text, cls) {
  const p = document.createElement("p");
  p.textContent = text;
  if (cls) p.className = cls;
  return p;
}

/**
 * Resolves to "start" when everything needed is available, "cancel" otherwise.
 * `getSettings` returns the latest settings (they can change while the popup is open).
 */
export function ensureReady(getSettings) {
  return new Promise(async (resolve) => {
    let st = await api("/api/offline");
    let n = needs(st, getSettings());
    if (!n.speech && !n.ollama) return resolve("start");

    const finish = (result) => { dialog.close(); resolve(result); };
    dialog.onclose = () => resolve("cancel");  // Esc

    function render(message = "", isError = false) {
      const settings = getSettings();
      n = needs(st, settings);
      if (!n.speech && !n.ollama) return finish("start");
      const local = settings.mode === "local";
      const o = st.ollama;
      $("offlineTitle").textContent = n.program ? "Offline translation (Ollama) not found"
        : n.ollama ? "Translation model not downloaded" : "Speech model not downloaded yet";

      const body = $("offlineBody");
      body.replaceChildren();
      if (n.program) {
        body.append(para("Ollama translates on this computer without internet. " + (local
          ? "Full Local mode needs it."
          : "In Hybrid mode it's an optional backup, used only if the internet drops.")));
      } else if (n.ollama) {
        body.append(para(`Ollama was found, but the translation model ${settings.ollama_model} isn't downloaded yet.`));
      }
      if (n.speech) {
        body.append(para((n.ollama ? "The speech recognition model also needs" : "The speech recognition model needs") +
          ` to be downloaded once (about ${gb(st.sizes.speech)}). After that it starts in seconds.`));
      }

      const total = (n.speech ? st.sizes.speech : 0) + (n.program ? st.sizes.ollama : 0) + (n.ollama ? st.sizes.model : 0);
      const parts = [n.speech && "speech model", n.program && "Ollama", n.ollama && "translation model"].filter(Boolean);
      const actions = $("offlineActions");
      actions.replaceChildren();
      if (n.program) {
        actions.append(button("Choose Ollama location…", "If Ollama is already on this computer or a drive", "", choose));
      }
      actions.append(button(n.program ? "Download Ollama" : "Download",
        `${parts.join(" + ")}: about ${gb(total)}`, "primary",
        () => download({ speech: n.speech, ollama: n.program, model: n.ollama })));
      if (n.ollama) {
        actions.append(local
          ? button("Use cloud translation instead", "Switch to Hybrid mode (needs an Anthropic API key)", "", useCloud)
          : button("Continue without offline backup", "Cloud translation only; you won't be asked again", "", skip));
      }
      actions.append(button("Cancel", "", "cancel", () => finish("cancel")));

      $("offlineMsg").textContent = message;
      $("offlineMsg").classList.toggle("warn-text", isError);
    }

    function busy(on) {
      $("offlineActions").querySelectorAll("button").forEach((b) => (b.disabled = on && !b.classList.contains("cancel")));
    }

    async function choose() {
      try {
        let r = await api("/api/offline/choose", {});
        if (!r.desktop) {
          const path = prompt("Where is Ollama? Paste the full path to ollama.exe (Windows) or Ollama.app (Mac):");
          if (!path) return;
          r = await api("/api/offline/path", { path });
        }
        if (r.cancelled) return;
        st = await api("/api/offline");
        render(`Using Ollama at ${r.path}`);
      } catch (e) { render(e.message, true); }
    }

    async function download(what) {
      busy(true);
      const bar = $("offlineProgress");
      try {
        await api("/api/offline/download", what);
        bar.hidden = false;
        for (;;) {
          await new Promise((r) => setTimeout(r, 1000));
          st = await api("/api/offline");
          const job = st.job;
          bar.classList.toggle("indeterminate", job.fraction == null);
          bar.firstElementChild.style.width = job.fraction != null ? Math.round(job.fraction * 100) + "%" : "0";
          $("offlineMsg").textContent = `${job.message || ""}${job.fraction != null ? " " + Math.round(job.fraction * 100) + "%" : ""}`;
          if (!job.running) {
            bar.hidden = true;
            busy(false);
            if (job.error) return render("✗ " + job.error + " You can try again.", true);
            return render("Download complete.");
          }
        }
      } catch (e) { bar.hidden = true; busy(false); render(e.message, true); }
    }

    async function skip() {
      await api("/api/offline/skip", {});
      getSettings().fallback_to_local = false;
      render();
    }

    async function useCloud() {
      await api("/api/settings", { mode: "hybrid", fallback_to_local: false });
      Object.assign(getSettings(), { mode: "hybrid", fallback_to_local: false });
      finish("settings-changed");
    }

    render();
    dialog.showModal();
  });
}
