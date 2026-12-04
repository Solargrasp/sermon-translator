// Glossary table editor: add/edit/delete terms, mark exact replacements, search, validate,
// and import/export as CSV.
import { decodeBytes, rowsFromCsv, toCsv } from "/static/glossary_csv.js";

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
const snapshot = () => JSON.stringify(currentRows().filter((r) => r.ko.trim() || r.en.trim())
  .map(({ ko, en, ja, exact }) => ({ ko, en, ja, exact })));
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
    if (r._mark) tr.classList.add("mark-" + r._mark);  // highlight rows added/changed by an import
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
  const entries = currentRows().filter((r) => r.ko.trim() && r.en.trim())
    .map(({ ko, en, ja, exact }) => ({ ko, en, ja, exact }));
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
$("glossClose").addEventListener("click", closeDialog);
closeOnOutsideClick(dialog, closeDialog);
dialog.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); save(); }
});

// ---------- CSV import ----------
const importDialog = $("importDialog");
let pendingImport = null;  // {rows, skipped, name}

$("glossImport").addEventListener("click", () => { $("glossFile").value = ""; $("glossFile").click(); });

$("glossFile").addEventListener("change", async () => {
  const file = $("glossFile").files[0];
  if (!file) return;
  let parsed;
  try {
    parsed = rowsFromCsv(decodeBytes(await file.arrayBuffer()));
  } catch (e) {
    alert("Could not read that file: " + e.message);
    return;
  }
  if (textMode) setMode(false);
  pendingImport = { ...parsed, name: file.name };
  showImportSummary();
  importDialog.showModal();
  $(pendingImport.rows.length ? "importMerge" : "importCancel").focus();
});

function diffImport(imported) {
  const byKey = new Map(rows.map((r, i) => [norm(r.ko), i]));
  const added = [], updated = [], same = [];
  for (const r of imported) {
    const i = byKey.get(norm(r.ko));
    if (i === undefined) added.push(r);
    else {
      const cur = rows[i];
      if (cur.en.trim() === r.en && (cur.ja || "").trim() === r.ja && !!cur.exact === r.exact) same.push(r);
      else updated.push({ before: cur, after: r, index: i });
    }
  }
  return { added, updated, same };
}

function li(text, cls) {
  const e = document.createElement("li");
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function showImportSummary() {
  const { rows: imp, skipped, name } = pendingImport;
  const { added, updated, same } = diffImport(imp);
  $("importFile").textContent = name;
  const ul = $("importSummary");
  ul.replaceChildren();
  if (!imp.length) {
    ul.append(li("No usable terms found. The file needs at least two columns: Korean and English.", "warn"));
  } else {
    ul.append(li(`${imp.length} term${imp.length > 1 ? "s" : ""} in the file (${imp.filter((r) => r.exact).length} exact)`));
    ul.append(li(`${added.length} new`));
    ul.append(li(`${updated.length} will update a term you already have`, updated.length ? "warn" : ""));
    ul.append(li(`${same.length} already identical`));
  }
  if (skipped.length) ul.append(li(`${skipped.length} row${skipped.length > 1 ? "s" : ""} skipped`, "warn"));

  $("importChangesBox").hidden = !updated.length;
  $("importChanges").replaceChildren(...updated.map(({ before, after }) => {
    const parts = [];
    if (before.en.trim() !== after.en) parts.push(`“${before.en}” → “${after.en}”`);
    if ((before.ja || "").trim() !== after.ja) parts.push(`Japanese “${before.ja || "–"}” → “${after.ja || "–"}”`);
    if (!!before.exact !== after.exact) parts.push(after.exact ? "now exact" : "no longer exact");
    return li(`${after.ko}: ${parts.join(", ")}`);
  }));
  $("importSkippedBox").hidden = !skipped.length;
  $("importSkipped").replaceChildren(...skipped.map((s) => li(`Line ${s.line}: ${s.reason}`)));
  $("importMerge").disabled = $("importReplace").disabled = !imp.length;
}

function finishImport(message) {
  importDialog.close();
  pendingImport = null;
  $("glossSearch").value = "";
  render();
  $("glossStatus").textContent = message;
  $("glossStatus").classList.remove("bad");
  $("glossTableWrap").scrollTop = 0;
}

$("importMerge").addEventListener("click", () => {
  const { added, updated } = diffImport(pendingImport.rows);
  for (const r of rows) delete r._mark;
  for (const { after, index } of updated) rows[index] = { ...after, _mark: "updated" };
  // New terms go first: the top of the list is also used for speech-recognition hints.
  rows.unshift(...added.map((r) => ({ ...r, _mark: "new" })));
  finishImport(`Imported: ${added.length} added, ${updated.length} updated. Review the highlighted rows, then Save.`);
});

$("importReplace").addEventListener("click", () => {
  const n = pendingImport.rows.length;
  if (!confirm(`Replace all ${rows.length} current terms with the ${n} terms from the file?`)) return;
  rows = pendingImport.rows.map((r) => ({ ...r }));
  finishImport(`Replaced with ${n} terms from the file. Review, then Save.`);
});

$("importCancel").addEventListener("click", () => { importDialog.close(); pendingImport = null; });
closeOnOutsideClick(importDialog, () => { importDialog.close(); pendingImport = null; });
importDialog.addEventListener("cancel", () => { pendingImport = null; });

// ---------- CSV export ----------
$("glossExport").addEventListener("click", async () => {
  const csv = toCsv(currentRows());
  const name = `sermon-glossary-${new Date().toISOString().slice(0, 10)}.csv`;
  // In the desktop app, use the system "Save As" dialog; in a browser, a normal download.
  const res = await api("/api/save-file", { filename: name, content: csv }).catch(() => ({ desktop: false }));
  if (res.desktop) {
    if (res.path) $("glossStatus").textContent = `Exported to ${res.path}`;
    return;
  }
  const a = Object.assign(document.createElement("a"), {
    href: URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })), download: name,
  });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});

api("/api/glossary").then((d) => refreshSummary(d.entries));

/** Clicking the dark area around a dialog closes it. Only when the press also started outside,
 *  so selecting text in a box and letting go outside doesn't close it. */
function closeOnOutsideClick(dlg, close) {
  const outside = (e) => {
    const r = dlg.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  let pressedOutside = false;
  dlg.addEventListener("pointerdown", (e) => { pressedOutside = e.target === dlg && outside(e); });
  dlg.addEventListener("click", (e) => {
    if (pressedOutside && e.target === dlg && outside(e)) close();
    pressedOutside = false;
  });
}
