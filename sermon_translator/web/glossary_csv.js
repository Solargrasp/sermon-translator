// CSV import/export for the glossary, compatible with Excel, Numbers and Google Sheets.
//
// Export: UTF-8 with a byte-order mark (so Excel on Windows shows Korean correctly),
//         columns Korean, English, Japanese, Exact.
// Import: UTF-8 or Korean Excel's CP949/EUC-KR; comma, semicolon or tab separated;
//         header row optional (Korean/English names recognised, in either language).

export const HEADERS = ["Korean", "English", "Japanese", "Exact"];

const COLUMN_NAMES = {
  ko: ["korean", "한국어", "한국말", "한글", "ko", "kr", "source"],
  en: ["english", "영어", "en", "translation"],
  ja: ["japanese", "일본어", "日本語", "ja", "jp"],
  exact: ["exact", "exactreplacement", "정확", "정확히", "고정", "exactmatch"],
};
const TRUE_VALUES = /^(y|yes|true|1|x|✓|✔|o|예|네|ㅇ|exact|on)$/i;

/** Bytes from a file -> text. Tries UTF-8 first, then Korean Windows encoding. */
export function decodeBytes(buffer) {
  let text;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
  } catch {
    text = new TextDecoder("euc-kr").decode(buffer); // browsers treat euc-kr as CP949
  }
  return text.replace(/^﻿/, "");
}

function detectDelimiter(text) {
  const firstLine = text.split(/\r?\n/, 1)[0] || "";
  let best = ",", bestCount = 0;
  for (const d of [",", ";", "\t"]) {
    let count = 0, inQuotes = false;
    for (const ch of firstLine) {
      if (ch === '"') inQuotes = !inQuotes;
      else if (ch === d && !inQuotes) count++;
    }
    if (count > bestCount) { best = d; bestCount = count; }
  }
  return best;
}

/** RFC 4180 parser: quoted fields, "" escapes, commas and line breaks inside quotes. */
export function parseCsv(text, delimiter = detectDelimiter(text)) {
  const records = [];
  let field = "", record = [], inQuotes = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; } else inQuotes = false;
      } else field += ch;
    } else if (ch === '"' && field === "") {
      inQuotes = true;
    } else if (ch === delimiter) {
      record.push(field); field = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      record.push(field); records.push(record);
      field = ""; record = [];
    } else field += ch;
  }
  if (field !== "" || record.length) { record.push(field); records.push(record); }
  return records;
}

const key = (s) => s.toLowerCase().replace(/[\s_\-()]/g, "");

function headerMap(cells) {
  const map = {};
  cells.forEach((c, i) => {
    const k = key(c);
    for (const [col, names] of Object.entries(COLUMN_NAMES)) {
      if (map[col] === undefined && names.includes(k)) map[col] = i;
    }
  });
  return map.ko !== undefined && map.en !== undefined ? map : null;
}

/**
 * Text of a CSV file -> glossary rows.
 * Returns {rows: [{ko, en, ja, exact}], skipped: [{line, reason}], hasHeader}.
 */
export function rowsFromCsv(text) {
  const records = parseCsv(text);
  const rows = [], skipped = [];
  if (!records.length) return { rows, skipped, hasHeader: false };
  const map = headerMap(records[0]);
  const cols = map || { ko: 0, en: 1, ja: 2, exact: 3 };
  const seen = new Map();
  records.forEach((rec, idx) => {
    if (map && idx === 0) return;
    const line = idx + 1;
    const get = (col) => (cols[col] !== undefined ? (rec[cols[col]] || "") : "").trim();
    const ko = get("ko"), en = get("en"), ja = get("ja"), exactCell = get("exact");
    if (!rec.some((c) => c.trim())) return;          // blank line
    if (ko.startsWith("#")) return;                  // comment line
    if (!ko) { skipped.push({ line, reason: "Korean is empty" }); return; }
    if (!en) { skipped.push({ line, reason: `English is empty for “${ko}”` }); return; }
    const k = ko.replace(/\s+/g, "");
    if (seen.has(k)) { skipped.push({ line, reason: `“${ko}” already appears on line ${seen.get(k)}` }); return; }
    seen.set(k, line);
    rows.push({ ko, en, ja, exact: TRUE_VALUES.test(exactCell) });
  });
  return { rows, skipped, hasHeader: !!map };
}

function quote(value) {
  const v = String(value ?? "");
  return /[",;\r\n\t]|^\s|\s$/.test(v) ? `"${v.replace(/"/g, '""')}"` : v;
}

/** Glossary rows -> CSV text (with BOM so Excel detects UTF-8). */
export function toCsv(rows) {
  const lines = [HEADERS.join(",")];
  for (const r of rows) {
    if (!r.ko.trim() || !r.en.trim()) continue;
    lines.push([r.ko.trim(), r.en.trim(), (r.ja || "").trim(), r.exact ? "yes" : ""].map(quote).join(","));
  }
  return "﻿" + lines.join("\r\n") + "\r\n";
}
