/* mantelpiece-card: black screen, photos fading in and out at random spots. No dependencies.
   It only draws. Where the pictures come from is a "connector": see SOURCES. Nothing is cached or stored. */
(() => {
  "use strict";
  // every, fade, hold: seconds. shape, size: what the screen is. columns, rows: tidy (ocd) mode, 0 = choose for me.
  // max (0 = by size), min_size, max_size (% of width), mess (0 neat - 100 chaos): messy mode.
  const DEFAULTS = { every: 5, fade: 2, hold: 14, max: 0, min_size: 40, max_size: 70, mess: 50, ocd: false, shape: "portrait", size: "hd", columns: 0, rows: 0, gap: 6, show_clock: false, show_weather: false, weather_entity: "", crop: 100 };
  const WEATHER = { sunny: "☀️", "clear-night": "🌙", partlycloudy: "⛅", cloudy: "☁️", rainy: "🌧️", pouring: "🌧️", lightning: "⛈️", "lightning-rainy": "⛈️", snowy: "❄️", fog: "🌫️", windy: "💨" };
  const SIZES = { tiny: { grid: 1, photos: 1 }, small: { grid: 2, photos: 3 }, hd: { grid: 2, photos: 6 }, "4k": { grid: 3, photos: 12 } };
  const AUTO = { portrait: [2, 2], landscape: [2, 2], square: [2, 2], circle: [1, 1] };     // columns, rows on an HD screen
  const pick = (list, rnd = Math.random) => list[Math.floor(rnd() * list.length)];

  // cut no more of a picture than `crop` per cent allows: past that the frame changes shape inside its place
  function clip(box, aspect, crop) {
    const keep = 1 - Math.max(0, Math.min(100, crop)) / 100, frame = box.w / box.h;
    if (aspect > frame && frame < aspect * keep) { const h = box.w / (aspect * keep); return { ...box, y: box.y + (box.h - h) / 2, h }; }
    if (aspect < frame && aspect < frame * keep) { const w = box.h * aspect / keep; return { ...box, x: box.x + (box.w - w) / 2, w }; }
    return box;
  }
  // these change where pictures sit, so what is up is taken down when one of them changes
  const LAYOUT = ["ocd", "shape", "size", "columns", "rows", "gap", "max", "mess", "min_size", "max_size", "crop"];

  // each connector is async (hass, source) => function that returns the next picture's address (or null)
  const SOURCES = {
    // the mantelpiece integration: one photo this signed-in screen is allowed to show
    screens: async (hass, _, card) => {
      const next = async () => { const r = await hass().callWS({ type: "mantelpiece/next" }); next.status = r; card?.applyLook(r.look); return r.url; };
      return next;
    },
    // fixed list of addresses (demo, or /local/... files)
    list: async (_, s) => { let last; return async () => { if (s.broken) throw new Error("offline"); const u = s.urls.length > 1 ? s.urls.filter((x) => x !== last) : s.urls; return (last = pick(u) ?? null); }; },
    // a camera entity that changes picture by itself, e.g. Album Slideshow (Synology Photos, Google, iCloud, Immich ...)
    camera: async (hass, s) => async () => {
      const p = hass().states[s.entity]?.attributes?.entity_picture;
      if (!p) throw new Error("camera unavailable");
      return `${p}${p.includes("?") ? "&" : "?"}t=${Date.now()}`;
    },
    // any Home Assistant media folder, e.g. Synology DSM's Photos albums or local media: one folder, images only
    media: async (hass, s) => {
      const folder = await hass().callWS({ type: "media_source/browse_media", media_content_id: s.folder });
      const items = (folder.children || []).filter((c) => c.can_play && /^image/.test(c.media_content_type || c.media_class || ""));
      return async () => items.length ? (await hass().callWS({ type: "media_source/resolve_media", media_content_id: pick(items).media_content_id })).url : null;
    },
  };

  // tidy mode: the screen's columns and rows, never more than its size can carry
  function grid(cfg) {
    const cap = (SIZES[cfg.size] || SIZES.hd).grid, auto = AUTO[cfg.shape] || AUTO.portrait, more = cfg.size === "4k" ? 2 : 0;
    const fit = (asked, a) => Math.max(1, Math.min(cap, asked || a + more));
    return cfg.shape === "circle" ? { columns: 1, rows: 1 } : { columns: fit(cfg.columns, auto[0]), rows: fit(cfg.rows, auto[1]) };
  }
  // fill the grid with tiles that may span two cells each way, always on cell lines
  function layout(columns, rows, rnd = Math.random) {
    const used = new Set(), tiles = [], free = (c, r) => c < columns && r < rows && !used.has(`${c},${r}`);
    for (let r = 0; r < rows; r++) for (let c = 0; c < columns; c++) {
      if (!free(c, r)) continue;
      let w = 1, h = 1;
      if (rnd() < 0.3 && free(c + 1, r)) w = 2;
      if (rnd() < 0.3 && free(c, r + 1) && (w === 1 || free(c + 1, r + 1))) h = 2;
      for (let x = c; x < c + w; x++) for (let y = r; y < r + h; y++) used.add(`${x},${y}`);
      tiles.push({ c, r, w, h });
    }
    return tiles;
  }
  // the tile for a new photo: an empty one that suits its shape, else the one up longest that does, else any
  function choose(tiles, aspect, W, H, columns, rows) {
    const suits = (t) => { const a = (W / columns * t.w) / (H / rows * t.h); return aspect > 1.15 ? a >= 0.95 : aspect < 0.87 ? a <= 1.05 : true; };
    const order = [...tiles].sort((a, b) => (a.since || 0) - (b.since || 0)), empty = order.filter((t) => !t.since);
    return empty.find(suits) || empty[0] || order.find(suits) || order[0];
  }

  // messy mode: a random spot. More mess: less care about covering others, more hanging off the edges, more tilt
  function place(W, H, w, h, others, mess = 0, rnd = Math.random) {
    const m = Math.max(0, Math.min(100, mess)) / 100, tries = 1 + Math.round(11 * (1 - m)), bx = w * 0.45 * m, by = h * 0.45 * m;
    let best;
    for (let i = 0; i < tries; i++) {
      const x = -bx + rnd() * Math.max(0, W - w + 2 * bx), y = -by + rnd() * Math.max(0, H - h + 2 * by);
      const cover = others.reduce((a, o) => a + Math.max(0, Math.min(x + w, o.x + o.w) - Math.max(x, o.x)) * Math.max(0, Math.min(y + h, o.y + o.h) - Math.max(y, o.y)), 0);
      if (!best || cover < best.cover) best = { x, y, w, h, cover };
    }
    best.tilt = (rnd() * 2 - 1) * 18 * m;
    return best;
  }

  class MantelpieceCard extends HTMLElement {
    // what an administrator set for this display wins over the card's own settings
    applyLook(look) {
      const said = JSON.stringify(look || {});
      if (said === this._said) return;
      const was = this._cfg;
      this._said = said; this._cfg = { ...this._base, ...look }; this.dataset.shape = this._cfg.shape;
      if (LAYOUT.some((k) => was[k] !== this._cfg[k])) { this._tiles = null; this._changes = 0; this._live().forEach((x) => this._drop(x)); }
      if (!this._cfg.show_clock && !this._cfg.show_weather) this.shadowRoot.querySelector(".info")?.remove();
    }
    setConfig(config) {
      this._base = { ...DEFAULTS, sources: [], ...config }; this._cfg = this._base; this._said = "{}";
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>:host{display:block;position:relative;overflow:hidden;background:#000;width:100%;height:100%;min-height:200px}
        .note{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;color:#e8e4da;font:700 22px system-ui;text-align:center;padding:20px}
        .note svg{width:60%;max-width:280px}.info{position:absolute;left:14px;bottom:12px;z-index:9;color:#fff;font:600 34px system-ui;text-shadow:0 1px 6px #000,0 0 2px #000;display:flex;gap:16px;align-items:baseline}.off{position:absolute;right:10px;bottom:10px;z-index:9;color:#ff5a5a;font:700 13px system-ui;background:#000c;border-radius:8px;padding:4px 8px}
        :host([data-shape="circle"]){clip-path:circle(50%)}
        img{position:absolute;display:block;opacity:0;border-radius:6px;object-fit:cover;will-change:opacity;transition-property:opacity;transition-timing-function:ease-in-out}</style>`;
      this._next = null; this._down = new Set(); this._fails = 0;
      this.dataset.shape = this._cfg.shape;
      if (this.isConnected) this.start();
    }
    static live = new Set();     // the cards on the page now: while one is showing, the screen does not start another
    set hass(h) { this._hass = h; }
    connectedCallback() { MantelpieceCard.live.add(this); if (this._cfg) this.start(); }
    disconnectedCallback() { MantelpieceCard.live.delete(this); this.stop(); }
    async start() {
      this.stop();
      const run = (this._run = {}), hass = () => this._hass;
      if (!this._next) {
        const made = await Promise.all(this._cfg.sources.map((s) => SOURCES[s.type]?.(hass, s, this).catch(() => null)));
        this._next = made.filter(Boolean); this._down = new Set(made.map((m, i) => (m ? null : i)).filter((i) => i != null)); this._total = made.length;
      }
      this._tiles = null; this._since = 0; this._changes = 0; this._status();
      const tick = async () => {
        if (this._run !== run) return;
        await this._add(run).catch(() => {});                     // one bad picture or source never stops the show
        // an empty tidy grid fills quickly, then settles to the chosen pace
        if (this._run === run) this._t = setTimeout(tick, (this._filling ? Math.min(0.6, this._cfg.every) : this._cfg.every) * 1000);
      };
      tick();
    }
    stop() { this._run = null; clearTimeout(this._t); this.shadowRoot?.querySelectorAll("img, .note, .off, .info").forEach((i) => i.remove()); }
    _live() { return [...this.shadowRoot.querySelectorAll("img:not([data-out])")]; }
    _drop(img) { if (img.dataset.out) return; img.dataset.out = "1"; img.style.opacity = "0"; setTimeout(() => img.remove(), this._cfg.fade * 1000 + 100); }
    // nothing to show because everything is down: a cartoon. Some sources down: a small red cross.
    _status() {
      const said = this._next?.length === 1 ? this._next[0].status : null, root = this.shadowRoot;     // the server counts its own sources
      const down = said?.total ? said.down : this._down.size, total = said?.total || this._total || 0;
      const dead = total > 0 && down >= total && !this._live().length;
      let note = root.querySelector(".note"), off = root.querySelector(".off");
      if (dead && !note) { note = document.createElement("div"); note.className = "note"; note.innerHTML = CARTOON; root.append(note); }
      if (!dead) note?.remove();
      if (down && !dead) { if (!off) { off = document.createElement("div"); off.className = "off"; root.append(off); } off.textContent = `\u2715 ${down} of ${total} sources offline`; }
      else off?.remove();
    }
    _info() {
      const { show_clock, show_weather, weather_entity } = this._cfg; if (!show_clock && !show_weather) return;
      let box = this.shadowRoot.querySelector(".info");
      if (!box) { box = document.createElement("div"); box.className = "info"; this.shadowRoot.append(box); }
      const parts = [], w = show_weather ? this._hass?.states[weather_entity] : null;
      if (show_clock) parts.push(new Date().toLocaleTimeString(this._hass?.locale?.language || [], { hour: "numeric", minute: "2-digit" }));
      if (w) parts.push(`${WEATHER[w.state] || ""} ${Math.round(w.attributes.temperature)}°`);
      box.textContent = parts.join("   ");
    }
    async _fetch() {
      if (!this._next.length) return null;
      const i = Math.floor(Math.random() * this._next.length), shown = new Set(this._live().map((x) => x.getAttribute("src")));
      try {
        let url; for (let n = 0; n < 8; n++) { url = await this._next[i](); if (!url || !shown.has(url)) break; }     // not one already up
        if (!url || shown.has(url)) return null;
        const img = new Image(); img.src = url; await img.decode();   // fetched and ready before it starts to show
        this._down.delete(i); return img;
      } catch (_) { this._down.add(i); return null; }              // one bad picture or source never stops the show
    }
    async _add(run) {
      const W = this.clientWidth, H = this.clientHeight;
      const full = () => !this._cfg.ocd && this._live().length >= (this._cfg.shape === "circle" ? 1 : this._cfg.max || (SIZES[this._cfg.size] || SIZES.hd).photos);
      if (full()) return this._info();     // the clock moves on while the screen has all the photos it takes
      const img = await this._fetch(); if (this._run !== run) return;
      this._status(); this._info(); if (!img || full()) return;
      const { ocd, fade, hold, gap, shape, crop } = this._cfg;     // read after asking: the answer may have changed them
      const g = ocd ? grid(this._cfg) : null;
      if (g && !this._tiles) this._tiles = layout(g.columns, g.rows);
      this._filling = !!g && this._tiles.some((t) => !t.since);
      let box;
      if (g) {
        // a big grid now and then starts over with a fresh arrangement, groups of photos changing together
        if (g.columns * g.rows >= 4 && !this._filling && this._changes >= this._tiles.length * 2) {
          this._live().forEach((x) => this._drop(x)); this._tiles = layout(g.columns, g.rows); this._changes = 0; this._filling = true;
        }
        const tile = choose(this._tiles, img.naturalWidth / img.naturalHeight, W, H, g.columns, g.rows);
        if (tile.img) { this._drop(tile.img); this._changes++; }
        tile.img = img; tile.since = ++this._since;
        const cw = (W - gap * (g.columns + 1)) / g.columns, ch = (H - gap * (g.rows + 1)) / g.rows;
        box = { x: gap + tile.c * (cw + gap), y: gap + tile.r * (ch + gap), w: cw * tile.w + gap * (tile.w - 1), h: ch * tile.h + gap * (tile.h - 1), tilt: 0 };
      } else {
        const { min_size: a, max_size: b, mess } = this._cfg, spread = 1 + mess / 200;
        let w = W * (a / spread + Math.random() * Math.max(0, b * spread - a / spread)) / 100, h = w * img.naturalHeight / img.naturalWidth;
        if (h > H * 0.8) { w *= (H * 0.8) / h; h = H * 0.8; }
        box = shape === "circle" ? { x: 0, y: 0, w: W, h: H, tilt: 0 } : place(W, H, w, h, this._live().map((x) => x._box), mess);
        setTimeout(() => this._drop(img), (fade + hold) * 1000);
      }
      box = clip(box, img.naturalWidth / img.naturalHeight, crop);
      img._box = box;
      Object.assign(img.style, { left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${box.h}px`, transform: `rotate(${box.tilt}deg)`, transitionDuration: `${fade}s` });
      this.shadowRoot.append(img); img.getBoundingClientRect(); img.style.opacity = "1";
    }
  }
  // our own drawing: a cloud that has pulled its own plug
  const CARTOON = `<svg viewBox="0 0 220 170" aria-hidden="true"><path d="M55 105c-25 0-38-16-38-33s15-32 34-30c4-22 24-35 46-32 17 2 30 13 34 28 24-3 46 11 46 35s-18 32-38 32z" fill="#cfd8e3"/><circle cx="80" cy="66" r="6" fill="#222"/><circle cx="124" cy="66" r="6" fill="#222"/><path d="M85 90q17-13 34 0" fill="none" stroke="#222" stroke-width="5" stroke-linecap="round"/><path d="M108 105v18q0 20-26 20H62" fill="none" stroke="#f2c94c" stroke-width="6"/><rect x="34" y="132" width="28" height="22" rx="5" fill="#f2c94c"/><path d="M34 138H20M34 148H20" stroke="#aaa" stroke-width="5"/><path d="M148 55q10 14 0 20-10-6 0-20z" fill="#6fb6ff"/></svg><div>Services unavailable</div><div style="font-weight:400;font-size:16px">The photos have gone for a lie down.</div>`;
  // a display left alone shows its photos by itself, over whatever page it is on; minutes are set per display under Configure
  const due = (now, touched, minutes) => minutes > 0 && now - touched >= minutes * 60000;
  // a dialog on the page (a doorbell popup, more-info, the voice assistant) must be seen, and would sit above the photos anyway
  const dialogOpen = (root) => [...(root.querySelectorAll?.("*") || [])].some((e) => (e.tagName === "DIALOG" && e.open) || (e.shadowRoot && dialogOpen(e.shadowRoot)));
  // a photo card that fills most of the screen is already showing photos; a small one on a dashboard is not
  const filling = (win) => [...MantelpieceCard.live].some((c) => { const r = c.getBoundingClientRect(); return r.width * r.height >= win.innerWidth * win.innerHeight / 2; });
  function autostart(win, doc, now = Date.now) {
    let touched = now(), asked = -Infinity, minutes = 0, screen = true, over = null;
    const close = () => { over?.remove(); over = null; touched = now(); };
    // the tap or swipe that closes the photos lands on the cover, so it never presses a button underneath
    const show = (hass) => {
      const cover = doc.createElement("div"), card = doc.createElement("mantelpiece-card");
      cover.setAttribute("role", "button"); cover.setAttribute("aria-label", "Photos, tap to close");
      cover.style.cssText = "position:fixed;inset:0;z-index:2147483000;background:#000;touch-action:none";
      card.setConfig({ sources: [{ type: "screens" }], show_clock: true, show_weather: true, weather_entity: Object.keys(hass.states || {}).find((e) => e.startsWith("weather.")) || "" });
      card.hass = hass; cover.card = card;
      cover.addEventListener("click", (e) => { e.stopPropagation(); close(); });
      cover.addEventListener("pointerup", () => win.setTimeout(() => { if (over === cover) close(); }, 80));     // a swipe makes no click; a tap's click comes first
      cover.append(card); doc.body.append(cover); over = cover;
    };
    for (const type of ["pointerdown", "pointermove", "touchstart", "wheel"]) win.addEventListener(type, () => { touched = now(); }, { capture: true, passive: true });
    win.addEventListener("keydown", (e) => { if (over) { e.preventDefault(); e.stopPropagation(); close(); } touched = now(); }, { capture: true });
    win.addEventListener("location-changed", () => { if (over) close(); });     // a page change from elsewhere (an automation) must be seen
    doc.addEventListener("visibilitychange", close);     // a screen just woken or left behind starts its wait again
    return async () => {
      const hass = doc.querySelector("home-assistant")?.hass;
      if (over) over.card.hass = hass;
      if (!hass || doc.hidden) return;
      // nothing is asked while someone is using the page, and rarely for a user who is not a display
      if ((over || now() - touched >= 60000) && now() - asked >= (screen ? 60000 : 600000)) {
        asked = now();
        try { const r = await hass.callWS({ type: "mantelpiece/idle" }); minutes = r.minutes; screen = r.screen !== false; } catch (_) { minutes = 0; }
      }
      if (over) { if (!minutes || dialogOpen(doc)) close(); return; }
      if (!doc.hidden && due(now(), touched, minutes) && !filling(win) && !dialogOpen(doc)) show(hass);
    };
  }

  Object.assign(MantelpieceCard, { place, grid, layout, choose, clip, due, autostart, SOURCES, SIZES, DEFAULTS });
  customElements.define("mantelpiece-card", MantelpieceCard);
  if (typeof window !== "undefined" && typeof document !== "undefined") setInterval(autostart(window, document), 5000);
})();
