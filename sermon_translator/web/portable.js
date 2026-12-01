// Settings → Portable mode (USB drive).
const $ = (id) => document.getElementById(id);
const gb = (b) => (b / 1e9).toFixed(1) + " GB";
let polling = null;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

function item(text, state) {
  const li = document.createElement("li");
  li.textContent = text;
  if (state) li.className = state;
  return li;
}

function render(s) {
  $("portableOff").hidden = s.enabled || !s.can_enable;
  $("portableOn").hidden = !s.enabled;
  if (!s.enabled) {
    $("portableIntro").textContent = s.can_enable
      ? `Store everything (settings, glossary, API key, transcripts, speech model and offline translation) in a folder next to the app, so you can run it from a USB drive on any ${s.computer === "Mac" ? "Mac" : "PC"}. Currently: ${s.app_folder}`
      : "Available in the installed app. Install it onto your USB drive (Windows installer: tick “Portable”), or copy the Mac app onto the drive, then turn it on here.";
    if (s.translocated) $("portableIntro").textContent =
      "macOS is running this app from a temporary copy. Move it with Finder onto your drive (or into Applications), then open it again.";
    return;
  }
  $("portableIntro").textContent = `On. Everything is stored in ${s.data_dir}`;
  const list = $("portableChecklist");
  list.replaceChildren(
    item(`Settings, glossary, transcripts and usage on this drive`, "ok"),
    item(s.key_on_drive ? "API key on this drive" : "No API key on this drive (fine for Full Local mode)", s.key_on_drive ? "ok" : ""),
    item(`Speech model (${s.speech_model.name}) for ${s.computer}${s.speech_model.ready ? "" : ": not downloaded yet"}`, s.speech_model.ready ? "ok" : ""),
    item(`Offline translation program (Ollama) for ${s.computer}${s.ollama.installed ? "" : ": not downloaded yet"}`, s.ollama.installed ? "ok" : ""),
    item(`Translation model ${s.ollama.model}${s.ollama.model_ready ? "" : ": not downloaded yet"}`, s.ollama.model_ready ? "ok" : ""),
  );
  let drive = `Drive: ${s.filesystem || "unknown format"}, ${gb(s.free_bytes)} free`;
  if (s.needed_bytes) drive += `, about ${gb(s.needed_bytes)} needed to finish`;
  $("portableDrive").textContent = drive + ".";
  $("portableDrive").classList.toggle("warn-text", s.fat || s.free_bytes < s.needed_bytes);
  if (s.fat) $("portableDrive").textContent += " This drive is FAT32, which can't store files over 4 GB (the translation model is 4.7 GB). Reformat it as exFAT to use offline translation; reformatting erases the drive.";
  else if (s.free_bytes < s.needed_bytes) $("portableDrive").textContent += " Not enough free space.";

  const ready = s.speech_model.ready && s.ollama.installed && s.ollama.model_ready;
  const job = s.job || {};
  $("portablePrepare").disabled = !!job.running || ready;
  $("portablePrepare").textContent = ready ? "Drive ready for offline use ✓" : "Prepare this drive for offline use";
  const bar = $("portableProgress");
  bar.hidden = !job.running;
  bar.classList.toggle("indeterminate", job.running && job.fraction == null);
  bar.firstElementChild.style.width = job.fraction != null ? Math.round(job.fraction * 100) + "%" : "0";
  $("portableMsg").textContent = job.error ? "✗ " + job.error
    : job.running ? `${job.message}${job.fraction != null ? " " + Math.round(job.fraction * 100) + "%" : ""}`
    : job.done ? job.message
    : (ready ? "" : `${s.computer} note: a drive prepared on a ${s.computer === "Mac" ? "PC" : "Mac"} also needs this step once on a ${s.computer}, because the programs differ. The translation model is shared.`);
  $("portableMsg").classList.toggle("warn-text", !!job.error);

  clearTimeout(polling);
  if (job.running) polling = setTimeout(refresh, 1000);
}

async function refresh() {
  try { render(await api("/api/portable")); } catch (e) { $("portableIntro").textContent = e.message; }
}

$("portableEnable").addEventListener("click", async () => {
  const copyKey = $("portableCopyKey").checked;
  if (!confirm("Turn on portable mode? Your settings and glossary are copied next to the app" +
               (copyKey ? ", including your API key." : ".") + " You'll need to restart the app.")) return;
  try {
    const r = await api("/api/portable/enable", { copy_key: copyKey });
    alert(`Portable mode is on. Close Sermon Translator and open it again.\n\nData folder: ${r.data_dir}`);
    refresh();
  } catch (e) { alert(e.message); }
});

$("portableDisable").addEventListener("click", async () => {
  if (!confirm("Turn off portable mode? The data on the drive is kept. After restarting, the app uses this computer's own settings again.")) return;
  await api("/api/portable/disable", {});
  alert("Portable mode will be off after you restart Sermon Translator.");
  refresh();
});

$("portablePrepare").addEventListener("click", async () => {
  try {
    render({ ...(await api("/api/portable")), job: await api("/api/portable/prepare", { speech: true, translation: true }) });
    refresh();
  } catch (e) { $("portableMsg").textContent = "✗ " + e.message; $("portableMsg").classList.add("warn-text"); }
});

document.querySelector('.tabs button[data-tab="settings"]').addEventListener("click", refresh);
refresh();
