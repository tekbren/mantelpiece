/* "Mantelpiece" page. My albums: where each of your albums shows. Connections: a card for each kind of service photos can
   come from (see KINDS). Screens: what plays where. Set up (administrators): the screens, what people may connect to, and
   whose each shared album is.
   The server checks every change; this page only asks. Names are written as text, never as HTML. A password lives only in
   its box on the page: it is wiped once accepted, and when the form or the page is left. */
const ICONS = {     // Material Design Icons
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  refresh: "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
  chevron: "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
};
const CSS = `
:host { display: block; min-height: 100%; background: var(--primary-background-color, #fafafa); color: var(--primary-text-color, #212121); font-size: 16px; line-height: 1.45; -webkit-text-size-adjust: 100%; }
* { box-sizing: border-box; } [hidden] { display: none !important; }
header { position: sticky; top: 0; z-index: 2; padding-top: var(--safe-area-inset-top, env(safe-area-inset-top, 0px)); background: var(--app-header-background-color, #03a9f4); color: var(--app-header-text-color, #fff); border-bottom: var(--app-header-border-bottom, none); }
.bar { display: flex; align-items: center; gap: 4px; height: var(--header-height, 56px); padding: 0 8px 0 16px; } .bar.menu { padding-inline-start: 4px; }
h1 { flex: 1; margin: 0; font-size: 20px; font-weight: 400; } h2 { margin: 0; font-size: 18px; font-weight: 500; } h3 { margin: 20px 0 4px; font-size: 16px; font-weight: 500; }
p { margin: 4px 0 12px; } .dim { color: var(--secondary-text-color, #727272); font-size: 14px; }
button, input, select { font: inherit; color: inherit; } button { cursor: pointer; } button:disabled { opacity: .6; cursor: default; }
.icon { width: 48px; height: 48px; padding: 12px; border: 0; border-radius: 50%; background: none; } svg { display: block; width: 24px; height: 24px; fill: currentColor; }
nav { display: flex; max-width: 720px; margin: auto; }
nav button { flex: 1 1 auto; min-height: 48px; padding: 0 4px; border: 0; border-bottom: 3px solid transparent; background: none; font-size: 15px; font-weight: 500; opacity: .8; }
nav button[aria-selected=true] { border-color: currentColor; opacity: 1; }
main { max-width: 720px; margin: auto; padding: 16px 12px calc(96px + env(safe-area-inset-bottom, 0px)); }
.card { margin: 0 0 12px; padding: 16px; border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color, #e0e0e0)); border-radius: var(--ha-card-border-radius, 12px); background: var(--ha-card-background, var(--card-background-color, #fff)); box-shadow: var(--ha-card-box-shadow, none); overflow-wrap: anywhere; }
.card > :last-child, .body > :last-child { margin-bottom: 0; } .title { display: flex; align-items: center; gap: 12px; margin-bottom: 4px; } .title h2 { flex: 1; }
.tag, .num { border: 1px solid var(--divider-color, #e0e0e0); } .tag { padding: 2px 10px; border-radius: 12px; font-size: 13px; background: var(--secondary-background-color, #e5e5e5); }
details.card { padding: 0; } summary { display: flex; align-items: center; gap: 12px; min-height: 64px; padding: 10px 16px; cursor: pointer; list-style: none; } summary::-webkit-details-marker { display: none; }
summary > span { flex: 1; min-width: 0; } summary b { display: block; font-weight: 500; } summary .dim { display: block; } summary svg { flex: none; } details[open] > summary svg { transform: rotate(180deg); }
.body { padding: 0 16px 16px; }
.row { display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 6px 0; border-top: 1px solid var(--divider-color, #e0e0e0); } .row > span { flex: 1; min-width: 0; } .row .dim { display: block; } label.row { cursor: pointer; }
.row > .num, summary > .num { flex: none; width: 32px; height: 32px; border-radius: 50%; display: grid; place-items: center; font-weight: 500; background: var(--secondary-background-color, #e5e5e5); } .row > .done, summary > .done { background: var(--success-color, #43a047); color: #fff; }
.switch { appearance: none; -webkit-appearance: none; flex: none; position: relative; width: 48px; height: 28px; margin: 0; border-radius: 14px; background: var(--disabled-color, #9e9e9e); cursor: pointer; transition: background .15s; }
.switch::after { content: ""; position: absolute; top: 4px; inset-inline-start: 4px; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: inset-inline-start .15s; } .switch:checked { background: var(--primary-color, #03a9f4); } .switch:checked::after { inset-inline-start: 24px; }
.field { display: block; margin: 12px 0; } .field > span { display: block; margin-bottom: 4px; font-weight: 500; } .field > .dim { margin: 4px 0 0; font-weight: 400; }
.field input, select { width: 100%; min-height: 48px; padding: 8px 12px; border: 1px solid var(--outline-color, var(--secondary-text-color, #8a8a8a)); border-radius: 8px; background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121); }
.main, .plain, .danger { min-height: 48px; padding: 0 20px; border-radius: 24px; font-weight: 500; } .main { border: 0; background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
.plain { border: 1px solid var(--outline-color, var(--secondary-text-color, #8a8a8a)); background: none; } .danger { border: 0; background: var(--error-color, #db4437); color: #fff; } .row .plain { padding: 0 14px; }
.buttons { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.warn, .error { margin: 12px 0; padding: 10px 12px; border-inline-start: 4px solid var(--warning-color, #ffa600); border-radius: 4px; background: var(--secondary-background-color, #f0f0f0); } .error { border-color: var(--error-color, #db4437); } .warn:empty, .error:empty { display: none; }
:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; } header :focus-visible { outline-color: currentColor; outline-offset: -4px; }
.toast { position: fixed; z-index: 3; inset-inline: 12px; bottom: calc(16px + env(safe-area-inset-bottom, 0px)); max-width: 480px; margin: auto; display: flex; align-items: center; gap: 12px; padding: 12px 16px; border-radius: 8px; background: #323232; color: #fff; box-shadow: 0 3px 10px rgba(0,0,0,.4); } .toast.bad { background: #b3261e; } .toast span { flex: 1; } .toast button { min-width: 48px; min-height: 48px; border: 0; background: none; font-weight: 500; text-decoration: underline; }
dialog { width: min(440px, calc(100vw - 32px)); padding: 24px; border: 0; border-radius: 20px; background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121); overflow-wrap: anywhere; } dialog::backdrop { background: rgba(0,0,0,.5); } dialog .buttons { justify-content: flex-end; }
.group { margin: 20px 4px 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color, #727272); }
main > div > .buttons { margin: 0 0 12px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.chip { min-height: 48px; padding: 0 16px; border: 1px solid var(--outline-color, var(--secondary-text-color, #8a8a8a)); border-radius: 24px; background: none; font-weight: 500; }
.chip[aria-pressed=true] { border-color: var(--primary-color, #03a9f4); background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }`;
const ORDERS = [["random", "Random: a surprise each time"], ["ordered", "In order: oldest to newest"], ["weighted", "Random, but show some more often"]];
const WEIGHTS = [["newest", "Newer photos"], ["on_this_day", "Photos from around this day in other years"], ["albums_equal", "Every album equally, big or small"]];
const SPACES = [["private", "My own albums"], ["shared", "Shared Space"]];
const why = (e) => e?.message || "That did not work. Check your connection and try again.";
const plural = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
const risk = (url, verify) => /^\s*http:/i.test(url) ? "Not encrypted: passwords cross your network in the clear. Use an https address if you can."
  : verify ? "" : "The certificate is not checked, so Mantelpiece cannot be sure it is talking to the right server.";

/* One entry for each kind of service; the page draws a card for each. To add one: name, about, then
     mine(page, d, card)   what a person sees and does on their Connections card
     admin(page, d, box)   what an administrator allows under Set up (leave out if nothing)
     ready(d)              how many things an administrator has set up
     from(d, key)          where an album came from, if its key belongs to this kind, else null
   An entry with `soon` has no connector yet: it gets a card that says so, and nothing to fill in. */
const KINDS = [
  { id: "synology", name: "Synology Photos", about: "Albums you made yourself on a Synology server. You can add more than one account.",
    ready: (d) => Object.keys(d.servers).length + d.albums.filter((a) => a.key.startsWith("syn:")).length,
    from(d, key) {
      if (key.startsWith("syn:")) return "Household Synology account";
      const a = key.startsWith("acc:") && d.accounts.find((x) => x.id === key.split(":")[1]);
      return a ? `${a.username} on ${d.servers[a.server]?.name || "Synology"}` : null;
    },
    mine: (page, d, card) => page.synologyAccounts(d, card), admin: (page, d, box) => page.synologyServers(d, box) },
  { id: "folder", name: "Folders and network shares", about: "Added to Home Assistant by an administrator, who then says whose each one is.",
    ready: (d) => Object.keys(d.folders).length, from: (d, key) => key.startsWith("dir:") ? "Shared folder" : null,
    mine: (page, d, card) => page.myFolders(d, card), admin: (page, d, box) => page.allFolders(d, box) },
  { id: "smb", name: "Your own network share", about: "Sign in to a Windows or NAS share (SMB) with your own password.", soon: "Until then, an administrator can add a share as a shared folder." },
  { id: "google_drive", name: "Google Drive", about: "Photos in folders on your Google Drive.", soon: true },
  { id: "onedrive", name: "OneDrive", about: "Photos in folders on your OneDrive.", soon: true },
];

class MantelpiecePanel extends HTMLElement {
  static KINDS = KINDS;
  constructor() {
    super();
    this.tab = "albums"; this.opened = new Map(); this.kept = new Map(); this.queue = Promise.resolve(); this.pending = 0; this.asked = 0;
    const root = this.attachShadow({ mode: "open" });
    this.el("style", CSS, root);
    const head = this.el("header", null, root);
    this.bar = this.el("div", null, head, { class: "bar" });
    this.menu = this.icon("menu", "Open the sidebar", this.bar, () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })));
    this.el("h1", "Mantelpiece", this.bar);
    this.again = this.icon("refresh", "Look for new albums", this.bar, async () => {
      this.again.disabled = true; this.say("Looking for new albums…", "busy");
      if (await this.load()) this.say("Up to date");
      this.again.disabled = false;
    });
    this.nav = this.el("nav", null, head, { role: "tablist", "aria-label": "Mantelpiece" });
    this.main = this.el("main", null, root);
    this.toast = this.el("div", null, root, { class: "toast", role: "status" }); this.toast.hidden = true;
    this.el("p", "Loading your albums…", this.main, { class: "dim" });
  }
  set hass(h) {
    const first = !this._hass; this._hass = h;
    this.style.colorScheme = h.themes?.darkMode ? "dark" : "light";
    this.header(); if (first) this.load();
  }
  set narrow(n) { this._narrow = n; this.header(); }
  header() {
    this.menu.hidden = !(this._narrow || this._hass?.dockedSidebar === "always_hidden");
    this.bar.className = this.menu.hidden ? "bar" : "bar menu";
  }
  connectedCallback() { if (this.left && this._hass) this.load(); this.left = false; }
  disconnectedCallback() { this.left = true; for (const it of this.kept.values()) it.wipe?.(); }

  /* --- asking the server --- */
  ws(type, more) { return this._hass.callWS({ type: `mantelpiece/${type}`, ...more }); }
  async load() {
    const mine = ++this.asked;
    let d;
    try { d = await this.ws("get"); } catch (e) {
      if (mine !== this.asked) return false;
      if (this.d) this.say(why(e), "bad"); else this.failed(why(e));
      return false;
    }
    if (mine !== this.asked || this.pending) return true;     // something newer is on its way
    this.d = d; this.render();
    return true;
  }
  failed(text) {
    this.main.replaceChildren();
    const card = this.card("Mantelpiece could not load", this.main);
    this.el("p", text, card);
    this.button("Try again", card, () => this.load(), "main");
  }
  /* One change at a time. `apply` shows it at once; a refusal puts the page back and says why. Returns the reason, or "". */
  async act(type, more, { apply, done, busy, quiet } = {}) {
    const before = structuredClone(this.d); let error = "";
    this.pending++;
    if (apply) { apply(); this.render(); }
    if (busy) this.say(busy, "busy");
    const job = this.queue.then(() => this.ws(type, more));
    this.queue = job.catch(() => {});
    try { await job; } catch (e) { error = why(e); }
    this.pending--;
    if (error && apply) { this.d = before; this.render(); }
    if (!error) this.say(done || "Saved"); else if (quiet) this.hush(); else this.say(error, "bad");
    if (!this.pending) this.fresh = this.load();
    return error;
  }

  /* --- messages --- */
  hush() { clearTimeout(this.timer); this.toast.hidden = true; }
  say(text, kind) {
    this.hush(); this.toast.replaceChildren(); this.toast.hidden = false;
    this.toast.className = kind === "bad" ? "toast bad" : "toast"; this.toast.setAttribute("role", kind === "bad" ? "alert" : "status");
    this.el("span", text, this.toast);
    if (kind === "bad") this.button("OK", this.toast, () => this.hush(), ""); else if (kind !== "busy") this.timer = setTimeout(() => this.hush(), 4000);
  }
  ask(title, text, yes) {
    const box = this.el("dialog", null, this.shadowRoot, { "aria-label": title });
    if (!box.showModal) { box.remove(); return Promise.resolve(window.confirm(`${title}\n\n${text}`)); }
    this.el("h2", title, box); this.el("p", text, box);
    const row = this.el("div", null, box, { class: "buttons" });
    return new Promise((resolve) => {
      let answer = false;
      this.button("Cancel", row, () => box.close());
      this.button(yes, row, () => { answer = true; box.close(); }, "danger");
      box.onclose = () => { box.remove(); resolve(answer); };
      box.showModal();
    });
  }

  /* --- building blocks. data-k names a control, so the keyboard keeps its place when the page is redrawn --- */
  el(tag, text, parent, attrs = {}) {
    const e = document.createElement(tag);
    if (text != null) e.textContent = text;
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    parent?.append(e); return e;
  }
  svg(name, parent) {
    const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", ICONS[name]); s.append(p); parent.append(s);
  }
  icon(name, label, parent, onclick) { const b = this.el("button", null, parent, { class: "icon", type: "button", "aria-label": label, title: label }); this.svg(name, b); b.onclick = onclick; return b; }
  button(text, parent, onclick, look = "plain", label) { const b = this.el("button", text, parent, { type: "button", class: look, "data-k": `b:${label || text}`, ...(label ? { "aria-label": label } : {}) }); b.onclick = onclick; return b; }
  card(title, parent, tag) {
    const c = this.el("section", null, parent, { class: "card" }), t = this.el("div", null, c, { class: "title" });
    this.el("h2", title, t); if (tag) this.el("span", tag, t, { class: "tag" });
    return c;
  }
  /* A card that opens and closes, and stays as it was left. step: [number, done] */
  fold(key, title, sub, open, parent, step) {
    const d = this.el("details", null, parent, { class: "card" }), s = this.el("summary", null, d, { "data-k": `f:${key}` });
    if (step) this.number(step, s);
    const words = this.el("span", null, s); this.el("b", title, words); for (const line of [].concat(sub)) this.el("span", line, words, { class: "dim" }); this.svg("chevron", s);
    d.open = this.opened.has(key) ? this.opened.get(key) : open;
    s.onclick = () => this.opened.set(key, !d.open);
    return this.el("div", null, d, { class: "body" });
  }
  number([n, done], parent) { this.el("span", done ? "✓" : n, parent, done ? { class: "num done", role: "img", "aria-label": "Done" } : { class: "num" }); }
  row(title, sub, parent, tag = "div") { const r = this.el(tag, null, parent, { class: "row" }), words = this.el("span", title, r); if (sub) this.el("span", sub, words, { class: "dim" }); return r; }
  toggle(key, title, sub, on, parent, onchange) {
    const box = this.el("input", null, this.row(title, sub, parent, "label"), { type: "checkbox", role: "switch", class: "switch", "data-k": key });
    box.checked = on; box.onchange = () => onchange(box.checked, box);
  }
  choose(key, label, options, value, parent, onchange) {
    const field = this.el("label", null, parent, { class: "field" }); this.el("span", label, field);
    const s = this.el("select", null, field, { "data-k": key });
    for (const [v, text] of options) this.el("option", text, s).value = v;
    s.value = value; s.onchange = () => onchange(s.value, s);
  }
  /* Kept through redraws, so nothing typed is lost when the server says no or the page updates. */
  keep(key, parent, make) { if (!this.kept.has(key)) this.kept.set(key, make()); const it = this.kept.get(key); parent.append(it.node); return it; }
  drop(key) { this.kept.get(key)?.wipe?.(); this.kept.delete(key); this.opened.delete(`form:${key}`); }
  /* A button that turns into a form. fields: { key, label, kind, options, value, hint, attrs } */
  form(key, text, parent, { look, after, ...spec }) {
    if (!this.opened.has(`form:${key}`)) { this.button(text, this.el("div", null, parent, { class: "buttons" }), () => this.open(key), look); return; }
    const it = this.keep(key, parent, () => {
      const form = this.el("form"), inputs = {}, preset = this.opened.get(`form:${key}`);
      for (const f of spec.fields) {
        const tick = f.kind === "checkbox", row = tick ? this.row(f.label, f.hint, form, "label") : this.el("label", null, form, { class: "field" });
        if (!tick) this.el("span", f.label, row);
        const input = inputs[f.key] = this.el(f.options ? "select" : "input", null, row, { "data-k": `${key}:${f.key}`, ...(f.options ? {} : { type: f.kind || "text", autocomplete: "off", autocapitalize: "none", spellcheck: "false" }), ...f.attrs });
        if (tick) { input.className = "switch"; input.setAttribute("role", "switch"); input.checked = true; } else if (!f.options) input.value = preset[f.key] || "";
        if (!tick && f.hint) this.el("span", f.hint, row, { class: "dim" });
      }
      const values = () => Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.type === "checkbox" ? i.checked : i.value]));
      const warn = this.el("p", "", form, { class: "warn" }), error = this.el("p", "", form, { class: "error", role: "alert" }), row = this.el("div", null, form, { class: "buttons" });
      const submit = this.el("button", spec.button, row, { type: "submit", class: "main", "data-k": `${key}:go` });
      const it = { node: form, inputs, preset, check: () => { warn.textContent = spec.note?.(values()) || ""; },
        wipe: () => { for (const i of Object.values(inputs)) if (i.type === "password") i.value = ""; } };
      this.button("Cancel", row, () => { this.drop(key); this.render(); });
      form.oninput = form.onchange = () => it.check();
      form.onsubmit = async (event) => {
        event.preventDefault(); if (submit.disabled) return;
        submit.disabled = true; submit.textContent = spec.busy; error.textContent = "";
        const refused = await this.act(key, values(), { done: spec.done, quiet: true });
        if (!refused) { it.wipe(); await this.fresh; }
        submit.disabled = false; submit.textContent = spec.button; error.textContent = refused;
        if (!refused && this.kept.get(key) === it) { this.drop(key); if (after) after(); else this.render(); }
      };
      return it;
    });
    for (const f of spec.fields) if (f.options) {     // the choices may have changed since the form was drawn
      const s = it.inputs[f.key], was = s.value || it.preset[f.key]; s.replaceChildren();
      for (const [v, label] of f.options) this.el("option", label, s).value = v;
      s.value = f.options.some(([v]) => v === was) ? was : f.options[0]?.[0] ?? "";
    }
    it.check();
  }
  open(key, preset = {}, first) {
    this.drop(key); this.opened.set(`form:${key}`, preset); this.render();
    const it = this.kept.get(key); if (!it) return;
    it.node.scrollIntoView?.({ block: "center" });
    const input = it.inputs[first] || Object.values(it.inputs).find((i) => i.tagName !== "SELECT"); input.focus({ preventScroll: true });
  }

  /* --- the page --- */
  go(tab) { if (tab !== this.tab) this.drop("account"); this.tab = tab; this.render(); window.scrollTo(0, 0); }
  render() {
    const d = this.d; if (!d) return;
    const screen = !!d.screens[d.me], own = Object.values(d.screens).some((s) => s.owner === d.me);
    const tabs = [["albums", "My albums"], ...(!screen || d.accounts.length ? [["connections", "Connections"]] : []),
      ...(!screen || own || d.admin ? [["screens", "Screens"]] : []), ...(d.admin ? [["setup", "Set up"]] : [])];
    if (!tabs.some(([id]) => id === this.tab)) this.tab = "albums";
    const focus = this.shadowRoot.activeElement?.getAttribute("data-k");
    this.nav.replaceChildren(); this.nav.hidden = tabs.length < 2;
    tabs.forEach(([id, name], at) => {
      const b = this.el("button", name, this.nav, { type: "button", role: "tab", "aria-selected": String(id === this.tab), tabindex: id === this.tab ? "0" : "-1", "data-k": `t:${id}` });
      b.onclick = () => this.go(id);
      b.onkeydown = (e) => {
        const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!step) return;
        const next = tabs[(at + step + tabs.length) % tabs.length][0];
        this.go(next); this.focusOn(`t:${next}`);
      };
    });
    const page = this.el("div");
    this[this.tab](d, page, screen);
    this.main.replaceChildren(page);
    if (focus) this.focusOn(focus);
  }
  focusOn(key) { for (const e of this.shadowRoot.querySelectorAll("[data-k]")) if (e.getAttribute("data-k") === key) return e.focus({ preventScroll: true }); }
  name(d, id) { return d.users.find((u) => u.id === id)?.name || "someone else"; }
  from(d, key) { for (const kind of KINDS) { const text = kind.from?.(d, key); if (text) return text; } return ""; }

  albums(d, page, screen) {
    const albums = d.albums.filter((a) => a.owner === d.me).sort((x, y) => x.name.localeCompare(y.name));
    const screens = Object.entries(d.screens).filter(([, s]) => !s.owner || s.owner === d.me);
    if (screen) {
      const card = this.card("This user is a screen", page);
      this.el("p", "It shows the photos people choose for it. To choose yours, sign in to Home Assistant as yourself and open Mantelpiece.", card);
    } else if (!albums.some((a) => a.screens.length)) this.welcome(d, page, albums);
    for (const a of d.accounts) if (a.refused && !screen) {
      const card = this.card("Please sign in again", page);
      this.el("p", `${d.servers[a.server]?.name || "The server"} no longer accepts the password for ${a.username}. Your choices are kept.`, card);
      this.button("Sign in again", card, () => this.signIn(a), "main", `Sign in again as ${a.username}`);
    }
    if (!albums.length) return;
    this.el("p", screens.length ? "Tap a screen to show an album on it. Tap again to take it off. Saved straight away." : "No screens are set up for you yet, so your albums cannot show anywhere.", page, { class: "dim" });
    const rows = [], groups = new Map();
    if (albums.length > 8) this.keep("find", page, () => {
      const node = this.el("label", null, null, { class: "field" }); this.el("span", "Find an album", node);
      const box = this.el("input", null, node, { type: "search", autocomplete: "off", "data-k": "find" }); box.oninput = () => this.find();
      return { node, box };
    });
    for (const a of albums) { const from = this.from(d, a.key); if (!groups.has(from)) groups.set(from, []); groups.get(from).push(a); }
    for (const [from, list] of groups) {
      const heading = this.el("h2", from, page, { class: "group" }), mine = [];
      for (const a of list) {
        const card = this.el("section", null, page, { class: "card" }), shown = screens.some(([id]) => a.screens.includes(id));
        this.el("h2", a.name, card);
        if (!shown) this.el("p", "Not showing anywhere", card, { class: "dim" });
        const chips = this.el("div", null, card, { class: "chips", role: "group", "aria-label": `Screens showing ${a.name}` });
        for (const [id, s] of screens) {
          const on = a.screens.includes(id), name = s.owner ? s.name : `${s.name} (shared)`;
          const chip = this.el("button", `${on ? "✓ " : ""}${name}`, chips, { type: "button", class: "chip", "aria-pressed": String(on), "data-k": `s:${a.key}:${id}` });
          chip.onclick = () => {
            const next = on ? a.screens.filter((x) => x !== id) : [...a.screens, id];
            this.act("show", { key: a.key, screens: next }, { apply: () => { a.screens = next; }, done: on ? `${a.name} no longer shows on ${s.name}` : `${a.name} now shows on ${s.name}` });
          };
        }
        mine.push(card); rows.push([a.name.toLowerCase(), card]);
      }
      groups.set(from, [heading, mine]);
    }
    this.find = () => {
      const word = this.kept.get("find")?.box.value.trim().toLowerCase() || "";
      for (const [name, node] of rows) node.hidden = !!word && !name.includes(word);
      for (const [heading, cards] of groups.values()) heading.hidden = cards.every((c) => c.hidden);
    };
    if (albums.length > 8) this.find();
  }
  /* First time: two steps, shown until an album is on a screen. */
  welcome(d, page, albums) {
    const card = this.card(albums.length ? "Nearly there" : "Welcome", page), connected = d.accounts.length > 0 || albums.length > 0;
    this.el("p", albums.length ? "None of your albums are on a screen yet." : "Show your photos on the screens around your home. Nothing shows until you choose it.", card);
    const step = (n, done, title, text) => { const r = this.el("div", null, card, { class: "row" }); this.number([n, done], r); this.el("span", text, this.el("span", title, r), { class: "dim" }); };
    step("1", connected, "Add your account", "Connect to where your photos are kept.");
    step("2", false, "Pick where each album shows", albums.length ? "Tap a screen under an album below." : connected ? "No albums found yet. Only albums you made yourself are used, not ones shared with you." : "Your albums will be listed here.");
    if (connected) return;
    const row = this.el("div", null, card, { class: "buttons" });
    this.button("Connect your photos", row, () => this.signIn(), "main");
    if (d.admin && !Object.keys(d.screens).length) this.button("Set up the screens", row, () => this.go("setup"));
  }

  connections(d, page, screen) {
    if (!screen) this.el("p", "Where your photos come from. You can connect more than one.", page, { class: "dim" });
    for (const kind of KINDS) {
      if (kind.soon || (screen && kind.id !== "synology")) continue;
      const card = this.card(kind.name, page);
      this.el("p", kind.about, card, { class: "dim" });
      kind.mine(this, d, card);
    }
    if (!screen) this.el("p", `Not available yet: ${KINDS.filter((k) => k.soon).map((k) => k.name.replace(/^Your own/, "your own")).join(", ")}. Until then, an administrator can add a network share as a shared folder.`, page, { class: "dim" });
  }
  signIn(a) {
    this.go("connections");
    if (Object.keys(this.d.servers).length) this.open("account", a ? { server: a.server, username: a.username } : {}, a ? "password" : "username");
  }
  synologyAccounts(d, card) {
    const servers = Object.entries(d.servers), screen = !!d.screens[d.me];
    for (const a of d.accounts) {
      const name = d.servers[a.server]?.name, state = a.refused ? "sign-in refused" : a.down ? "not reachable right now, your choices are kept" : "connected";
      const row = this.row(a.username, `${name ? `${name}: ` : ""}${state}`, card);
      if (a.refused && !screen) this.button("Sign in", row, () => this.signIn(a), "plain", `Sign in again as ${a.username}`);
      this.button("Remove", row, async () => {
        if (await this.ask(`Remove ${a.username}?`, "Its albums stop showing, your choices for them are forgotten and the stored password is deleted. Your photos are not touched.", "Remove account")) this.act("account", { remove: a.id }, { busy: "Removing…", done: "Account removed" });
      }, "plain", `Remove ${a.username}${name ? ` on ${name}` : ""}`);
      this.choose(`s:${a.id}`, `Photos from (${a.username})`, SPACES, a.space, card, async (space) => {
        if (space === a.space) return;
        if (await this.ask("Change where photos come from?", "Screen choices for this account's current albums are forgotten. Your photos are not touched.", "Change")) this.act("space", { account: a.id, space }, { busy: "Changing…", done: "Changed. Now pick where it shows, under My albums." });
        else this.load();
      });
    }
    if (screen) return;
    if (!servers.length) {
      this.el("p", d.admin ? "No server is allowed yet. Add one under Set up." : "Not ready yet: ask the person who looks after Home Assistant to allow your server, then come back here.", card, { class: "warn" });
      if (d.admin) this.button("Go to Set up", card, () => this.go("setup"));
      return;
    }
    this.form("account", d.accounts.length ? "Add another account" : "Add your account", card, {
      look: d.accounts.length ? "plain" : "main",
      fields: [
        { key: "server", label: "Server", options: servers.map(([id, s]) => [id, `${s.name} (${s.url})`]) },
        { key: "username", label: "User name", attrs: { required: "" } },
        { key: "password", label: "Password", kind: "password", hint: "Kept by Home Assistant, where its administrators can reach it.", attrs: { autocomplete: "new-password", required: "" } },
        { key: "otp", label: "Two-factor code", hint: "Only if your account asks for one.", attrs: { inputmode: "numeric", autocomplete: "one-time-code" } }],
      note: (v) => { const s = this.d.servers[v.server]; return s ? risk(s.url, s.verify_ssl) : ""; },
      button: "Sign in", busy: "Signing in…", done: "Signed in. Now pick where each album shows.", after: () => this.go("albums"),
    });
    if (!d.accounts.length) this.el("p", "Does your home share one household account? Share an album with it, and ask an administrator to give that album to you.", card, { class: "dim" }).style.marginTop = "12px";
  }
  myFolders(d, card) {
    const mine = d.albums.filter((a) => a.owner === d.me && a.key.startsWith("dir:"));
    for (const a of mine) this.row(a.name, "Yours: choose its screens under My albums", card);
    if (!mine.length) this.el("p", d.admin ? "None are yours. Add folders and choose their owners under Set up." : "None are yours yet. An administrator can add a folder and give it to you.", card);
    if (d.admin) this.button("Go to Set up", this.el("div", null, card, { class: "buttons" }), () => this.go("setup"));
  }

  screens(d, page) {
    const list = Object.entries(d.screens);
    if (!list.length) {
      const card = this.card("No screens yet", page);
      this.el("p", d.admin ? "A screen is anything that shows photos, such as a tablet on the fridge." : "When a screen is set up in your home, it is listed here.", card);
      if (d.admin) this.button("Go to Set up", card, () => this.go("setup"), "main");
    }
    if (d.admin && list.length) this.displays(page);
    for (const [id, s] of list) {
      const card = this.card(s.name, page, !s.owner ? "Shared" : s.owner === d.me ? "Yours" : this.name(d, s.owner));
      if (!s.owner || s.owner === d.me) {
        const mine = d.albums.filter((a) => a.owner === d.me && a.screens.includes(id)).map((a) => a.name);
        this.el("p", mine.length ? `Your albums here: ${mine.join(", ")}` : "None of your albums show here.", card);
      }
      this.el("p", this.summary(s), card, { class: "dim" });
      if ((!s.owner || s.owner === d.me) && !d.screens[d.me] && !d.albums.some((a) => a.owner === d.me && a.screens.includes(id))) this.button("Choose albums", this.el("div", null, card, { class: "buttons" }), () => this.go("albums"), "plain", `Choose albums for ${s.name}`);
      if (d.admin || s.owner !== d.me) continue;
      const play = { order: "random", weight: "newest", no_repeat: false, ...s.play };
      const save = (more) => this.act("play", { user: id, ...play, ...more }, { apply: () => { s.play = { ...play, ...more }; }, done: `Saved for ${s.name}` });
      this.choose(`o:${id}`, "Which photo comes next?", ORDERS, play.order, card, (order) => save({ order }));
      if (play.order === "weighted") this.choose(`w:${id}`, "Show more often", WEIGHTS, play.weight, card, (weight) => save({ weight }));
      if (play.order !== "ordered") this.toggle(`n:${id}`, "No repeats", "Show every photo once before any comes back.", play.no_repeat, card, (no_repeat) => save({ no_repeat }));
    }
  }

  /* How a screen is set, in one line. 5 minutes is the server's default. */
  summary(s) {
    const look = s.look || {}, idle = look.idle ?? 5, order = s.play?.order || "random";
    return [look.ocd ? "Tidy tiles" : "Loose pile", s.empty ? "nothing to show yet" : idle ? `starts by itself after ${plural(idle, "minute")}` : "only starts when opened",
      { random: "random order", ordered: "oldest to newest", weighted: "random, some more often" }[order]].join(" · ");
  }

  /* --- administrators --- */
  /* Screens are set up in Home Assistant's own settings, under the integration's Configure button. */
  displays(parent) {
    this.el("p", "Screens are added and set up in Home Assistant: Settings > Devices & services > Mantelpiece > Configure.", parent, { class: "dim" });
    this.button("Open screen settings", this.el("div", null, parent, { class: "buttons" }), () => {
      history.pushState(null, "", "/config/integrations/integration/mantelpiece");
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    });
  }
  setup(d, page, screen) {
    const screens = Object.keys(d.screens).length, shared = d.albums.filter((a) => !a.personal), orphans = shared.filter((a) => !a.owner).length;
    const kinds = KINDS.filter((k) => k.admin).map((k) => [k, k.ready(d)]), ready = kinds.filter(([, n]) => n);
    this.el("p", "Only administrators see this page. Work down the steps, and come back whenever something changes.", page, { class: "dim" });

    let box = this.fold("setup:screens", "Screens", screens ? plural(screens, "screen") : "Which screens show photos, and how", !screens, page, ["1", screens > 0]);
    this.displays(box);

    box = this.fold("setup:sources", "Allow places photos come from", ready.length ? ready.map(([k]) => k.name).join(", ") : "Add a server or a folder", screens > 0 && !ready.length, page, ["2", ready.length > 0]);
    if (screen) this.el("p", "You are signed in as a screen, so servers are not listed here.", box, { class: "warn" });
    for (const [kind] of kinds) { this.el("h3", kind.name, box); kind.admin(this, d, box); }

    box = this.fold("setup:owners", "Say whose each shared album is", !shared.length ? "Nothing shared yet" : orphans ? `${plural(orphans, "album")} without an owner` : "Every album has an owner", orphans > 0, page, ["3", shared.length > 0 && !orphans]);
    this.el("p", `The owner decides which screens show the album.${shared.length ? "" : " Folders, and albums shared with a household account, will be listed here."} Albums from people's own accounts are theirs already.`, box, { class: "dim" });
    for (const a of shared) this.choose(`w:${a.key}`, `${a.name} (${this.from(d, a.key).toLowerCase()})`, [["", "Nobody: shows nowhere"], ...d.users.map((u) => [u.id, u.name || "Unnamed user"])], a.owner || "", box, async (value, input) => {
      if (a.owner && !(await this.ask(`Change who owns ${a.name}?`, "It is taken off every screen until the new owner chooses again.", "Change owner"))) { input.value = a.owner; return; }
      this.act("owner", { key: a.key, owner: value || null }, { apply: () => { a.owner = value || null; a.screens = []; } });
    });
  }
  synologyServers(d, box) {
    this.el("p", "People can sign in only to servers on this list.", box, { class: "dim" });
    for (const [id, s] of Object.entries(d.servers)) {
      const bad = risk(s.url, s.verify_ssl);
      this.button("Remove", this.row(s.name, `${s.url}, ${plural(s.count, "account")}`, box), async () => {
        const lost = s.count ? `${plural(s.count, "account")} on it will be removed too, with the albums and choices.` : "Nobody has an account on it.";
        if (await this.ask(`Remove ${s.name}?`, `${lost} Photos on the server are not touched.`, "Remove server")) this.act("server", { remove: id }, { busy: "Removing…", done: `${s.name} removed` });
      }, "plain", `Remove server ${s.name}`);
      if (bad) this.el("p", bad, box, { class: "warn" });
    }
    this.form("server", "Add a server", box, {
      fields: [{ key: "name", label: "Name", hint: "What people will see, for example Family NAS." },
        { key: "url", label: "Address", attrs: { placeholder: "https://nas.local:5001", inputmode: "url", required: "" } },
        { key: "verify_ssl", label: "Check the certificate", hint: "Turn off only if your server made its own certificate.", kind: "checkbox" }],
      note: (v) => risk(v.url, v.verify_ssl), button: "Add server", busy: "Adding…", done: "Server added. People can now sign in to it.",
    });
  }
  allFolders(d, box) {
    this.el("p", "A folder inside a Home Assistant media folder; mount network shares there. Anyone signed in to Home Assistant can browse those, so keep private photos out.", box, { class: "dim" });
    for (const [id, f] of Object.entries(d.folders)) this.button("Remove", this.row(f.name, f.path, box), async () => {
      if (await this.ask(`Remove ${f.name}?`, "It stops showing, and its owner and screens are forgotten. The photos stay in the folder.", "Remove folder")) this.act("folder", { remove: id }, { busy: "Removing…", done: `${f.name} removed` });
    }, "plain", `Remove folder ${f.name}`);
    this.form("folder", "Add a folder", box, {
      fields: [{ key: "path", label: "Folder", attrs: { placeholder: "/media/photos", required: "" } }, { key: "name", label: "Name", hint: "Leave empty to use the folder's own name." }],
      button: "Add folder", busy: "Adding…", done: "Folder added. Now say whose it is.", after: () => { this.opened.set("setup:owners", true); this.render(); },
    });
  }
}
customElements.define("mantelpiece-panel", MantelpiecePanel);
