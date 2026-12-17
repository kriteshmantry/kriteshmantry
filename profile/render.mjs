// Draws every profile card as an animated SVG, in light and dark, into profile/cards/,
// then writes README.md. Edit profile/config.json, not the cards.
//
// GitHub shows README images as plain <img>: no JavaScript, no hover, no outside files.
// So each SVG carries its own font (JetBrains Mono, cut down to the letters it uses) and
// animates with CSS keyframes only. Every card loops build, hold, clear; its resting
// state is the finished card, which is also what prefers-reduced-motion shows.
import fs from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import path from 'node:path';
import sharp from 'sharp';
import subsetFont from 'subset-font';
import * as icons from 'simple-icons';

const HERE = import.meta.dirname;
const ROOT = path.resolve(HERE, '..');
const CARDS = path.join(HERE, 'cards');
const require = createRequire(import.meta.url);
const config = JSON.parse(await fs.readFile(path.join(HERE, 'config.json'), 'utf8'));

const FULL = 1280;
const HALF = 630;

// ------------------------------------------------------------------ data
const dataFile = path.join(HERE, 'data', 'github.json');
const real = existsSync(dataFile) ? JSON.parse(await fs.readFile(dataFile, 'utf8')) : null;
const data = real ?? sampleData();
const SAMPLE = !real;

function rng(seed) {
  let h = 2166136261;
  for (const c of String(seed)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return () => {
    h += 0x6d2b79f5;
    let t = h;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function sampleData() {
  const rand = rng(config.username + 'sample');
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  const start = new Date(today);
  start.setUTCDate(start.getUTCDate() - 364 - start.getUTCDay());
  const weeks = [];
  let burst = 0;
  for (let d = new Date(start); d <= today; d.setUTCDate(d.getUTCDate() + 1)) {
    if (d.getUTCDay() === 0) weeks.push([]);
    if (rand() < 0.04) burst = 6 + Math.floor(rand() * 18);
    const weekend = d.getUTCDay() === 0 || d.getUTCDay() === 6;
    let count = 0;
    if (burst > 0) { count = 1 + Math.floor(rand() * 9); burst--; }
    else if (rand() < (weekend ? 0.25 : 0.55)) count = 1 + Math.floor(rand() * 5);
    const level = count === 0 ? 0 : count < 3 ? 1 : count < 5 ? 2 : count < 8 ? 3 : 4;
    weeks.at(-1).push({ date: d.toISOString().slice(0, 10), count, level });
  }
  return {
    login: config.username,
    totals: { commits: 412, prs: 37, issues: 12, stars: 58, repos: 21, followers: 40 },
    languages: [
      { name: 'Python', size: 46 }, { name: 'JavaScript', size: 22 }, { name: 'C++', size: 14 },
      { name: 'Astro', size: 8 }, { name: 'CSS', size: 6 }, { name: 'Verilog', size: 4 },
    ],
    calendar: weeks,
  };
}

// ---------------------------------------------------------------- helpers
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const n2 = (v) => +v.toFixed(2);
const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
function mix(a, b, t) {
  const [x, y] = [hex(a), hex(b)];
  return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, '0')).join('');
}
function ramp(colors, n) {
  // n evenly spaced colours along a list of colours
  return Array.from({ length: n }, (_, i) => {
    const p = (i / (n - 1)) * (colors.length - 1);
    const k = Math.min(Math.floor(p), colors.length - 2);
    return mix(colors[k], colors[k + 1], p - k);
  });
}
const fmtDate = (iso) =>
  new Date(iso + 'T00:00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
const fmtShort = (iso) =>
  new Date(iso + 'T00:00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
const num = (v) => v.toLocaleString('en-US');
const textWidth = (s, size) => String(s).length * size * 0.6; // JetBrains Mono advances 0.6em

function wrap(text, maxChars, maxLines = 2) {
  const words = String(text).split(/\s+/);
  const lines = [''];
  for (const w of words) {
    const cur = lines.at(-1);
    if ((cur + ' ' + w).trim().length <= maxChars) lines[lines.length - 1] = (cur + ' ' + w).trim();
    else if (lines.length < maxLines) lines.push(w);
    else { lines[lines.length - 1] = cur.replace(/.?.?.?$/, '...'); break; }
  }
  return lines;
}

// ------------------------------------------------------------------ fonts
const fontFiles = {
  400: require.resolve('@fontsource/jetbrains-mono/files/jetbrains-mono-latin-400-normal.woff2'),
  700: require.resolve('@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2'),
};
const fontBufs = {};
for (const [w, f] of Object.entries(fontFiles)) fontBufs[w] = await fs.readFile(f);

// ------------------------------------------------------------------ icons
function iconPath(slug) {
  if (!slug) return null;
  const key = 'si' + slug.charAt(0).toUpperCase() + slug.slice(1);
  return icons[key]?.path ?? null;
}

// A plain line icon for tools simple-icons does not carry: a rounded square with initials.
function lineIcon(card, x, y, size, label, color, iconText) {
  const initials = iconText || label.replace(/[^A-Za-z0-9 ]/g, '').split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toLowerCase() || '?';
  const fs_ = size * (initials.length > 1 ? 0.42 : 0.55);
  return (
    `<rect x="${n2(x + 1.5)}" y="${n2(y + 1.5)}" width="${size - 3}" height="${size - 3}" rx="${size * 0.22}" fill="none" stroke="${color}" stroke-width="2.6"/>` +
    card.text(x + size / 2, y + size / 2 + fs_ * 0.36, initials, { size: fs_, weight: 700, fill: color, anchor: 'middle' })
  );
}

function logo(card, x, y, size, slug, label, color, iconText) {
  const d = iconPath(slug);
  if (!d) return lineIcon(card, x, y, size, label, color, iconText);
  return `<g transform="translate(${n2(x)} ${n2(y)}) scale(${n2(size / 24)})"><path d="${d}" fill="${color}"/></g>`;
}

// ------------------------------------------------------------------- card
class Card {
  constructor(name, w, h, theme, mode, period = 12) {
    Object.assign(this, { name, w, h, t: theme, mode, T: period });
    this.parts = [];
    this.chars = new Set();
    this.weights = new Set();
    this.css = [];
    this.defs = [];
  }

  add(...s) { this.parts.push(...s); return this; }

  text(x, y, str, { size = 16, weight = 400, fill = this.t.text, anchor = 'start', delay = null, opacity = null } = {}) {
    for (const ch of String(str)) this.chars.add(ch);
    this.weights.add(weight);
    const anim = delay === null ? '' : ` class="f" style="animation-delay:${delay.toFixed(2)}s"`;
    const op = opacity === null ? '' : ` opacity="${opacity}"`;
    return `<text x="${n2(x)}" y="${n2(y)}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}"${op}${anim}>${esc(str)}</text>`;
  }

  sq(x, y, s, fill, delay, { rx = s * 0.22, cls = 'p', extra = '' } = {}) {
    const anim = delay === null ? '' : ` class="${cls}" style="animation-delay:${delay.toFixed(2)}s"`;
    return `<rect x="${n2(x)}" y="${n2(y)}" width="${n2(s)}" height="${n2(s)}" rx="${n2(rx)}" fill="${fill}"${anim}${extra}/>`;
  }

  frame() {
    return `<rect x=".75" y=".75" width="${this.w - 1.5}" height="${this.h - 1.5}" rx="18" fill="${this.t.bg}" stroke="${this.t.border}" stroke-width="1.5"/>`;
  }

  title(label, sub = '') {
    let s = this.text(44, 58, label, { size: 26, weight: 700, delay: 0 });
    if (sub) s += this.text(44 + textWidth(label, 26) + 16, 58, sub, { size: 16, fill: this.t.text2, delay: 0.1 });
    if (SAMPLE && this.sampleAware) s += this.sampleLabel();
    return s;
  }

  sampleLabel() {
    const label = 'Sample data';
    const w = textWidth(label, 13) + 24;
    const x = this.w - 40 - w;
    return (
      `<rect x="${n2(x)}" y="36" width="${n2(w)}" height="28" rx="14" fill="none" stroke="${this.t.squares[2]}" stroke-width="1.5"/>` +
      this.text(x + w / 2, 54.5, label, { size: 13, fill: this.t.text2, anchor: 'middle' })
    );
  }

  async svg(alt) {
    const chars = [...this.chars].join('') || ' ';
    let fonts = '';
    for (const w of [...this.weights].sort()) {
      const sub = await subsetFont(fontBufs[w], chars, { targetFormat: 'woff2' });
      fonts += `@font-face{font-family:JBM;font-weight:${w};src:url(data:font/woff2;base64,${sub.toString('base64')}) format("woff2")}`;
    }
    const T = this.T;
    const style =
      fonts +
      `text{font-family:JBM,ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre}` +
      `.p{transform-box:fill-box;transform-origin:center;animation:pop ${T}s infinite backwards}` +
      `.f{animation:fade ${T}s infinite backwards}` +
      `.flip{transform-box:fill-box;transform-origin:center;animation:flip ${T}s infinite backwards}` +
      `.drop{animation:drop ${T}s infinite backwards}` +
      `@keyframes pop{0%{opacity:0;transform:scale(.15);animation-timing-function:cubic-bezier(.3,1.7,.6,1)}` +
      `3%{opacity:1;transform:scale(1)}88%{opacity:1;transform:scale(1);animation-timing-function:ease-in}` +
      `92%,100%{opacity:0;transform:scale(.15)}}` +
      `@keyframes fade{0%{opacity:0}4%,88%{opacity:1}92%,100%{opacity:0}}` +
      `@keyframes flip{0%{opacity:0;transform:scaleX(0)}4%{opacity:1;transform:scaleX(1)}88%{opacity:1;transform:scaleX(1)}92%,100%{opacity:0;transform:scaleX(0)}}` +
      `@keyframes drop{0%{opacity:0;transform:translateY(-70px);animation-timing-function:cubic-bezier(.5,0,.75,.2)}` +
      `3%{opacity:1;transform:translateY(0);animation-timing-function:ease-out}4%{transform:translateY(-4px)}` +
      `5%,88%{opacity:1;transform:translateY(0)}92%,100%{opacity:0;transform:translateY(0)}}` +
      this.css.join('') +
      `@media (prefers-reduced-motion:reduce){*{animation:none!important}}`;
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" width="${this.w}" height="${this.h}" viewBox="0 0 ${this.w} ${this.h}" role="img" aria-label="${esc(alt)}">` +
      `<title>${esc(alt)}</title><style>${style}</style>` +
      (this.defs.length ? `<defs>${this.defs.join('')}</defs>` : '') +
      this.frame() + this.parts.join('') + `</svg>\n`
    );
  }
}

// ------------------------------------------------------ 5x7 pixel letters
const PIXEL = {
  A: ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
  B: ['11110', '10001', '10001', '11110', '10001', '10001', '11110'],
  C: ['01111', '10000', '10000', '10000', '10000', '10000', '01111'],
  D: ['11110', '10001', '10001', '10001', '10001', '10001', '11110'],
  E: ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
  F: ['11111', '10000', '10000', '11110', '10000', '10000', '10000'],
  G: ['01111', '10000', '10000', '10011', '10001', '10001', '01111'],
  H: ['10001', '10001', '10001', '11111', '10001', '10001', '10001'],
  I: ['11111', '00100', '00100', '00100', '00100', '00100', '11111'],
  J: ['00111', '00010', '00010', '00010', '00010', '10010', '01100'],
  K: ['10001', '10010', '10100', '11000', '10100', '10010', '10001'],
  L: ['10000', '10000', '10000', '10000', '10000', '10000', '11111'],
  M: ['10001', '11011', '10101', '10101', '10001', '10001', '10001'],
  N: ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
  O: ['01110', '10001', '10001', '10001', '10001', '10001', '01110'],
  P: ['11110', '10001', '10001', '11110', '10000', '10000', '10000'],
  Q: ['01110', '10001', '10001', '10001', '10101', '10010', '01101'],
  R: ['11110', '10001', '10001', '11110', '10100', '10010', '10001'],
  S: ['01111', '10000', '10000', '01110', '00001', '00001', '11110'],
  T: ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
  U: ['10001', '10001', '10001', '10001', '10001', '10001', '01110'],
  V: ['10001', '10001', '10001', '10001', '10001', '01010', '00100'],
  W: ['10001', '10001', '10001', '10101', '10101', '10101', '01010'],
  X: ['10001', '10001', '01010', '00100', '01010', '10001', '10001'],
  Y: ['10001', '10001', '01010', '00100', '00100', '00100', '00100'],
  Z: ['11111', '00001', '00010', '00100', '01000', '10000', '11111'],
  0: ['01110', '10001', '10011', '10101', '11001', '10001', '01110'],
  1: ['00100', '01100', '00100', '00100', '00100', '00100', '01110'],
  2: ['01110', '10001', '00001', '00010', '00100', '01000', '11111'],
  3: ['11110', '00001', '00001', '01110', '00001', '00001', '11110'],
  4: ['00010', '00110', '01010', '10010', '11111', '00010', '00010'],
  5: ['11111', '10000', '11110', '00001', '00001', '10001', '01110'],
  6: ['00110', '01000', '10000', '11110', '10001', '10001', '01110'],
  7: ['11111', '00001', '00010', '00100', '01000', '01000', '01000'],
  8: ['01110', '10001', '10001', '01110', '10001', '10001', '01110'],
  9: ['01110', '10001', '10001', '01111', '00001', '00010', '01100'],
  ' ': ['00000', '00000', '00000', '00000', '00000', '00000', '00000'],
};

function pixelWord(word) {
  // grid[row][col] = true where a letter pixel is lit; one blank column between letters
  const letters = [...word.toUpperCase()].map((c) => PIXEL[c] ?? PIXEL[' ']);
  const rows = Array.from({ length: 7 }, (_, r) => letters.map((l) => l[r]).join('0'));
  return rows.map((r) => [...r].map((c) => c === '1'));
}

// ------------------------------------------------------------------ header
async function faceGrid() {
  // 40x40 brightness ranks (0 dark .. 6 bright), or null for background
  const file = path.join(HERE, config.avatar || 'avatar.jpg');
  if (!existsSync(file)) return null;
  let img = sharp(file).rotate();
  if (config.avatarCrop) img = img.extract(config.avatarCrop);
  const { data: px } = await img
    .resize(40, 40, { fit: 'cover', position: sharp.strategy.attention })
    .greyscale()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const at = (x, y) => px[y * 40 + x];
  const corners = [[0, 0], [39, 0], [0, 39], [39, 39], [1, 1], [38, 1]].map(([x, y]) => at(x, y));
  const bg = corners.reduce((a, b) => a + b, 0) / corners.length;
  // A busy background can't be told apart by brightness, so avatarMask can trace the head
  // instead: a polygon of [x, y] points from 0 to 1 across the cropped photo. Cells outside
  // it are background. Without a mask, a plain, light background is found by brightness.
  const mask = config.avatarMask;
  const inside = (px_, py_) => {
    let hit = false;
    for (let a = 0, b = mask.length - 1; a < mask.length; b = a++) {
      const [xa, ya] = mask[a];
      const [xb, yb] = mask[b];
      if (ya > py_ !== yb > py_ && px_ < ((xb - xa) * (py_ - ya)) / (yb - ya) + xa) hit = !hit;
    }
    return hit;
  };
  const isBg = (v, i) =>
    mask ? !inside(((i % 40) + 0.5) / 40, (Math.floor(i / 40) + 0.5) / 40) : bg > 150 && v >= bg - 22;
  const fg = [...px].filter((v, i) => !isBg(v, i)).sort((a, b) => a - b);
  const cut = (q) => fg[Math.min(fg.length - 1, Math.floor(q * fg.length))] ?? 255;
  const edges = [1, 2, 3, 4, 5, 6].map((k) => cut(k / 7));
  return Array.from({ length: 40 }, (_, y) =>
    Array.from({ length: 40 }, (_, x) => {
      const v = at(x, y);
      if (isBg(v, y * 40 + x)) return null;
      return edges.filter((e) => v >= e).length;
    }),
  );
}

function initialsGrid() {
  // No photo yet: initials in the pixel font, three squares per pixel, on a quiet graph.
  const word = pixelWord(initialsFromName());
  const rand = rng(config.username + 'face');
  const w = word[0].length * 3;
  const ox = Math.floor((40 - w) / 2);
  const oy = Math.floor((40 - 21) / 2);
  return Array.from({ length: 40 }, (_, y) =>
    Array.from({ length: 40 }, (_, x) => {
      const gx = Math.floor((x - ox) / 3);
      const gy = Math.floor((y - oy) / 3);
      const lit = x >= ox && y >= oy && gy < 7 && gx < word[0].length && word[gy]?.[gx];
      if (lit) return { level: 3 };
      const r = rand();
      return { level: r < 0.6 ? 0 : r < 0.88 ? 1 : 2 };
    }),
  );
}

function initialsFromName() {
  const parts = (config.fullName || config.headerName).trim().split(/\s+/);
  return (parts[0][0] + (parts[1]?.[0] ?? '')).toUpperCase();
}

async function header(t, mode) {
  const c = new Card('header', FULL, 420, t, mode, 14);
  const face = (await faceGrid()) ?? initialsGrid();
  // Seven shades from the deepest to the palest square. Bright parts of the photo take the
  // palest shade in light mode and the brightest in dark mode, so it reads as a face in both.
  const shades = mode === 'light'
    ? ramp([t.squares[4], t.squares[3], t.squares[2], t.squares[1]], 7)
    : ramp([t.squares[1], t.squares[2], t.squares[3], t.squares[4]], 7);
  const cell = 8.6;
  const fx = 56;
  const fy = (420 - 40 * cell) / 2;
  const rand = rng(config.username + mode);
  let faceSvg = '';
  for (let y = 0; y < 40; y++) {
    for (let x = 0; x < 40; x++) {
      const v = face[y][x];
      // photo cells are brightness ranks; initials cells name a square level directly
      const fill = v === null ? t.squares[0] : typeof v === 'object' ? t.squares[v.level] : shades[v];
      const d = 0.1 + Math.hypot(x - 19.5, y - 19.5) * 0.035 + rand() * 0.12;
      faceSvg += c.sq(fx + x * cell, fy + y * cell, cell - 1.4, fill, d, { rx: 1.6 });
    }
  }
  c.add(faceSvg);

  // The name, on a grid that starts as a random contribution graph.
  const word = pixelWord(config.headerName.slice(0, 8));
  const cols = word[0].length + 2;
  const rows = 9;
  const areaX = 470;
  const areaW = FULL - areaX - 56;
  const nc = Math.min(areaW / cols, 24);
  const gx = areaX;
  const gy = 64;
  let base = '';
  let lit = '';
  let clip = '';
  for (let r = 0; r < rows; r++) {
    for (let col = 0; col < cols; col++) {
      const x = gx + col * nc;
      const y = gy + r * nc;
      const s = nc - 3;
      const roll = rand();
      const lvl = roll < 0.42 ? 0 : roll < 0.7 ? 1 : roll < 0.9 ? 2 : 3;
      base += c.sq(x, y, s, t.squares[lvl], 0.15 + col * 0.028 + rand() * 0.15);
      if (r >= 1 && r <= 7 && col >= 1 && col <= cols - 2 && word[r - 1][col - 1]) {
        lit += c.sq(x, y, s, t.squares[3], 1.6 + col * 0.045 + (r - 1) * 0.012);
        clip += `<rect x="${n2(x)}" y="${n2(y)}" width="${n2(s)}" height="${n2(s)}" rx="${n2(s * 0.22)}"/>`;
      }
    }
  }
  const T = c.T;
  c.css.push(
    `.dim{animation:dim ${T}s infinite}@keyframes dim{0%,12%{opacity:1}17%,90%{opacity:.28}100%{opacity:1}}` +
    `.sweep{animation:sweep ${T}s infinite;transform:translateX(-260px)}` +
    `@keyframes sweep{0%,27%{transform:translateX(-260px)}38%{transform:translateX(${n2(cols * nc + 60)}px)}` +
    `60%{transform:translateX(-260px)}71%{transform:translateX(${n2(cols * nc + 60)}px)}71.01%,100%{transform:translateX(-260px)}}` +
    `@media (prefers-reduced-motion:reduce){.dim{opacity:.28}}`,
  );
  c.defs.push(
    `<clipPath id="name">${clip}</clipPath>` +
    `<linearGradient id="glint" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>` +
    `<stop offset=".5" stop-color="#fff" stop-opacity="${mode === 'light' ? 0.55 : 0.6}"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>`,
  );
  c.add(`<g class="dim">${base}</g>`, lit);
  c.add(`<g clip-path="url(#name)"><rect class="sweep" x="${gx}" y="${gy}" width="200" height="${n2(rows * nc)}" fill="url(#glint)"/></g>`);

  const ty = gy + rows * nc + 62;
  const roleSize = Math.min(32, areaW / (config.role.length * 0.6));
  c.add(c.text(gx, ty, config.role, { size: roleSize, weight: 700, delay: 2.4 }));
  c.add(c.text(gx, ty + 42, config.location, { size: 20, fill: t.text2, delay: 2.6 }));
  c.add(c.text(gx + areaW, ty + 42, `@${config.username}`, { size: 20, fill: t.text2, anchor: 'end', delay: 2.7 }));
  return c;
}

// ------------------------------------------------------------------- about
function about(t, mode) {
  const items = config.about;
  const rowH = 70;
  const top = 116;
  const h = top + items.length * rowH + 20;
  const c = new Card('about', FULL, h, t, mode, 12);
  c.add(c.text(44, 58, 'About', { size: 26, weight: 700, delay: 0 }));
  c.add(c.text(44 + textWidth('About', 26) + 16, 58, '$ git log --graph', { size: 16, fill: t.text2, delay: 0.1 }));
  const lx = 66;
  const y0 = top;
  const y1 = top + (items.length - 1) * rowH;
  const len = y1 - y0 + 30;
  c.css.push(
    `.branch{stroke-dasharray:${len};animation:draw ${c.T}s infinite}` +
    `@keyframes draw{0%{stroke-dashoffset:${len}}${n2(((items.length * 0.45 + 0.4) / c.T) * 100)}%,88%{stroke-dashoffset:0}92%,100%{stroke-dashoffset:${len}}}`,
  );
  c.add(`<path class="branch" d="M${lx} ${y0} V${y1 + 30}" stroke="${t.squares[2]}" stroke-width="4" stroke-linecap="round" fill="none"/>`);
  items.forEach((it, i) => {
    const y = top + i * rowH;
    const d = 0.35 + i * 0.45;
    const hash = createHash('sha1').update(it.message).digest('hex').slice(0, 7);
    c.add(c.sq(lx - 11, y - 11, 22, i === 0 ? t.squares[3] : t.squares[2], d, { rx: 5 }));
    let x = 104;
    c.add(c.text(x, y + 7, hash, { size: 20, fill: t.squares[3], weight: 700, delay: d + 0.1 }));
    x += textWidth(hash, 20) + 18;
    if (i === 0) {
      const ref = '(HEAD -> main)';
      c.add(c.text(x, y + 7, ref, { size: 20, fill: t.text2, delay: d + 0.12 }));
      x += textWidth(ref, 20) + 18;
    }
    const room = Math.floor((FULL - 60 - 160 - x) / (20 * 0.6));
    const msg = it.message.length > room ? it.message.slice(0, room - 3) + '...' : it.message;
    c.add(c.text(x, y + 7, msg, { size: 20, delay: d + 0.15 }));
    c.add(c.text(FULL - 52, y + 7, it.date, { size: 18, fill: t.text2, anchor: 'end', delay: d + 0.2 }));
  });
  return c;
}

// ------------------------------------------------------------------- stack
function stack(t, mode) {
  const items = config.stack.slice(0, 16);
  const perRow = 8;
  const rows = Math.ceil(items.length / perRow);
  const gap = 14;
  const tile = (FULL - 88 - gap * (perRow - 1)) / perRow;
  const top = 92;
  const h = top + rows * (tile + gap) + 30;
  const c = new Card('stack', FULL, h, t, mode, 12);
  c.add(c.text(44, 58, 'Stack', { size: 26, weight: 700, delay: 0 }));
  c.add(c.text(44 + textWidth('Stack', 26) + 16, 58, `${items.length} tools I reach for`, { size: 16, fill: t.text2, delay: 0.1 }));
  items.forEach((it, i) => {
    const r = Math.floor(i / perRow);
    const col = i % perRow;
    const x = 44 + col * (tile + gap);
    const y = top + r * (tile + gap);
    const d = 0.3 + i * 0.12;
    const icon = 46;
    const label = it.name.length * 15 * 0.6 > tile - 16 ? it.name.slice(0, Math.floor((tile - 16) / 9) - 1) + '.' : it.name;
    c.add(
      `<g class="flip" style="animation-delay:${d.toFixed(2)}s">` +
      `<rect x="${n2(x)}" y="${n2(y)}" width="${n2(tile)}" height="${n2(tile)}" rx="14" fill="${t.squares[0]}" stroke="${t.border}" stroke-width="1.5"/>` +
      `<rect x="${n2(x + 10)}" y="${n2(y + 10)}" width="10" height="10" rx="2.5" fill="${t.squares[3]}"/>` +
      logo(c, x + (tile - icon) / 2, y + tile * 0.24, icon, it.icon, it.name, t.text, it.iconText) +
      c.text(x + tile / 2, y + tile - 20, label, { size: 15, anchor: 'middle' }) +
      `</g>`,
    );
  });
  return c;
}

// ------------------------------------------------------------------- stats
function stats(t, mode) {
  const c = new Card('stats', HALF, 420, t, mode, 12);
  c.sampleAware = true;
  c.add(c.title('Stats', real ? 'all public work' : ''));
  const tot = data.totals;
  const bars = [
    ['commits', tot.commits], ['PRs', tot.prs], ['issues', tot.issues], ['stars', tot.stars], ['repos', tot.repos],
  ];
  const maxBlocks = 13;
  const maxLog = Math.log10(Math.max(...bars.map((b) => b[1])) + 1) || 1;
  const colW = (HALF - 88) / bars.length;
  const bw = 50;
  const bh = 14;
  const base = 350;
  bars.forEach(([label, v], i) => {
    const n = v > 0 ? Math.max(1, Math.round((Math.log10(v + 1) / maxLog) * maxBlocks)) : 0;
    const x = 44 + i * colW + (colW - bw) / 2;
    const shades = ramp([t.squares[1], t.squares[2], t.squares[3], t.squares[4]], Math.max(2, maxBlocks));
    let tower = '';
    for (let k = 0; k < n; k++) {
      const y = base - (k + 1) * (bh + 4);
      const d = 0.3 + i * 0.28 + k * 0.07;
      tower += `<rect class="drop" style="animation-delay:${d.toFixed(2)}s" x="${n2(x)}" y="${n2(y)}" width="${bw}" height="${bh}" rx="3.5" fill="${shades[Math.min(k, shades.length - 1)]}"/>`;
    }
    c.add(tower);
    const top = base - n * (bh + 4) - 14;
    c.add(c.text(x + bw / 2, top, num(v), { size: 20, weight: 700, anchor: 'middle', delay: 0.4 + i * 0.28 + n * 0.07 }));
    c.add(c.text(x + bw / 2, base + 32, label, { size: 15, fill: t.text2, anchor: 'middle', delay: 0.2 + i * 0.1 }));
  });
  c.add(`<rect x="44" y="${base + 4}" width="${HALF - 88}" height="2" rx="1" fill="${t.border}"/>`);
  return c;
}

// --------------------------------------------------------------- languages
function languages(t, mode) {
  const c = new Card('languages', HALF, 420, t, mode, 12);
  c.sampleAware = true;
  c.add(c.title('Languages', real ? 'by bytes' : ''));
  const total = data.languages.reduce((a, l) => a + l.size, 0) || 1;
  let langs = data.languages.slice(0, 5).map((l) => ({ name: l.name, p: (l.size / total) * 100 }));
  const rest = 100 - langs.reduce((a, l) => a + l.p, 0);
  if (rest > 0.5) langs.push({ name: 'Other', p: rest });
  // whole squares that still add up to 100
  const floors = langs.map((l) => Math.floor(l.p));
  let left = 100 - floors.reduce((a, b) => a + b, 0);
  langs.map((l, i) => [l.p - floors[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left > 0) { floors[i]++; left--; } });
  langs = langs.map((l, i) => ({ ...l, n: floors[i] })).filter((l) => l.n > 0);
  const colors = ramp(mode === 'light'
    ? [t.squares[4], t.squares[3], t.squares[2], t.squares[1]]
    : [t.squares[4], t.squares[3], t.squares[2], t.squares[1]], Math.max(langs.length, 2));
  const cell = 26;
  const gx = 44;
  const gy = 92;
  let k = 0;
  langs.forEach((l, li) => {
    for (let j = 0; j < l.n; j++, k++) {
      const r = Math.floor(k / 10);
      const col = k % 10;
      c.add(c.sq(gx + col * cell, gy + r * cell, cell - 4, colors[li], 0.3 + k * 0.022, { rx: 4 }));
    }
  });
  const lx = gx + 10 * cell + 34;
  langs.forEach((l, li) => {
    const y = gy + 18 + li * 40;
    const d = 0.4 + li * 0.2;
    c.add(c.sq(lx, y - 13, 16, colors[li], d, { rx: 4 }));
    const name = l.name.length > 12 ? l.name.slice(0, 11) + '.' : l.name;
    c.add(c.text(lx + 28, y, name, { size: 17, delay: d }));
    c.add(c.text(HALF - 44, y, `${l.n}%`, { size: 17, fill: t.text2, anchor: 'end', delay: d }));
  });
  return c;
}

// ------------------------------------------------------------------ streak
function streaks() {
  const days = data.calendar.flat();
  const total = days.reduce((a, d) => a + d.count, 0);
  let longest = { len: 0, start: null, end: null };
  let run = { len: 0, start: null };
  for (const d of days) {
    if (d.count > 0) {
      if (run.len === 0) run.start = d.date;
      run.len++;
      if (run.len > longest.len) longest = { len: run.len, start: run.start, end: d.date };
    } else run = { len: 0, start: null };
  }
  // today may still be empty; a streak that reached yesterday is still alive
  let i = days.length - 1;
  if (i >= 0 && days[i].count === 0) i--;
  let current = { len: 0, start: null, end: i >= 0 ? days[i].date : null };
  for (; i >= 0 && days[i].count > 0; i--) { current.len++; current.start = days[i].date; }
  return { days, total, longest, current, first: days[0]?.date, last: days.at(-1)?.date };
}

function streak(t, mode) {
  const c = new Card('streak', FULL, 330, t, mode, 13);
  c.sampleAware = true;
  const s = streaks();
  c.add(c.title('Contributions', 'the last year'));
  const cell = 15.4;
  const gx = 44;
  const gy = 114;
  const weeks = data.calendar;
  const inLongest = new Set();
  if (s.longest.len) {
    for (const d of s.days) if (d.date >= s.longest.start && d.date <= s.longest.end) inLongest.add(d.date);
  }
  const step = s.longest.len ? Math.min(0.09, 2.6 / s.longest.len) : 0;
  let graph = '';
  let glow = '';
  let lastMonth = -1;
  weeks.forEach((week, wi) => {
    week.forEach((d) => {
      const dt = new Date(d.date + 'T00:00:00Z');
      const row = dt.getUTCDay();
      const x = gx + wi * cell;
      const y = gy + row * cell;
      graph += c.sq(x, y, cell - 3.2, t.squares[d.level], 0.15 + wi * 0.03 + row * 0.01, { rx: 2.6 });
      if (inLongest.has(d.date)) {
        const k = Math.round((dt - new Date(s.longest.start + 'T00:00:00Z')) / 864e5);
        glow += c.sq(x - 1.2, y - 1.2, cell - 0.8, t.squares[4], 2.3 + k * step, { rx: 3.2 });
      }
      if (dt.getUTCDate() <= 7 && row === 0 && dt.getUTCMonth() !== lastMonth) {
        lastMonth = dt.getUTCMonth();
        if (wi < weeks.length - 2) {
          graph += c.text(x, gy - 12, dt.toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' }), { size: 13, fill: t.text2, delay: 0.1 + wi * 0.03 });
        }
      }
    });
  });
  c.add(graph, glow);
  // a small legend, empty to full
  const ly = gy + 7 * cell + 30;
  c.add(c.text(gx, ly, 'Less', { size: 13, fill: t.text2, delay: 0.5 }));
  t.squares.forEach((col, i) => c.add(c.sq(gx + 46 + i * 17, ly - 11, 13, col, 0.5 + i * 0.05, { rx: 2.6 })));
  c.add(c.text(gx + 46 + 5 * 17 + 6, ly, 'More', { size: 13, fill: t.text2, delay: 0.8 }));
  c.add(c.sq(gx + 196, ly - 11, 13, t.squares[4], 0.9, { rx: 2.6 }));
  c.add(c.text(gx + 218, ly, 'longest streak', { size: 13, fill: t.text2, delay: 0.9 }));

  const px = gx + weeks.length * cell + 46;
  const blocks = [
    ['Total', num(s.total), s.first ? `${fmtShort(s.first)} - ${fmtDate(s.last)}` : ''],
    ['Current streak', `${s.current.len} ${s.current.len === 1 ? 'day' : 'days'}`, s.current.len ? `${fmtShort(s.current.start)} - ${fmtShort(s.current.end)}` : 'start one today'],
    ['Longest streak', `${s.longest.len} ${s.longest.len === 1 ? 'day' : 'days'}`, s.longest.len ? `${fmtShort(s.longest.start)} - ${fmtDate(s.longest.end)}` : ''],
  ];
  blocks.forEach(([label, value, sub], i) => {
    const y = gy + 4 + i * 66;
    const d = 1.2 + i * 0.25;
    c.add(c.text(px, y, label, { size: 14, fill: t.text2, delay: d }));
    c.add(c.text(px, y + 30, value, { size: 26, weight: 700, fill: i === 2 ? t.squares[3] : t.text, delay: d + 0.05 }));
    c.add(c.text(FULL - 44, y + 30, sub, { size: 13, fill: t.text2, anchor: 'end', delay: d + 0.1 }));
  });
  return c;
}

// ---------------------------------------------------------------- projects
function projectsHeading(t, mode) {
  const c = new Card('projects', FULL, 100, t, mode, 12);
  c.add(c.text(44, 61, 'Projects', { size: 26, weight: 700, delay: 0 }));
  c.add(c.text(44 + textWidth('Projects', 26) + 16, 61, 'pick one to open it on GitHub', { size: 16, fill: t.text2, delay: 0.1 }));
  for (let i = 0; i < 12; i++) c.add(c.sq(FULL - 44 - 22 - i * 26, 38, 22, t.squares[1 + (i % 4)], 0.2 + i * 0.06, { rx: 5 }));
  return c;
}

function project(p, i, t, mode) {
  const c = new Card(`project-${i + 1}`, HALF, 220, t, mode, 12);
  const rand = rng(p.name + mode);
  c.add(c.sq(40, 34, 26, t.squares[3], 0.1, { rx: 6 }));
  c.add(c.text(80, 56, p.name, { size: 24, weight: 700, delay: 0.15 }));
  wrap(p.description, 52, 2).forEach((line, k) => c.add(c.text(40, 100 + k * 26, line, { size: 17, fill: t.text2, delay: 0.3 + k * 0.1 })));
  let x = 40;
  const y = 168;
  if (p.language) {
    c.add(c.sq(x, y - 12, 14, t.squares[4], 0.5, { rx: 3 }));
    c.add(c.text(x + 22, y, p.language, { size: 15, delay: 0.5 }));
    x += 22 + textWidth(p.language, 15) + 22;
  }
  (p.tags ?? []).slice(0, 3).forEach((tag, k) => {
    const w = textWidth(tag, 14) + 22;
    if (x + w > HALF - 40) return;
    c.add(`<rect class="f" style="animation-delay:${(0.6 + k * 0.1).toFixed(2)}s" x="${n2(x)}" y="${y - 19}" width="${n2(w)}" height="27" rx="13.5" fill="${t.squares[0]}" stroke="${t.border}"/>`);
    c.add(c.text(x + w / 2, y, tag, { size: 14, fill: t.text2, anchor: 'middle', delay: 0.6 + k * 0.1 }));
    x += w + 10;
  });
  // a strip of squares along the top right, like a tiny contribution graph
  for (let k = 0; k < 8; k++) {
    c.add(c.sq(HALF - 40 - 16 - k * 20, 38, 16, t.squares[Math.floor(rand() * 5)], 0.2 + k * 0.05, { rx: 3.5 }));
  }
  return c;
}

// ------------------------------------------------------------------- links
function link(l, i, t, mode) {
  const c = new Card(`link-${i + 1}`, 300, 96, t, mode, 12);
  c.add(c.sq(24, 24, 48, t.squares[3], 0.1, { rx: 11 }));
  c.add(`<g class="f" style="animation-delay:.25s">${logo(c, 34, 34, 28, l.icon, l.label, '#FFFFFF', l.iconText)}</g>`);
  c.add(c.text(90, 57, l.label, { size: 22, weight: 700, delay: 0.3 }));
  for (let k = 0; k < 3; k++) c.add(c.sq(300 - 30 - k * 14, 42, 10, t.squares[3 - k], 0.4 + k * 0.08, { rx: 2.5 }));
  return c;
}

// ------------------------------------------------------------------ footer
function footer(t, mode) {
  const c = new Card('footer', FULL, 210, t, mode, 10);
  const size = 22;
  const cmd = '$ git push origin main';
  [...cmd].forEach((ch, i) => c.add(c.text(44 + i * size * 0.6, 66, ch, { size, fill: i === 0 ? t.squares[3] : t.text, delay: 0.15 + i * 0.05 })));
  const n = 40;
  const s = (FULL - 88 - 130) / n;
  for (let i = 0; i < n; i++) c.add(c.sq(44 + i * s, 96, s - 4, t.squares[3 + (i % 7 === 6 ? 1 : 0)], 1.5 + i * 0.04, { rx: 3 }));
  c.add(c.text(FULL - 44, 116, '100%', { size: 20, weight: 700, anchor: 'end', delay: 1.5 + n * 0.04 }));
  c.add(c.text(44, 168, 'Everything up-to-date', { size, weight: 700, fill: t.squares[3], delay: 3.4 }));
  c.add(c.text(FULL - 44, 168, `github.com/${config.username}`, { size: 16, fill: t.text2, anchor: 'end', delay: 3.5 }));
  return c;
}

// ------------------------------------------------------------------ output
await fs.rm(CARDS, { recursive: true, force: true });
await fs.mkdir(CARDS, { recursive: true });

const projects = config.projects ?? [];
const plan = [
  { id: 'header', make: header, alt: `${config.fullName ?? config.headerName}: ${config.role}, ${config.location}. A portrait drawn in contribution squares beside the name spelled out in squares.` },
  { id: 'about', make: about, alt: 'About, as a git log: ' + config.about.map((a) => `${a.message} (${a.date})`).join('; ') },
  { id: 'stack', make: stack, alt: 'Stack: ' + config.stack.map((s) => s.name).join(', ') },
  { id: 'stats', make: stats, alt: `GitHub stats${SAMPLE ? ' (sample data)' : ''}: ${data.totals.commits} commits, ${data.totals.prs} pull requests, ${data.totals.issues} issues, ${data.totals.stars} stars, ${data.totals.repos} repos` },
  { id: 'languages', make: languages, alt: `Most used languages${SAMPLE ? ' (sample data)' : ''}: ` + data.languages.slice(0, 5).map((l) => l.name).join(', ') },
  { id: 'streak', make: streak, alt: (() => { const s = streaks(); return `Contribution graph for the last year${SAMPLE ? ' (sample data)' : ''}: ${s.total} contributions, current streak ${s.current.len} days, longest streak ${s.longest.len} days.`; })() },
  ...(projects.length ? [{ id: 'projects', make: projectsHeading, alt: 'Projects' }] : []),
  ...projects.slice(0, 4).map((p, i) => ({ id: `project-${i + 1}`, make: (t, m) => project(p, i, t, m), alt: `${p.name}: ${p.description}` })),
  ...config.links.slice(0, 4).map((l, i) => ({ id: `link-${i + 1}`, make: (t, m) => link(l, i, t, m), alt: l.label })),
  { id: 'footer', make: footer, alt: 'git push origin main ... Everything up-to-date' },
];

for (const item of plan) {
  for (const mode of ['light', 'dark']) {
    const card = await item.make(config.colors[mode], mode);
    await fs.writeFile(path.join(CARDS, `${item.id}-${mode}.svg`), await card.svg(item.alt));
  }
}

const pic = (id, alt, width) =>
  `<picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/${id}-dark.svg"><img src="profile/cards/${id}-light.svg" width="${width}" alt="${esc(alt)}"></picture>`;
const altOf = (id) => plan.find((p) => p.id === id).alt;
const block = (inner) => `<p align="center">\n  ${inner}\n</p>\n`;

let md = `<!-- Generated by profile/render.mjs. Edit profile/config.json, then run: npm run render -->\n\n`;
for (const id of ['header', 'about', 'stack']) md += block(pic(id, altOf(id), '100%')) + '\n';
md += block(`${pic('stats', altOf('stats'), '49%')}\n  ${pic('languages', altOf('languages'), '49%')}`) + '\n';
md += block(pic('streak', altOf('streak'), '100%')) + '\n';
if (projects.length) {
  md += block(pic('projects', 'Projects', '100%')) + '\n';
  const cards = projects.slice(0, 4).map((p, i) => `<a href="${esc(p.url)}">${pic(`project-${i + 1}`, altOf(`project-${i + 1}`), '49%')}</a>`);
  for (let i = 0; i < cards.length; i += 2) md += block(cards.slice(i, i + 2).join('\n  ')) + '\n';
}
md += block(config.links.slice(0, 4).map((l, i) => `<a href="${esc(l.url)}">${pic(`link-${i + 1}`, l.label, '23%')}</a>`).join('\n  ')) + '\n';
md += block(pic('footer', altOf('footer'), '100%'));
await fs.writeFile(path.join(ROOT, 'README.md'), md);

// A local preview: the README layout in light and dark, side by side, at GitHub's width.
const column = (mode) => {
  const img = (id, w) => `<img src="cards/${id}-${mode}.svg" style="width:${w}">`;
  const rows = [['header'], ['about'], ['stack'], ['stats', 'languages'], ['streak']];
  if (projects.length) {
    rows.push(['projects']);
    for (let i = 0; i < Math.min(4, projects.length); i += 2) rows.push(projects.slice(i, i + 2).map((_, k) => `project-${i + k + 1}`));
  }
  rows.push(config.links.slice(0, 4).map((_, i) => `link-${i + 1}`), ['footer']);
  const w = (n) => (n === 1 ? '100%' : n === 2 ? '49%' : '23%');
  const bg = config.colors[mode].bg;
  return `<div class="col" style="background:${mode === 'dark' ? '#0d1117' : '#ffffff'}"><h2 style="color:${mode === 'dark' ? '#e6edf3' : '#1f2328'}">${mode}</h2>` +
    rows.map((r) => `<p>${r.map((id) => img(id, w(r.length))).join(' ')}</p>`).join('') + `</div>`;
};
await fs.writeFile(
  path.join(HERE, 'preview.html'),
  `<!doctype html><meta charset="utf-8"><title>Profile cards preview</title>` +
  `<style>body{margin:0;display:flex;flex-wrap:wrap;font-family:system-ui}.col{width:830px;padding:24px 32px}` +
  `p{text-align:center;margin:0 0 12px}img{vertical-align:top}h2{font-weight:500;margin:0 0 16px}</style>` +
  column('light') + column('dark'),
);

console.log(`Rendered ${plan.length * 2} cards${SAMPLE ? ' with sample data' : ` with data fetched ${real.fetchedAt}`}.`);
