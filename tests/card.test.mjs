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
