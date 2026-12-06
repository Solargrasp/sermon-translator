// Shared WebSocket feed with auto-reconnect.
export function connectFeed(onEvent, onConnection) {
  let ws;
  let retry = 500;
  function open() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onopen = () => { retry = 500; onConnection && onConnection(true); };
    ws.onmessage = (m) => { try { onEvent(JSON.parse(m.data)); } catch (e) { console.error(e); } };
    ws.onclose = () => {
      onConnection && onConnection(false);
      setTimeout(open, retry);
      retry = Math.min(retry * 2, 5000);
    };
  }
  open();
}

export function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

// Keeps one caption block per segment id, filling in source + translations as they arrive.
export class CaptionList {
  constructor(container, { lang = "en", showSource = true, maxItems = 200, autoscroll = true,
                            showNotes = false, onRemove = null } = {}) {
    this.container = container;
    this.showNotes = showNotes;  // translator's notes (operator only, never the audience)
    this.onRemove = onRemove;    // operator: a ✕ on each line to take a wrong one off every screen
    this.lang = lang;
    this.showSource = showSource;
    this.maxItems = maxItems;
    this.autoscroll = autoscroll;
    this.items = new Map();
  }
  _item(id) {
    let item = this.items.get(id);
    if (!item) {
      const root = el("div", "caption pending");
      const src = el("div", "src");
      const tr = el("div", "tr");
      src.dataset.noI18n = tr.dataset.noI18n = "";  // the interface language never touches captions
      const meta = el("div", "meta");
      const note = el("div", "note");
      note.hidden = true;
      note.dataset.noI18n = "";
      root.append(tr, src, note, meta);
      if (this.onRemove) {
        const x = el("button", "caption-remove", "✕");
        x.title = "Remove this line from every screen";
        x.setAttribute("aria-label", "Remove this line from every screen");
        x.addEventListener("click", () => this.onRemove(id));
        root.append(x);
      }
      item = { root, src, tr, meta, note };
      this.items.set(id, item);
      this.container.append(root);
      while (this.items.size > this.maxItems) {
        const [firstId, first] = this.items.entries().next().value;
        first.root.remove();
        this.items.delete(firstId);
      }
    }
    return item;
  }
  handle(ev) {
    if (ev.type === "source") {
      const it = this._item(ev.id);
      it.src.textContent = ev.text;
      it.src.hidden = !this.showSource;
    } else if (ev.type === "translation" && ev.lang === this.lang) {
      const it = this._item(ev.id);
      it.src.textContent = ev.source;
      it.src.hidden = !this.showSource;
      it.tr.textContent = ev.text;
      it.root.classList.remove("pending");
      it.note.textContent = this.showNotes && ev.note ? "Translator's note: " + ev.note : "";
      it.note.hidden = !it.note.textContent;
      it.meta.textContent = `${ev.latency.toFixed(1)}s behind · speech ${ev.asr_ms}ms · translate ${ev.mt_ms}ms · ${ev.engine}`;
    } else if (ev.type === "remove") {
      this.remove(ev.id);
      return;
    } else {
      return;
    }
    if (this.autoscroll) this.scrollToEnd();
  }
  setShowSource(v) {
    this.showSource = v;
    for (const it of this.items.values()) it.src.hidden = !v;
  }
  scrollToEnd() {
    const s = this.container.closest(".scroll") || document.scrollingElement;
    s.scrollTop = s.scrollHeight;
  }
  remove(id) {
    const it = this.items.get(id);
    if (it) { it.root.remove(); this.items.delete(id); }
  }
  clear() { this.items.clear(); this.container.replaceChildren(); }
}
