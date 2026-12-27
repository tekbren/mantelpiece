/* "Mantelpiece" page. Everyone: add your own accounts and tick the screens for your albums. Admin: approve sources, name the
   screens and say whose each shared album is.
   The server checks every change; this page only asks. Names are written as text, never as HTML. */
class MantelpiecePanel extends HTMLElement {
  set hass(h) { const first = !this._hass; this._hass = h; if (first) this.load(); }
  ws(type, more) { return this._hass.callWS({ type: `mantelpiece/${type}`, ...more }); }
  async act(type, more) {
    try { await this.ws(type, more); } catch (e) { window.alert(e.message || "That did not work"); }
    await this.load();
  }
  /* A form keeps what was typed when the server says no, and shows why. */
  form(parent, fields, button, type, more) {
    const form = this.el("form", null, parent), inputs = {};
    for (const [key, label, kind, options] of fields) {
      const row = this.el("label", `${label} `, form); row.style.display = "block";
      const input = this.el(options ? "select" : "input", null, row);
      if (options) for (const [value, text] of options) this.el("option", text, input).value = value;
      else { input.type = kind || "text"; input.autocomplete = kind === "password" ? "new-password" : "off"; }
      if (kind === "checkbox") input.checked = true;
      inputs[key] = input;
    }
    const submit = this.el("button", button, form), error = this.el("p", "", form);
    error.style.color = "var(--error-color)";
    form.onsubmit = async (event) => {
      event.preventDefault(); submit.disabled = true; error.textContent = "";
      const values = Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.type === "checkbox" ? i.checked : i.value]));
      try { await this.ws(type, { ...values, ...more }); await this.load(); }
      catch (e) { error.textContent = e.message || "That did not work"; submit.disabled = false; }
    };
  }
  el(tag, text, parent) { const e = document.createElement(tag); if (text != null) e.textContent = text; parent?.append(e); return e; }
  choose(parent, users, value, none, onchange) {
    const s = this.el("select", null, parent);
    for (const u of [{ id: "", name: none }, ...users]) this.el("option", u.name, s).value = u.id;
    s.value = value || ""; s.onchange = () => onchange(s.value || null);
    return s;
  }
  async load() {
    let d;
    try { d = await this.ws("get"); } catch (e) { this.textContent = `Mantelpiece: ${e.message || "cannot load"}`; return; }
    this.textContent = "";
    const root = this.el("div", null, this);
    root.style.cssText = "padding:20px;max-width:640px;margin:auto;color:var(--primary-text-color)";
    if (!d.screens[d.me] || d.accounts.length) {
      this.el("h2", "Your accounts", root);
      const servers = Object.entries(d.servers);
      if (!servers.length) this.el("p", "No sources are approved yet. An administrator adds them below.", root);
      for (const a of d.accounts) {
        const p = this.el("p", `${a.username} on ${d.servers[a.server]?.name}${a.refused ? " (sign-in refused: add it again)" : a.down ? " (not reachable)" : ""} `, root);
        this.el("button", "Remove", p).onclick = () => this.act("account", { remove: a.id });
      }
      if (servers.length && !d.screens[d.me]) {
        this.el("p", "Only albums you made yourself are used. Your password is kept by Home Assistant, where its administrators can reach it.", root);
        this.form(root, [["server", "Source", null, servers.map(([id, s]) => [id, `${s.name} (${s.url})${s.url.startsWith("http:") ? " - NOT ENCRYPTED" : s.verify_ssl ? "" : " - certificate NOT checked"}`])], ["username", "User name"],
          ["password", "Password", "password"], ["otp", "Two-factor code (if on)"]], "Add account", "account");
      }
    }
    this.el("h2", "Your albums", root);
    const mine = d.albums.filter((a) => a.owner === d.me);
    if (!mine.length) this.el("p", "None yet. Add your account above, or share an album with the screens account and ask an administrator to give it to you.", root);
    for (const a of mine) {
      this.el("h3", a.name, root);
      if (!a.screens.length) this.el("p", "Showing nowhere.", root);
      for (const [id, s] of Object.entries(d.screens)) {
        if (s.owner && s.owner !== d.me) continue;
        const label = this.el("label", null, root); label.style.display = "block";
        const box = this.el("input", null, label); box.type = "checkbox"; box.checked = a.screens.includes(id);
        label.append(` ${s.name}${s.owner ? " (yours)" : " (shared)"}`);
        box.onchange = () => this.act("show", { key: a.key, screens: box.checked ? [...a.screens, id] : a.screens.filter((x) => x !== id) });
      }
    }
    for (const [id, s] of Object.entries(d.screens)) {
      if (!d.admin && s.owner !== d.me) continue;
      const play = { order: "random", weight: "newest", no_repeat: false, ...s.play }, p = this.el("p", `${s.name} plays: `, root);
      const save = (more) => this.act("play", { user: id, ...play, ...more });
      const list = (values, value, key) => { const sel = this.el("select", null, p); for (const [v, label] of values) this.el("option", label, sel).value = v; sel.value = value; sel.onchange = () => save({ [key]: sel.value }); };
      list([["ordered", "In order"], ["weighted", "Weighted"], ["random", "Random"]], play.order, "order");
      if (play.order === "weighted") list([["newest", "newest favoured"], ["on_this_day", "on this day"], ["albums_equal", "albums equally"]], play.weight, "weight");
      const label = this.el("label", null, p), box = this.el("input", null, label); box.type = "checkbox"; box.checked = play.no_repeat; label.append(" no repeats");
      box.onchange = () => save({ no_repeat: box.checked });
    }
    if (!d.admin) return;
    this.el("h2", "Approved sources", root);
    this.el("p", "Synology servers people may sign in to. Use https; over http, passwords cross the network in the clear.", root);
    for (const [id, s] of Object.entries(d.servers)) { const p = this.el("p", `${s.name}: ${s.url}, accounts: ${s.count} `, root); this.el("button", "Remove (and its accounts)", p).onclick = () => this.act("server", { remove: id }); }
    this.form(root, [["name", "Name"], ["url", "Address, e.g. https://nas.local:5001"], ["verify_ssl", "Check the certificate", "checkbox"]], "Approve source", "server");
    this.el("h2", "Folders", root);
    this.el("p", "A folder inside a Home Assistant media folder. Mount network shares there.", root);
    for (const [id, f] of Object.entries(d.folders)) { const p = this.el("p", `${f.name}: ${f.path} `, root); this.el("button", "Remove", p).onclick = () => this.act("folder", { remove: id }); }
    const add = this.el("p", null, root), path = this.el("input", null, add); path.placeholder = "/media/photos";
    this.el("button", "Add folder", add).onclick = () => this.act("folder", { path: path.value });
    this.el("h2", "Whose album is whose", root);
    for (const a of d.albums.filter((x) => !x.personal)) { const p = this.el("p", `${a.name}: `, root); this.choose(p, d.users, a.owner, "nobody", (owner) => this.act("owner", { key: a.key, owner })); }
    this.el("h2", "Screens", root);
    this.el("p", "Each screen signs in as its own Home Assistant user.", root);
    for (const u of d.users) {
      const s = d.screens[u.id], p = this.el("p", null, root);
      const label = this.el("label", null, p), box = this.el("input", null, label); box.type = "checkbox"; box.checked = !!s; label.append(` ${u.name} is a screen `);
      box.onchange = () => this.act("screen", box.checked ? { user: u.id, name: u.name } : { user: u.id, remove: true });
      if (s) this.choose(p, d.users, s.owner, "shared by everyone", (owner) => this.act("screen", { user: u.id, name: s.name, owner }));
    }
  }
}
customElements.define("mantelpiece-panel", MantelpiecePanel);
