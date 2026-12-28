import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
let Card;
vm.runInNewContext(readFileSync(new URL("../custom_components/mantelpiece/www/mantelpiece-card.js", import.meta.url), "utf8"), { HTMLElement: class {}, customElements: { define: (_, c) => { Card = c; } }, Date, Math });
const { place, grid, layout, choose, clip, SOURCES } = Card;

test("with no mess a photo stays on the screen and avoids the others", () => {
  for (let i = 0; i < 200; i++) { const p = place(540, 960, 300, 225, [], 0); assert.ok(p.x >= 0 && p.y >= 0 && p.x + p.w <= 540 && p.y + p.h <= 960); assert.equal(Math.abs(p.tilt), 0); }
  let n = 0; const rnd = () => [0, 0, 1, 1][n++ % 4];
  assert.equal(place(540, 960, 200, 200, [{ x: 0, y: 0, w: 200, h: 200 }], 0, rnd).cover, 0);
});
test("full mess hangs photos off the edges, but never more than 45%", () => {
  let off = 0;
  for (let i = 0; i < 500; i++) { const p = place(540, 960, 300, 200, [], 100); assert.ok(p.x >= -135 && p.x + p.w <= 675 && p.y >= -90 && p.y + p.h <= 1050); if (p.x < 0 || p.x + p.w > 540) off++; }
  assert.ok(off > 100);
});
test("columns and rows: at most 2x2 on HD, 3x3 on 4K, one on a tiny or round frame", () => {
  const g = (o) => ({ ...grid({ ...Card.DEFAULTS, ...o }) });
  assert.deepEqual(g({}), { columns: 2, rows: 2 });
  assert.deepEqual(g({ columns: 8, rows: 8 }), { columns: 2, rows: 2 });
  assert.deepEqual(g({ shape: "landscape", size: "4k" }), { columns: 3, rows: 3 });
  assert.deepEqual(g({ size: "tiny" }), { columns: 1, rows: 1 });
  assert.deepEqual(g({ shape: "circle", size: "4k" }), { columns: 1, rows: 1 });
});
test("tiles cover every cell exactly once", () => {
  for (let n = 0; n < 300; n++) {
    const seen = new Set();
    for (const t of layout(3, 3)) for (let x = t.c; x < t.c + t.w; x++) for (let y = t.r; y < t.r + t.h; y++) { assert.ok(x < 3 && y < 3 && !seen.has(`${x},${y}`)); seen.add(`${x},${y}`); }
    assert.equal(seen.size, 9);
  }
});
test("a wide photo goes to a wide tile, a tall one to a tall tile", () => {
  const tiles = [{ c: 0, r: 0, w: 1, h: 2 }, { c: 0, r: 2, w: 2, h: 1 }];
  assert.equal(choose(tiles, 1.5, 600, 900, 2, 3), tiles[1]);
  assert.equal(choose(tiles, 0.7, 600, 900, 2, 3), tiles[0]);
});
test("list: never the same picture twice running", async () => {
  const next = await SOURCES.list(null, { urls: ["a", "b"] });
  let last; for (let i = 0; i < 30; i++) { const u = await next(); assert.notEqual(u, last); last = u; }
});
test("camera: fresh address each time, offline when the entity is missing", async () => {
  const next = await SOURCES.camera(() => ({ states: { "camera.a": { attributes: { entity_picture: "/api/camera_proxy/camera.a?token=x" } } } }), { entity: "camera.a" });
  assert.match(await next(), /token=x&t=\d+$/);
  const gone = await SOURCES.camera(() => ({ states: {} }), { entity: "camera.b" });
  await assert.rejects(gone(), /unavailable/);
});
test("media folder: images only, resolved by Home Assistant", async () => {
  const hass = () => ({ callWS: async (m) => m.type.endsWith("browse_media") ? { children: [{ can_play: true, media_content_type: "video/mp4", media_content_id: "v" }, { can_play: true, media_content_type: "image/jpeg", media_content_id: "p" }] } : { url: "/r/" + m.media_content_id } });
  assert.equal(await (await SOURCES.media(hass, { folder: "media-source://x" }))(), "/r/p");
});
test("a picture is cut no more than allowed", () => {
  const box = { x: 10, y: 20, w: 200, h: 200 }, lost = (b, a) => 1 - Math.min(b.w / b.h / a, a / (b.w / b.h));
  assert.deepEqual({ ...clip(box, 1.5, 100) }, box);
  for (const aspect of [0.5, 0.75, 1, 1.5, 3]) for (const crop of [0, 10, 25, 60]) {
    const got = clip(box, aspect, crop);
    assert.ok(lost(got, aspect) <= crop / 100 + 1e-9);
    assert.ok(got.x >= box.x && got.y >= box.y && got.x + got.w <= box.x + box.w + 1e-9 && got.y + got.h <= box.y + box.h + 1e-9);
  }
  assert.deepEqual({ ...clip(box, 2, 0) }, { x: 10, y: 70, w: 200, h: 100 });
});

/* a page with just enough on it for the idle watcher */
function room(minutes, { cards = [], hidden = false, screen = true } = {}) {
  const heard = {}, seen = {}, body = [], dialogs = [], asked = [], clock = { t: 0 }, said = { minutes, screen };
  const make = () => ({ style: {}, on: {}, kids: [], setAttribute() {}, setConfig(c) { this.config = c; }, addEventListener(t, f) { this.on[t] = f; }, append(x) { this.kids.push(x); }, remove() { body.splice(body.indexOf(this), 1); } });
  const hass = { states: { "weather.home": {} }, callWS: async () => { asked.push(clock.t); return said; } };
  const doc = { hidden, createElement: make, querySelector: () => ({ hass }), querySelectorAll: () => [{ shadowRoot: { querySelectorAll: () => dialogs } }], body: { append: (x) => body.push(x) }, addEventListener: (t, f) => { seen[t] = f; } };
  Card.live.clear(); for (const [width, height] of cards) Card.live.add({ getBoundingClientRect: () => ({ width, height }) });
  const win = { innerWidth: 500, innerHeight: 900, addEventListener: (t, f) => { heard[t] = f; }, setTimeout: (f) => f() };
  const tick = Card.autostart(win, doc, () => clock.t);
  return { tick, heard, seen, body, clock, dialogs, asked, said, at: async (s) => { clock.t = s * 1000; await tick(); } };
}
test("left alone for the set time the photos start, and a tap or a swipe closes them for another full wait", async () => {
  const r = room(5);
  await r.at(0); await r.at(299); assert.equal(r.body.length, 0);
  await r.at(300); assert.equal(r.body.length, 1); assert.equal(r.body[0].kids[0].config.weather_entity, "weather.home");
  r.body[0].on.click({ stopPropagation() {} }); assert.equal(r.body.length, 0);
  await r.at(599); assert.equal(r.body.length, 0);
  await r.at(600); assert.equal(r.body.length, 1);
  r.body[0].on.pointerup(); assert.equal(r.body.length, 0);
});
test("a touch or waking the screen puts the start off; a page change or a key closes the photos", async () => {
  const r = room(1);
  await r.at(0); r.clock.t = 50000; r.heard.pointerdown(); await r.at(100); assert.equal(r.body.length, 0);
  await r.at(110); assert.equal(r.body.length, 1);
  r.heard["location-changed"](); assert.equal(r.body.length, 0);
  await r.at(200); r.heard.keydown({ preventDefault() {}, stopPropagation() {} }); assert.equal(r.body.length, 0);
  r.clock.t = 500000; r.seen.visibilitychange(); await r.at(530); assert.equal(r.body.length, 0);
});
test("a page that changes by itself still gets its photos", async () => {
  const r = room(5);
  for (let s = 0; s <= 300; s += 100) { await r.at(s); if (!r.body.length) r.heard["location-changed"](); }
  assert.equal(r.body.length, 1);
});
test("never for 0 minutes, a hidden page, a dialog, or when photos already fill the screen; a small photo card is no bar", async () => {
  const busy = room(1); busy.dialogs.push({ tagName: "DIALOG", open: true });
  for (const r of [room(0), room(1, { hidden: true }), room(1, { cards: [[500, 900]] }), busy]) { await r.at(0); await r.at(9999); assert.equal(r.body.length, 0); }
  const small = room(1, { cards: [[200, 150]] }); await small.at(0); await small.at(60); assert.equal(small.body.length, 1);
});
test("photos that are up go away when there is nothing left to show or a dialog opens", async () => {
  const r = room(1); await r.at(60); assert.equal(r.body.length, 1);
  r.said.minutes = 0; await r.at(125); assert.equal(r.body.length, 0);
  const d = room(1); await d.at(60); d.dialogs.push({ tagName: "DIALOG", open: true }); await d.at(65); assert.equal(d.body.length, 0);
});
test("nothing is asked while the page is in use, and seldom for someone who is not a display", async () => {
  const r = room(0, { screen: false });
  await r.at(30); assert.equal(r.asked.length, 0);
  for (let s = 60; s <= 600; s += 5) await r.at(s);
  assert.equal(r.asked.length, 1);
});
