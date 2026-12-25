// Runs the real viz.js without a browser: every page object is a stand-in, and
// the clock is ours. Prints how far the map has turned into the globe at each
// moment after the reader asks for the globe (1 is the flat map, 0 the globe).
const fs = require("fs"), vm = require("vm");
let now = 0, tick = null, blend = null, clicks = {};
const any = () => new Proxy(function () {}, {
  get: (t, k) => k === Symbol.toPrimitive ? () => 0 : k === Symbol.iterator ? undefined : k in t && k !== "name" && k !== "length" ? t[k] : (t[k] = any()),
  set: (t, k, v) => { t[k] = v; return true; },
  apply: () => any(),
});
const button = (view) => Object.assign(any(), {dataset: {view}, addEventListener: (_, f) => { clicks[view] = f; }});
const buttons = ["globe", "map", "vote", "position", "matrix"].map(button);
const stage = Object.assign(any(), {clientWidth: 1100, getBoundingClientRect: () => ({left: 0, top: 0, width: 1100, height: 620})});
const figure = Object.assign(any(), {
  id: "viz-world",
  querySelector: (s) => s === ".viz-stage" ? stage : any(),
  querySelectorAll: (s) => s === "[data-view]" ? buttons : [],
});
const row = {i: "AAA", n: "Aland", v: "YYY", p: "LBI-BAN", c: "EXPLICIT", s: "2024", lon: 0, lat: 0, sm: false};
const pack = {rows: [row], captions: {globe: "", map: "", vote: "", movers: ""}, plain: {}, conf: {}, years: ["2023", "2024", "2025"], view: [1100, 620], flatScale: 190, swatch: {}};
const d3 = Object.assign(any(), {
  geoProjectionMutator: () => (a) => { blend = a; return any(); },
  geoDistance: () => 0,
  easeCubicInOut: (t) => ((t *= 2) <= 1 ? t * t * t : (t -= 2) * t * t + 2) / 2,
  // As in d3: the callback is told the time since the timer began, not the time of day.
  timer: (f) => { const began = now; tick = () => f(now - began); },
});
const document = {
  getElementById: (id) => id === "viz-data" ? {textContent: JSON.stringify(pack)} : id === "viz-world" ? figure : null,
  querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, createElement: () => any(), documentElement: any(), visibilityState: "visible",
};
const world = {
  document, d3, topojson: {feature: () => ({features: []})}, performance: {now: () => now}, location: {search: "", href: "http://localhost/"},
  history: {replaceState() {}}, matchMedia: () => ({matches: false}), URL, URLSearchParams, Map, setTimeout() {}, clearTimeout() {}, addEventListener() {},
  getComputedStyle: () => ({getPropertyValue: () => "#000"}), innerWidth: 1280, devicePixelRatio: 1,
  fetch: () => Promise.resolve({ok: true, json: () => ({objects: {}})}),
};
world.window = world;
now = 1000;  // the page took a second to load, so the timer begins a second late
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), world);
setTimeout(() => {
  if (!tick || !clicks.globe) { console.error("the map did not start"); process.exit(1); }
  now = 3000; tick(); clicks.globe();
  const seen = [0, 100, 250, 400, 500].map((ms) => { now = 3000 + ms; tick(); return blend; });
  console.log(JSON.stringify(seen));
}, 20);
