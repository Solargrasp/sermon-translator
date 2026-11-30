// Glossary table editor: add/edit/delete terms, mark exact replacements, search, validate.
const $ = (id) => document.getElementById(id);
const dialog = $("glossaryDialog");
const tbody = $("glossRows");

let rows = [];        // [{ko, en, ja, exact}]
let saved = "";       // JSON snapshot of rows at load/save, to detect unsaved changes
let textMode = false;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(res.statusText);
  return res.json();
}

// Same rules as glossary.py: "! " prefix = exact, "#" = comment.
function parseText(text) {
  const out = [];
  for (let line of text.split("\n")) {
    line = line.trim();
    if (!line || line.startsWith("#")) continue;
    const exact = line.startsWith("!");
    if (exact) line = line.slice(1).trim();
    const [ko = "", en = "", ja = ""] = line.split("=").map((x) => x.trim());
    if (ko && en) out.push({ ko, en, ja, exact });
  }
  return out;
}
function toText(list) {
  return ["# Korean = English = Japanese   (Japanese optional)",
          "# A leading \"!\" means exact replacement: always output exactly this text.",
          ...list.filter((r) => r.ko.trim() && r.en.trim())
                 .map((r) => (r.exact ? "! " : "") + [r.ko, r.en, r.ja].map((x) => x.trim()).filter((x, i) => x || i < 2).join(" = "))]
    .join("\n") + "\n";
}
const norm = (s) => s.replace(/\s+/g, "");
const snapshot = () => JSON.stringify(currentRows().filter((r) => r.ko.trim() || r.en.trim()));
const isDirty = () => snapshot() !== saved;

function currentRows() {
  if (textMode) return parseText($("glossText").value);
  return rows;
}

// ---------- validation ----------
function problems() {
  const issues = new Map(); // index -> message
  const byKorean = new Map(); // normalized Korean -> row indexes
  rows.forEach((r, i) => {
    const k = norm(r.ko);
    if (k) byKorean.set(k, [...(byKorean.get(k) || []), i]);
  });
  rows.forEach((r, i) => {
    const ko = r.ko.trim(), en = r.en.trim();
    if (!ko && !en && !r.ja.trim()) return; // blank row: ignored on save
    const twins = (byKorean.get(norm(ko)) || []).filter((j) => j !== i);
    if (!ko) issues.set(i, "Korean is missing");
    else if (!en) issues.set(i, "English is missing");
    else if (/=/.test(ko + en + r.ja)) issues.set(i, "Remove the “=” sign");
    // Flag every copy, so the warning shows on the row you just typed too.
    else if (twins.length) issues.set(i, `Same Korean as row ${twins.map((j) => j + 1).join(", ")}`);
  });
  return issues;
}

function updateStatus() {
  const list = currentRows().filter((r) => r.ko.trim() && r.en.trim());
  const exact = list.filter((r) => r.exact).length;
  const issues = textMode ? new Map() : problems();
  tbody.querySelectorAll("tr").forEach((tr) => {
    const i = Number(tr.dataset.i);
    const msg = issues.get(i);
    tr.classList.toggle("invalid", !!msg);
    tr.querySelector(".row-msg").textContent = msg || "";
    tr.querySelectorAll("input[type=text]").forEach((inp) => inp.setAttribute("aria-invalid", msg ? "true" : "false"));
  });
  let text = `${list.length} terms · ${exact} exact`;
  if (issues.size) text += ` · ${issues.size} row${issues.size > 1 ? "s" : ""} need${issues.size > 1 ? "" : "s"} fixing`;
  else if (isDirty()) text += " · unsaved changes";
  $("glossStatus").textContent = text;
  $("glossStatus").classList.toggle("bad", issues.size > 0);
  $("glossSave").disabled = issues.size > 0;
}

// ---------- table ----------
function cell(i, field, label, placeholder) {
  const td = document.createElement("td");
  const inp = document.createElement("input");
  inp.type = "text";
  inp.value = rows[i][field];
  inp.placeholder = placeholder;
  inp.dataset.field = field;
  inp.setAttribute("aria-label", `${label}, row ${i + 1}`);
  inp.setAttribute("aria-describedby", `gmsg-${i}`);
  inp.addEventListener("input", () => { rows[i][field] = inp.value; updateStatus(); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); i === rows.length - 1 ? addRow(false) : focusRow(i + 1, field); }
  });
  td.append(inp);
  if (field === "ko") {
    const msg = document.createElement("div");
    msg.className = "row-msg";
    msg.id = `gmsg-${i}`;
    td.append(msg);
  }
  return td;
}

function render() {
  const q = $("glossSearch").value.trim().toLowerCase();
  tbody.replaceChildren();
  let visible = 0;
  rows.forEach((r, i) => {
    const match = !q || [r.ko, r.en, r.ja].some((x) => x.toLowerCase().includes(q)) || norm(r.ko).includes(norm(q));
    const tr = document.createElement("tr");
    tr.dataset.i = i;
    tr.hidden = !match;
    if (match) visible++;
    const num = document.createElement("td");
    num.className = "c-num";
    num.textContent = i + 1;

    const ex = document.createElement("td");
    ex.className = "c-exact";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = r.exact;
    cb.setAttribute("aria-label", `Exact replacement, row ${i + 1}`);
    cb.addEventListener("change", () => { rows[i].exact = cb.checked; updateStatus(); });
    ex.append(cb);

    const del = document.createElement("td");
    del.className = "c-del";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "icon-btn";
    btn.textContent = "✕";
    btn.title = "Delete this term";
    btn.setAttribute("aria-label", `Delete row ${i + 1}${r.ko ? " (" + r.ko + ")" : ""}`);
    btn.addEventListener("click", () => {
      rows.splice(i, 1);
      render();
      focusRow(Math.min(i, rows.length - 1), "ko");
    });
    del.append(btn);

    tr.append(num, cell(i, "ko", "Korean", "e.g. 새생명교회"), cell(i, "en", "English", "e.g. New Life Church"),
              cell(i, "ja", "Japanese", "optional"), ex, del);
    tbody.append(tr);
  });
  $("glossEmpty").hidden = visible > 0 || !rows.length;
  updateStatus();
}

function focusRow(i, field = "ko") {
  const inp = tbody.querySelector(`tr[data-i="${i}"] input[data-field="${field}"]`);
  if (inp) { inp.focus(); inp.scrollIntoView({ block: "nearest" }); }
}

function addRow(top = true) {
  if (textMode) setMode(false);
  $("glossSearch").value = "";
  const blank = { ko: "", en: "", ja: "", exact: false };
  // New terms go to the top: those are also the first spelling hints for speech recognition.
  if (top) rows.unshift(blank); else rows.push(blank);
  render();
  focusRow(top ? 0 : rows.length - 1);
}

function applyModeUI() {
  const text = textMode;
  $("glossTableWrap").hidden = text;
  $("glossTextWrap").hidden = !text;
  $("glossMode").textContent = text ? "Edit as table" : "Edit as text";
  $("glossSearch").disabled = text;
}

function setMode(text) {
  if (text === textMode) return;
  if (text) {
    $("glossText").value = toText(rows);
  } else {
    rows = parseText($("glossText").value);
  }
  textMode = text;
  applyModeUI();
  if (!text) render(); else updateStatus();
}

function load(data) {
  rows = data.entries.map((e) => ({ ko: e.ko, en: e.en, ja: e.ja || "", exact: !!e.exact }));
  textMode = false;  // always open in table view
  applyModeUI();
  $("glossSearch").value = "";
  render();
  saved = snapshot();
  updateStatus();
  refreshSummary(data.entries);
}

function refreshSummary(entries) {
  const exact = entries.filter((e) => e.exact).length;
  $("glossSummary").textContent = `${entries.length} terms, ${exact} exact.`;
}

// ---------- actions ----------
$("openGlossary").addEventListener("click", async () => {
  load(await api("/api/glossary"));
  dialog.showModal();
  focusRow(0);
});
$("glossAdd").addEventListener("click", () => addRow(true));
$("glossSearch").addEventListener("input", render);
$("glossMode").addEventListener("click", () => setMode(!textMode));
$("glossText").addEventListener("input", updateStatus);

async function save() {
  if (!textMode && problems().size) { updateStatus(); return; }
  const entries = currentRows().filter((r) => r.ko.trim() && r.en.trim());
  const data = await api("/api/glossary", { entries });
  load(data);
  $("glossStatus").textContent = `Saved ✓ ${data.entries.length} terms. Applies the next time you press Start.`;
}
$("glossSave").addEventListener("click", save);

$("glossReset").addEventListener("click", async () => {
  if (!confirm("Replace the whole glossary with the default list of church terms? Your own terms will be removed.")) return;
  load(await api("/api/glossary/reset", {}));
});

function closeDialog() {
  if (isDirty() && !confirm("Discard your unsaved glossary changes?")) return;
  dialog.close();
}
$("glossCancel").addEventListener("click", closeDialog);
dialog.addEventListener("cancel", (e) => { e.preventDefault(); closeDialog(); }); // Esc key
dialog.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); save(); }
});

api("/api/glossary").then((d) => refreshSummary(d.entries));
