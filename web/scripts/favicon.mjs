// APEX favicon generator (M10, owner-approved Concept 02: the geometric A with
// its signature arc, transparent, no plate). Run from web/: `npm run favicon`.
//
// Writes:
//   app/icon.svg                         adaptive vector favicon (light/dark tabs)
//   app/apple-icon.png                   180 px, light metal (iOS shows it on black)
//   public/favicon.ico                   16/32/48 PNG-in-ICO, neutral steel; served
//                                        at /favicon.ico for browsers that ask for it,
//                                        deliberately not linked so the SVG wins
//   public/brand/apex-a-arc-{dark-tab,light-tab,neutral}.svg   fixed-colour variants
//
// Geometry: the A and arc of the approved mark, optically weighted for 16 and
// 32 px (thicker left leg and arc, larger terminal). Same identity, heavier.
import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";

const f = (n) => Number(n.toFixed(2));
const path = (pts) => `M${pts.map(([x, y]) => `${f(x)} ${f(y)}`).join("L")}Z`;

// A, micro-weighted. The approved mark's A is
// [104.7,105.5] [116.8,105.5] [137.7,149.5] [125.7,149.5] [108.3,111.3] [53.5,149] [22.5,164.5] [41.3,148.5];
// here the right leg is 17 units wide (was 12) and the left leg about 12 (was 7),
// keeping the original edge slopes, apex flat and tail spike.
const A = [
  [103, 105.5],
  [120, 105.5],
  [140.9, 149.5],
  [123.9, 149.5],
  [108.7, 116.1],
  [59.5, 149.5],
  [18, 166],
  [39.6, 148.5],
];

// Arc: the approved favicon circle, hairline start thickened for small sizes.
const C = { cx: 92, cy: 330, r: 246 };
function arc() {
  const n = 48;
  const ang = (x) => Math.atan2(-Math.sqrt(C.r ** 2 - (x - C.cx) ** 2), x - C.cx);
  const a0 = ang(34);
  const a1 = ang(150);
  const outer = [];
  const inner = [];
  for (let i = 0; i < n; i++) {
    const u = i / (n - 1);
    const a = a0 + (a1 - a0) * u;
    const half = (5 + 11 * u ** 1.1) / 2;
    const x = C.cx + C.r * Math.cos(a);
    const y = C.cy + C.r * Math.sin(a);
    outer.push([x + Math.cos(a) * half, y + Math.sin(a) * half]);
    inner.push([x - Math.cos(a) * half, y - Math.sin(a) * half]);
  }
  const ex = C.cx + C.r * Math.cos(a1);
  const ey = C.cy + C.r * Math.sin(a1);
  const k = 1.3; // terminal scale
  const terminal = [
    [ex + 6 * k, ey - 3 * k],
    [ex + 22 * k, ey + 2 * k],
    [ex + 11 * k, ey + 12 * k],
    [ex - 6 * k, ey + 12 * k],
  ];
  return { blade: path([...outer, ...inner.reverse()]), terminal: path(terminal) };
}
const ARC = arc();
const VIEWBOX = "14 39 168 168";

// M10 visual refinement: the logo's only two changes apply here too. The orange
// terminal is Mugello Burgundy (#490A16) with a fine machined-silver edge (e),
// and the arc no longer fades to orange: it ends in graphite on light tabs and
// in silver on dark ones.
const PALETTES = {
  // For dark tabs: light machined steel; the silver edge carries the terminal.
  "dark-tab": { a0: "#f4f8fb", a1: "#b7c5cf", r0: "#e3eaef", r1: "#c6c9cf", t: "#490a16", e: "#c6c9cf" },
  // For light tabs: dark steel.
  "light-tab": { a0: "#3c4a56", a1: "#1b252d", r0: "#56656f", r1: "#3c4a56", t: "#490a16", e: "#a7acb4" },
  // One colour set that holds on both: mid steel balanced at about 3.5:1 against
  // white and Chrome's dark tab (#35363a) (ICO, where nothing can adapt).
  neutral: { a0: "#86939e", a1: "#76838e", r0: "#7d8b96", r1: "#76838e", t: "#490a16", e: "#a7acb4" },
};

/** The terminal's silver edge, in view-box units (about 0.3 px at 16 px). */
const EDGE = 3;

function svg(p, title = "APEX") {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${VIEWBOX}" role="img" aria-label="${title}">
<defs>
<linearGradient id="a" gradientUnits="userSpaceOnUse" x1="30" y1="100" x2="140" y2="166"><stop offset="0" stop-color="${p.a0}"/><stop offset="1" stop-color="${p.a1}"/></linearGradient>
<linearGradient id="r" gradientUnits="userSpaceOnUse" x1="34" y1="0" x2="176" y2="0"><stop offset="0" stop-color="${p.r0}"/><stop offset="0.55" stop-color="${p.r0}" stop-opacity="0.9"/><stop offset="1" stop-color="${p.r1}"/></linearGradient>
</defs>
<path d="${ARC.blade}" fill="url(#r)"/>
<path d="${ARC.terminal}" fill="${p.t}" stroke="${p.e}" stroke-width="${EDGE}" stroke-linejoin="round"/>
<path d="${path(A)}" fill="url(#a)"/>
</svg>
`;
}

/** Adaptive: light-tab colours by default, dark-tab colours under a dark scheme. */
function adaptive() {
  const L = PALETTES["light-tab"];
  const D = PALETTES["dark-tab"];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${VIEWBOX}" role="img" aria-label="APEX">
<style>
.a0{stop-color:${L.a0}}.a1{stop-color:${L.a1}}.r0{stop-color:${L.r0}}.r1{stop-color:${L.r1}}.t{fill:${L.t};stroke:${L.e}}
@media (prefers-color-scheme:dark){.a0{stop-color:${D.a0}}.a1{stop-color:${D.a1}}.r0{stop-color:${D.r0}}.r1{stop-color:${D.r1}}.t{fill:${D.t};stroke:${D.e}}}
</style>
<defs>
<linearGradient id="a" gradientUnits="userSpaceOnUse" x1="30" y1="100" x2="140" y2="166"><stop offset="0" class="a0"/><stop offset="1" class="a1"/></linearGradient>
<linearGradient id="r" gradientUnits="userSpaceOnUse" x1="34" y1="0" x2="176" y2="0"><stop offset="0" class="r0"/><stop offset="0.55" class="r0" stop-opacity="0.9"/><stop offset="1" class="r1"/></linearGradient>
</defs>
<path d="${ARC.blade}" fill="url(#r)"/>
<path d="${ARC.terminal}" class="t" stroke-width="${EDGE}" stroke-linejoin="round"/>
<path d="${path(A)}" fill="url(#a)"/>
</svg>
`;
}

/** PNG-in-ICO container (supported by every current browser and Windows). */
function ico(pngs) {
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(pngs.length, 4);
  const dir = Buffer.alloc(16 * pngs.length);
  let offset = 6 + dir.length;
  pngs.forEach(({ size, data }, i) => {
    const o = i * 16;
    dir.writeUInt8(size >= 256 ? 0 : size, o);
    dir.writeUInt8(size >= 256 ? 0 : size, o + 1);
    dir.writeUInt8(0, o + 2);
    dir.writeUInt8(0, o + 3);
    dir.writeUInt16LE(1, o + 4);
    dir.writeUInt16LE(32, o + 6);
    dir.writeUInt32LE(data.length, o + 8);
    dir.writeUInt32LE(offset, o + 12);
    offset += data.length;
  });
  return Buffer.concat([header, dir, ...pngs.map((p) => p.data)]);
}

mkdirSync("public/brand", { recursive: true });
writeFileSync("app/icon.svg", adaptive());
for (const [name, p] of Object.entries(PALETTES)) {
  writeFileSync(`public/brand/apex-a-arc-${name}.svg`, svg(p));
}

// Rasterise with Chrome's own SVG renderer (what a browser tab would draw).
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ deviceScaleFactor: 1 });
async function png(markup, size) {
  const uri = `data:image/svg+xml;base64,${Buffer.from(markup).toString("base64")}`;
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(
    `<html><body style="margin:0;background:transparent"><img src="${uri}" width="${size}" height="${size}" style="display:block"></body></html>`,
  );
  await page.locator("img").evaluate((img) => img.decode());
  return page.locator("img").screenshot({ omitBackground: true });
}
const neutral = svg(PALETTES.neutral);
const sizes = [16, 32, 48];
const entries = [];
for (const size of sizes) entries.push({ size, data: await png(neutral, size) });
writeFileSync("public/favicon.ico", ico(entries));
writeFileSync("app/apple-icon.png", await png(svg(PALETTES["dark-tab"]), 180));
await browser.close();
console.log("wrote app/icon.svg, app/apple-icon.png, public/favicon.ico, public/brand/*.svg");
