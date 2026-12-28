import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

/* Just enough of a browser page to click through the panel. There is no innerHTML on purpose: using it would fail a test. */
class Node {
  constructor(tag = "x") { this.tagName = tag.toUpperCase(); this.kids = []; this.attrs = {}; this.style = {}; this.text = ""; this.value = ""; }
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
  focus() { this.shadowFocus = true; }
}
const answers = [], asked = [];
let Panel;
const document = { createElement: (t) => new Node(t), createElementNS: (_, t) => new Node(t) };
vm.runInNewContext(readFileSync(new URL("../custom_components/mantelpiece/www/panel.js", import.meta.url), "utf8"), {
  HTMLElement: Node, document, customElements: { define: (_, c) => { Panel = c; } }, structuredClone, clearTimeout, setTimeout: () => 0,
  CustomEvent: class { constructor(type) { this.type = type; } }, window: { scrollTo() {}, confirm: (t) => { asked.push(t); return answers.shift() ?? false; } } });

const person = (more) => ({ me: "p", admin: false, users: [], folders: {}, accounts: [], albums: [], screens: { f: { name: "Fridge", owner: null } },
  servers: { s1: { name: "NAS", url: "https://nas.example:5001", verify_ssl: true } }, ...more });
const album = (more) => ({ key: "acc:a1:1", name: "Beach", owner: "p", screens: [], personal: true, ...more });
const admin = (more) => person({ me: "boss", admin: true, users: [{ id: "boss", name: "Boss" }, { id: "p", name: "Pat" }, { id: "f", name: "Fridge" }],
  folders: { d1: { name: "Holidays", path: "/media/holidays" } }, albums: [album({ key: "dir:d1", name: "Holidays", personal: false, screens: ["f"] })],
  servers: { s1: { name: "NAS", url: "http://nas.example:5000", verify_ssl: true, count: 2 } }, ...more });
const settle = () => new Promise((r) => setImmediate(r));

async function open(data, refuse = {}) {
  const calls = [], page = new Panel(), state = { data };
  page.hass = { callWS: async ({ type, ...more }) => {
    type = type.replace("mantelpiece/", "");
    if (type === "get") { if (refuse.get) throw new Error(refuse.get); return structuredClone(state.data); }
    calls.push([type, JSON.parse(JSON.stringify(more))]); if (refuse[type]) throw new Error(refuse[type]);
  } };
  await settle();
  const root = page.shadowRoot, find = (key) => root.all.find((n) => n.attrs["data-k"] === key);
  return { page, root, calls, state, refuse, find, text: () => root.all.find((n) => n.tagName === "MAIN").textContent, toast: () => page.toast.hidden ? "" : page.toast.textContent,
    tabs: () => root.all.filter((n) => n.attrs.role === "tab").map((n) => n.textContent),
    press: async (key) => { assert.ok(find(key), `no ${key}`); await find(key).onclick(); await settle(); },
    set: async (key, v) => { const n = find(key); assert.ok(n, `no ${key}`); if (typeof v === "boolean") n.checked = v; else n.value = v; await n.onchange?.(); await settle(); },
    submit: async (key) => { let n = find(key); while (n.tagName !== "FORM") n = n.parentNode; await n.onsubmit({ preventDefault() {} }); await settle(); } };
}

test("first time: a person is led to connect, signs in, and lands on the albums", async () => {
  const p = await open(person());
  assert.match(p.text(), /Welcome.*Add your account.*Pick where each album shows/);
  assert.deepEqual(p.tabs(), ["My albums", "Connections", "Screens"]);
  await p.press("b:Connect your photos");
  p.find("account:username").value = "pat"; p.find("account:password").value = "s3cret";
  const box = p.find("account:password");
  p.state.data = person({ accounts: [{ id: "a1", server: "s1", username: "pat" }], albums: [album()] });
  await p.submit("account:password");
  assert.deepEqual(p.calls, [["account", { server: "s1", username: "pat", password: "s3cret", otp: "" }]]);
  assert.equal(box.value, "");
  assert.match(p.text(), /Nearly there.*pat on NAS Beach Not showing anywhere Fridge \(shared\)/);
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
  await p.press("t:albums"); assert.equal(box.value, "");
  await p.press("t:connections"); assert.equal(p.find("account:password"), undefined);
});
test("tapping a screen sends the whole list; two quick taps both count; a third takes one off", async () => {
  const p = await open(person({ accounts: [{ id: "a1", server: "s1", username: "pat" }], albums: [album()], screens: { f: { name: "Fridge", owner: null }, h: { name: "Hall", owner: "p" } } }));
  p.find("s:acc:a1:1:f").onclick(); p.find("s:acc:a1:1:h").onclick(); await settle(); await settle();
  assert.deepEqual(p.calls, [["show", { key: "acc:a1:1", screens: ["f"] }], ["show", { key: "acc:a1:1", screens: ["f", "h"] }]]);
  p.state.data = person({ albums: [album({ screens: ["f", "h"] })], screens: p.state.data.screens });
  await p.press("s:acc:a1:1:h"); await p.press("s:acc:a1:1:f");
  assert.equal(p.calls[3][1].screens.includes("f"), false);
});
test("a refused change is put back, with the reason shown", async () => {
  const p = await open(person({ albums: [album()] }), { show: "not your album" });
  await p.press("s:acc:a1:1:f");
  assert.equal(p.find("s:acc:a1:1:f").attrs["aria-pressed"], "false"); assert.match(p.toast(), /not your album/);
});
test("removing asks first, and does nothing on cancel", async () => {
  const p = await open(person({ accounts: [{ id: "a1", server: "s1", username: "pat" }, { id: "a2", server: "s1", username: "pat2" }], albums: [album()] }));
  await p.press("t:connections");
  answers.push(false); await p.press("b:Remove pat on NAS"); assert.deepEqual(p.calls, []);
  answers.push(true); await p.press("b:Remove pat2 on NAS"); assert.deepEqual(p.calls, [["account", { remove: "a2" }]]);
});
test("a refused password is offered again with the name filled in", async () => {
  const p = await open(person({ accounts: [{ id: "a1", server: "s1", username: "pat", refused: true }], albums: [album({ screens: ["f"] })] }));
  await p.press("b:Sign in again as pat");
  assert.equal(p.find("account:username").value, "pat"); assert.equal(p.find("account:server").value, "s1"); assert.equal(p.find("account:password").value, "");
});
test("services without a connector are named in one line, with nothing to fill in", async () => {
  const p = await open(person());
  await p.press("t:connections");
  assert.match(p.text(), /Not available yet: your own network share, Google Drive, OneDrive\./);
  assert.equal(p.root.all.filter((n) => n.attrs.class === "card").length, Panel.KINDS.filter((k) => !k.soon).length);
});
test("each screen says how it is set, and the settings button is there once", async () => {
  const p = await open(admin({ screens: { f: { name: "Fridge", owner: null }, h: { name: "Hall", owner: null, look: { ocd: true, idle: 0 }, play: { order: "ordered" } }, e: { name: "Empty", owner: null, empty: true } } }));
  await p.press("t:screens");
  assert.match(p.text(), /Loose pile · starts by itself after 5 minutes · random order/);
  assert.match(p.text(), /Tidy tiles · only starts when opened · oldest to newest/);
  assert.match(p.text(), /Loose pile · nothing to show yet · random order/);
  assert.equal(p.root.all.filter((n) => n.attrs["data-k"] === "b:Open screen settings").length, 1);
});
test("ordinary people get no Set up area and no play order for shared screens", async () => {
  const p = await open(person({ screens: { f: { name: "Fridge", owner: null }, h: { name: "Mine", owner: "p" } } }));
  await p.press("t:screens");
  assert.ok(!p.tabs().includes("Set up")); assert.equal(p.find("o:f"), undefined);
  p.state.data.screens.h.play = { order: "weighted", weight: "newest", no_repeat: false };
  await p.set("o:h", "weighted"); assert.equal(p.find("w:h").value, "newest");
  assert.deepEqual(p.calls[0], ["play", { user: "h", order: "weighted", weight: "newest", no_repeat: false }]);
});
test("a screen's own user gets no sign-in form and no other areas", async () => {
  const p = await open(person({ me: "f", servers: {} }));
  assert.match(p.text(), /This user is a screen/); assert.deepEqual(p.tabs(), ["My albums"]); assert.equal(p.find("b:Connect your photos"), undefined);
});
test("administrator: servers, folders and owners, asking before anything is lost", async () => {
  const p = await open(admin());
  await p.press("t:setup");
  assert.match(p.text(), /Not encrypted/);
  await p.press("b:Add a server"); p.find("server:name").value = "New"; p.find("server:url").value = "https://b"; p.find("server:verify_ssl").checked = false; await p.submit("server:url");
  await p.press("b:Add a folder"); p.find("folder:path").value = "/media/x"; await p.submit("folder:path");
  assert.match(p.text(), /Devices & services > Mantelpiece > Configure/);
  assert.equal(p.find("u:p"), undefined);      // displays are set up in Home Assistant's own settings
  answers.push(true, true, true); asked.length = 0;
  await p.press("b:Remove server NAS"); await p.press("b:Remove folder Holidays");
  await p.set("w:dir:d1", "boss");
  assert.equal(asked.length, 3); assert.match(asked[0], /2 accounts/);
  assert.deepEqual(p.calls, [["server", { name: "New", url: "https://b", verify_ssl: false }], ["folder", { path: "/media/x", name: "" }],
    ["server", { remove: "s1" }], ["folder", { remove: "d1" }], ["owner", { key: "dir:d1", owner: "boss" }]]);
});
test("an administrator's half-typed form survives other changes on the page", async () => {
  const p = await open(admin());
  await p.press("t:setup"); await p.press("b:Add a server"); p.find("server:url").value = "https://half";
  await p.set("w:dir:d1", ""); assert.equal(p.find("server:url").value, "https://half");
});
test("names are shown as text", async () => {
  const p = await open(person({ albums: [album({ name: "<img src=x onerror=alert(1)>" })] }));
  assert.ok(p.text().includes("<img src=x")); assert.ok(!p.root.all.some((n) => n.tagName === "IMG"));
});
test("if it cannot load, it says so and can try again", async () => {
  const p = await open(person(), { get: "gone" });
  assert.match(p.text(), /could not load.*gone/); delete p.refuse.get;
  await p.press("b:Try again"); assert.match(p.text(), /Welcome/);
});
test("the sidebar button shows only when it is needed", async () => {
  const { page } = await open(person());
  assert.equal(page.menu.hidden, true); page.narrow = true; assert.equal(page.menu.hidden, false);
  page.menu.onclick(); assert.equal(page.sent, "hass-toggle-menu");
});
