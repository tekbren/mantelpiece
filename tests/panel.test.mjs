import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

/* Just enough of a browser page to click through the panel. There is no innerHTML on purpose: using it would fail a test. */
class Node {
  constructor(tag = "x") { this.tagName = tag.toUpperCase(); this.kids = []; this.attrs = {}; this.style = {}; this.text = ""; this.value = ""; }
  setConfig(c) { this.config = c; }
  focus() {}
  append(...all) { for (const n of all) { n.parentNode?.kids.splice(n.parentNode.kids.indexOf(n), 1); n.parentNode = this; this.kids.push(n); } }
  replaceChildren(...all) { for (const k of this.kids) k.parentNode = null; this.kids = []; this.append(...all); }
  remove() { this.parentNode?.kids.splice(this.parentNode.kids.indexOf(this), 1); this.parentNode = null; }
  setAttribute(k, v) { this.attrs[k] = v; if (k === "type") this.type = v; }
  getAttribute(k) { return this.attrs[k] ?? null; }
  set textContent(t) { this.kids = []; this.text = String(t); }
  get textContent() { return this.text + this.kids.map((k) => k.textContent).join(" "); }
  get all() { return this.kids.flatMap((k) => [k, ...k.all]); }
  querySelectorAll() { return this.all.filter((n) => n.attrs["data-k"]); }
  attachShadow() { return this.shadowRoot = new Node("shadow"); }
  dispatchEvent(e) { this.sent = e.type; }
}
const answers = [], asked = [];
let Panel;
const document = { createElement: (t) => new Node(t), createElementNS: (_, t) => new Node(t) };
vm.runInNewContext(readFileSync(new URL("../custom_components/mantelpiece/www/panel.js", import.meta.url), "utf8"), {
  HTMLElement: Node, document, customElements: { define: (_, c) => { Panel = c; } }, structuredClone, clearTimeout, setTimeout: () => 0,
  CustomEvent: class { constructor(type) { this.type = type; } }, window: { scrollTo() {}, confirm: (t) => { asked.push(t); return answers.shift() ?? false; } } });

const person = (more) => ({ me: "p", admin: false, users: [], folders: {}, accounts: [], albums: [], screens: { f: { name: "Fridge", owner: null } },
  defaults: { ocd: false, shape: "portrait", size: "hd", every: 5, fade: 2, hold: 14, crop: 100, columns: 0, rows: 0, gap: 6, max: 0, mess: 50, min_size: 40, max_size: 70, show_clock: true, show_weather: true, idle: 5 },
  servers: { s1: { name: "NAS", url: "https://nas.example:5001", verify_ssl: true } }, ...more });
const album = (more) => ({ key: "acc:a1:1", name: "Beach", owner: "p", screens: [], personal: true, ...more });
const signedIn = [{ id: "a1", server: "s1", username: "pat", space: "private" }];
const admin = (more) => person({ me: "boss", admin: true, users: [{ id: "boss", name: "Boss" }, { id: "p", name: "Pat" }, { id: "f", name: "Fridge" }, { id: "t", name: "Tablet" }],
  folders: { d1: { name: "Holidays", path: "/media/holidays" } }, albums: [album({ key: "dir:d1", name: "Holidays", owner: null, personal: false, screens: [] })],
  servers: { s1: { name: "NAS", url: "http://nas.example:5000", verify_ssl: true, count: 2 } }, ...more });
const settle = async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r)); };

async function open(data, refuse = {}, photos = { total: 3, urls: ["/a.jpg", "/b.jpg"] }) {
  const calls = [], samples = [], page = new Panel(), state = { data };
  page.hass = { states: { "weather.home": { attributes: { friendly_name: "Home" } } }, callWS: async ({ type, ...more }) => {
    type = type.replace("mantelpiece/", "");
    if (type === "get") { if (refuse.get) throw new Error(refuse.get); return structuredClone(state.data); }
    if (type === "sample") { samples.push(more.key); if (refuse.sample) throw new Error(refuse.sample); return structuredClone(photos); }
    calls.push([type, JSON.parse(JSON.stringify(more))]); if (refuse[type]) throw new Error(refuse[type]);
  } };
  await settle();
  const root = page.shadowRoot, find = (key) => root.all.find((n) => n.attrs["data-k"] === key);
  return { page, root, calls, samples, state, refuse, find, text: () => root.all.find((n) => n.tagName === "MAIN").textContent, toast: () => page.toast.hidden ? "" : page.toast.textContent,
    player: () => root.all.find((n) => n.tagName === "MANTELPIECE-CARD"),
    tabs: () => root.all.filter((n) => n.attrs.role === "tab").map((n) => n.textContent),
    press: async (key) => { assert.ok(find(key), `no ${key}`); await find(key).onclick(); await settle(); },
    set: async (key, v) => { const n = find(key); assert.ok(n, `no ${key}`); if (typeof v === "boolean") n.checked = v; else n.value = v; await n.onchange?.(); await settle(); },
    submit: async (key) => { let n = find(key); while (n.tagName !== "FORM") n = n.parentNode; await n.onsubmit({ preventDefault() {} }); await settle(); } };
}

test("first time: a person is led to sign in, and lands on their albums with pictures and counts", async () => {
  const p = await open(person());
  assert.match(p.text(), /Put your photos on the screens at home/);
  assert.deepEqual(p.tabs(), ["Photos", "Screens"]);
  await p.press("b:Connect your photos");
  p.find("account:username").value = "pat"; p.find("account:password").value = "s3cret";
  const box = p.find("account:password");
  p.state.data = person({ accounts: signedIn, albums: [album()] });
  await p.submit("account:password");
  assert.deepEqual(p.calls, [["account", { server: "s1", username: "pat", password: "s3cret", otp: "" }]]);
  assert.equal(box.value, "");
  assert.match(p.text(), /pat on NAS.*Beach 3 photos Not showing/);
  assert.equal(p.root.all.find((n) => n.tagName === "IMG").src, "/a.jpg");
  assert.deepEqual(p.samples, ["acc:a1:1"]);
  assert.ok(!p.root.textContent.includes("s3cret"));
});
test("a refused sign-in keeps what was typed and says why; leaving the form wipes the password", async () => {
  const p = await open(person(), { account: "Could not sign in." });
  await p.press("b:Connect your photos");
  p.find("account:username").value = "pat"; p.find("account:password").value = "s3cret";
  await p.submit("account:password");
  assert.equal(p.find("account:username").value, "pat"); assert.equal(p.find("account:password").value, "s3cret");
  assert.match(p.text(), /Could not sign in\./);
  const box = p.find("account:password");
  await p.press("t:screens"); assert.equal(box.value, "");
  await p.press("t:photos"); assert.equal(p.find("account:password"), undefined);
});
const two = { f: { name: "Fridge", owner: null }, h: { name: "Hall", owner: "p" } };
test("an album opens to a switch per screen; two quick switches both count; off takes one away", async () => {
  const p = await open(person({ accounts: signedIn, albums: [album()], screens: two }));
  assert.equal(p.find("s:acc:a1:1:f"), undefined);
  await p.press("a:acc:a1:1");
  const f = p.find("s:acc:a1:1:f"), h = p.find("s:acc:a1:1:h");
  f.checked = true; f.onchange(); const h2 = p.find("s:acc:a1:1:h"); h2.checked = true; h2.onchange(); await settle();
  assert.deepEqual(p.calls, [["show", { key: "acc:a1:1", screens: ["f"] }], ["show", { key: "acc:a1:1", screens: ["f", "h"] }]]);
  p.state.data = person({ accounts: signedIn, albums: [album({ screens: ["f", "h"] })], screens: two });
  await p.page.load(); await settle();
  await p.set("s:acc:a1:1:f", false);
  assert.deepEqual(p.calls.at(-1), ["show", { key: "acc:a1:1", screens: ["h"] }]);
});
test("a refused change is put back, with the reason shown", async () => {
  const p = await open(person({ accounts: signedIn, albums: [album()] }), { show: "not your album" });
  await p.press("a:acc:a1:1"); await p.set("s:acc:a1:1:f", true);
  assert.equal(p.find("s:acc:a1:1:f").checked, false); assert.match(p.toast(), /not your album/);
});
test("a server that cannot be reached is said so, and nothing else breaks", async () => {
  const p = await open(person({ accounts: signedIn, albums: [album()] }), { sample: "down" });
  assert.match(p.text(), /Beach Cannot be reached right now/); assert.ok(p.find("a:acc:a1:1"));
});
test("removing asks first, and does nothing on cancel", async () => {
  const p = await open(person({ accounts: [{ id: "a1", server: "s1", username: "pat" }, { id: "a2", server: "s1", username: "pat2" }], albums: [album()] }));
  answers.push(false); await p.press("b:Remove pat on NAS"); assert.deepEqual(p.calls, []);
  answers.push(true); await p.press("b:Remove pat2 on NAS"); assert.deepEqual(p.calls, [["account", { remove: "a2" }]]);
});
test("cancelling a change of photo source puts the choice back", async () => {
  const p = await open(person({ accounts: signedIn, albums: [album()] }));
  answers.push(false); await p.set("s:a1", "shared");
  assert.equal(p.find("s:a1").value, "private"); assert.deepEqual(p.calls, []);
});
test("a refused password is offered again with the name filled in", async () => {
  const p = await open(person({ accounts: [{ id: "a1", server: "s1", username: "pat", refused: true }], albums: [album({ screens: ["f"] })] }));
  await p.press("b:Sign in again as pat");
  assert.equal(p.find("account:username").value, "pat"); assert.equal(p.find("account:server").value, "s1"); assert.equal(p.find("account:password").value, "");
});
test("an ordinary person cannot change a shared screen, and can set the order of their own", async () => {
  const p = await open(person({ screens: two }));
  await p.press("t:screens");
  assert.match(p.text(), /An administrator sets how this shared screen looks/); assert.equal(p.find("o:f"), undefined); assert.equal(p.find("r:every"), undefined);
  await p.press("p:h"); p.state.data.screens = { ...two, h: { ...two.h, play: { order: "weighted", weight: "newest", no_repeat: false } } }; await p.set("o:h", "weighted");
  assert.equal(p.find("g:h").value, "newest"); assert.equal(p.find("l:tiles"), undefined);
  assert.deepEqual(p.calls, [["play", { user: "h", order: "weighted", weight: "newest", no_repeat: false }]]);
});
test("an administrator sees only the settings that apply to the chosen look, each explained", async () => {
  const p = await open(admin());
  await p.press("t:screens");
  assert.ok(p.find("r:mess")); assert.ok(p.find("r:hold")); assert.equal(p.find("r:columns"), undefined); assert.equal(p.find("r:gap"), undefined);
  await p.press("l:tiles");
  assert.deepEqual(p.calls, [["settings", { user: "f", look: { ocd: true } }]]);
});
test("tiles offer rows and columns, and each change sends just that change", async () => {
  const p = await open(admin({ screens: { f: { name: "Fridge", owner: null, look: { ocd: true } } } }));
  await p.press("t:screens");
  assert.ok(p.find("r:columns")); assert.equal(p.find("r:mess"), undefined);
  await p.set("r:every", "12"); await p.set("c:f", false); await p.set("sh:f", "landscape");
  assert.deepEqual(p.calls.map((c) => c[1].look), [{ every: 12 }, { show_clock: false }, { shape: "landscape" }]);
  await p.set("o:f", "ordered");
  assert.deepEqual(p.calls.at(-1), ["settings", { user: "f", play: { order: "ordered", weight: "newest", no_repeat: false } }]);
  await p.set("n:f", "  "); assert.equal(p.find("n:f").value, "Fridge");
  await p.set("n:f", "Kitchen"); assert.deepEqual(p.calls.at(-1), ["settings", { user: "f", name: "Kitchen" }]);
});
test("a setting saved above the slider's usual end is not cut down", async () => {
  const p = await open(admin({ screens: { f: { name: "Fridge", owner: null, look: { every: 600 } } } }));
  await p.press("t:screens");
  assert.equal(p.find("r:every").attrs.max, "600"); assert.equal(p.find("r:every").value, "600");
});
test("the preview plays your own albums only", async () => {
  const p = await open(admin({ albums: [album({ key: "acc:b:1", owner: "boss", screens: ["f"] }), album({ key: "dir:d1", owner: "p", screens: ["f"], personal: false })] }));
  await p.press("t:screens");
  assert.deepEqual(p.samples.filter((k) => k !== "dir:d1"), ["acc:b:1"]); assert.ok(!p.samples.includes("dir:d1"));
  assert.deepEqual([...p.player().config.sources[0].urls], ["/a.jpg", "/b.jpg"]);
});
test("with none of your albums on a screen there is no preview, and it says why", async () => {
  const p = await open(admin());
  await p.press("t:screens");
  assert.equal(p.player(), undefined); assert.match(p.text(), /Other people's photos are never shown to you/);
});
test("a screen's own user sees no sign-in form", async () => {
  const p = await open(person({ me: "f", servers: {} }));
  assert.match(p.text(), /This user is a screen/); assert.deepEqual(p.tabs(), ["Photos"]); assert.equal(p.find("b:Connect your photos"), undefined);
});
test("administrator: add and remove a screen, asking before it goes", async () => {
  const p = await open(admin());
  await p.press("t:setup"); await p.press("b:Add a screen");
  p.find("screen:user").value = "t"; await p.submit("screen:name");
  assert.deepEqual(p.calls, [["screen", { user: "t", name: "Tablet" }]]);
  answers.push(false); await p.press("b:Remove screen Fridge"); assert.equal(p.calls.length, 1);
  answers.push(true); await p.press("b:Remove screen Fridge"); assert.deepEqual(p.calls[1], ["screen", { user: "f", remove: true }]);
});
test("administrator: servers, folders and owners, asking before anything is lost", async () => {
  const p = await open(admin());
  await p.press("t:setup");
  assert.match(p.text(), /Not encrypted/);
  await p.press("b:Add a server"); p.find("server:name").value = "New"; p.find("server:url").value = "https://b"; p.find("server:verify_ssl").checked = false; await p.submit("server:url");
  await p.press("b:Add a folder"); p.find("folder:path").value = "/media/x"; await p.submit("folder:path");
  answers.push(true, true); asked.length = 0;
  await p.press("b:Remove server NAS"); await p.press("b:Remove folder Holidays");
  await p.set("w:dir:d1", "boss");
  assert.equal(asked.length, 2); assert.match(asked[0], /2 accounts/);
  assert.deepEqual(p.calls, [["server", { name: "New", url: "https://b", verify_ssl: false }], ["folder", { path: "/media/x", name: "" }],
    ["server", { remove: "s1" }], ["folder", { remove: "d1" }], ["owner", { key: "dir:d1", owner: "boss" }]]);
});
test("an administrator's half-typed form survives other changes on the page", async () => {
  const p = await open(admin());
  await p.press("t:setup"); await p.press("b:Add a server"); p.find("server:url").value = "https://half";
  await p.set("w:dir:d1", "p"); assert.equal(p.find("server:url").value, "https://half");
});
test("names are shown as text", async () => {
  const p = await open(person({ accounts: signedIn, albums: [album({ name: "<img src=x onerror=alert(1)>" })] }), {}, { total: 0, urls: [] });
  assert.ok(p.text().includes("<img src=x")); assert.ok(!p.root.all.some((n) => n.tagName === "IMG"));
});
test("if it cannot load, it says so and can try again", async () => {
  const p = await open(person(), { get: "gone" });
  assert.match(p.text(), /could not load.*gone/); delete p.refuse.get;
  await p.press("b:Try again"); assert.match(p.text(), /Put your photos/);
});
test("the sidebar button shows only when it is needed", async () => {
  const { page } = await open(person());
  assert.equal(page.menu.hidden, true); page.narrow = true; assert.equal(page.menu.hidden, false);
  page.menu.onclick(); assert.equal(page.sent, "hass-toggle-menu");
});
