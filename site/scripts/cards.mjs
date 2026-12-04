// Link preview images (issue #44), made at build time by scripts/prerender.mjs: one 1200×630 PNG
// per campus (name, MW, status, H100e, owner, and a globe turned to the campus) and a default one
// for the home page. Everything is drawn here: land outlines from world-atlas (Natural Earth,
// public domain), the DejaVu fonts from npm, no tile servers and no network.
import { mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { Resvg } from '@resvg/resvg-js';
import { geoDistance, geoGraticule10, geoOrthographic, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';

const require = createRequire(import.meta.url);
const LAND = feature(require('world-atlas/land-110m.json'), 'land');
const GRATICULE = geoGraticule10();
const FONTS = ['DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'].map((f) => join(dirname(require.resolve('dejavu-fonts-ttf/package.json')), 'ttf', f));
const W = 1200, H = 630;
const BG = '#0b0d12', INK = '#e6e9ef', INK2 = '#9aa4b2', DIM = '#6b7280';
const STATUS = { operational: '#3ddc84', 'under construction': '#f5b83d', planned: '#ff7a59' };
const color = (s) => STATUS[s] || INK2;

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const num = (v, digits = 0) => Number(v).toLocaleString('en-US', { maximumFractionDigits: digits });
const compact = (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(2)}M` : v >= 1e3 ? `${Math.round(v / 1e3)}k` : num(v));
const names = (xs) => (xs || []).map((x) => x.name).join(', ');

// DejaVu Sans is wide: about 0.62 em per character in bold, 0.56 in regular, close enough to wrap by.
const fits = (text, size, width, bold = false) => text.length * size * (bold ? 0.62 : 0.56) <= width;
function wrap(text, size, width, bold) {
  const lines = [];
  for (const word of text.split(/\s+/)) {
    const last = lines[lines.length - 1];
    if (last != null && fits(`${last} ${word}`, size, width, bold)) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines;
}
function cut(text, size, width, bold) {
  if (fits(text, size, width, bold)) return text;
  let t = text;
  while (t.length > 1 && !fits(`${t}…`, size, width, bold)) t = t.slice(0, -1);
  return `${t.trimEnd()}…`;
}
const text = (x, y, s, { size = 24, fill = INK, bold = false, spacing = 0, anchor = 'start' } = {}) =>
  `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" font-weight="${bold ? 700 : 400}"${spacing ? ` letter-spacing="${spacing}"` : ''} text-anchor="${anchor}">${esc(s)}</text>`;

/** An orthographic globe turned to `center`, with every campus as a dot and `mark` ringed. */
function globe({ center, cx, cy, r, dots, mark }) {
  const proj = geoOrthographic().rotate([-center[0], -center[1]]).translate([cx, cy]).scale(r).clipAngle(90).precision(0.3);
  const path = geoPath(proj);
  const visible = (p) => geoDistance(p, center) < Math.PI / 2 - 0.03;
  const out = [
    `<circle cx="${cx}" cy="${cy}" r="${r + 18}" fill="#3987e5" fill-opacity="0.05" />`,
    `<circle cx="${cx}" cy="${cy}" r="${r}" fill="#0f1420" stroke="#262b36" stroke-width="1.5" />`,
    `<path d="${path(GRATICULE)}" fill="none" stroke="#1a2130" stroke-width="1" />`,
    `<path d="${path(LAND)}" fill="#1e2635" stroke="#323c50" stroke-width="1" />`,
  ];
  for (const d of dots) {
    if (!visible(d.at)) continue;
    const [x, y] = proj(d.at);
    out.push(`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${d.r.toFixed(1)}" fill="${color(d.status)}" fill-opacity="0.6" stroke="${BG}" stroke-width="0.8" />`);
  }
  if (mark && visible(mark.at)) {
    const [x, y] = proj(mark.at);
    out.push(`<circle cx="${x}" cy="${y}" r="26" fill="none" stroke="${color(mark.status)}" stroke-width="3" />`,
      `<circle cx="${x}" cy="${y}" r="10" fill="${color(mark.status)}" stroke="${BG}" stroke-width="2" />`);
  }
  return out.join('\n');
}

const svg = (body) => `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="DejaVu Sans">
<rect width="${W}" height="${H}" fill="${BG}" />
${body}
</svg>`;

function png(svgText, file) {
  const out = new Resvg(svgText, { font: { fontFiles: FONTS, loadSystemFonts: false, defaultFontFamily: 'DejaVu Sans' } }).render().asPng();
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, out);
}

const footer = (siteUrl, credit) => [
  text(64, 586, siteUrl.replace(/^https?:\/\//, '').replace(/\/$/, ''), { size: 22, fill: INK2 }),
  credit ? text(64, 556, credit, { size: 18, fill: DIM }) : '',
].join('\n');

function campusCard(s, dots, siteUrl) {
  const L = 64, TW = 600;
  const pipeline = s.source === 'pipeline';
  const underwater = s.source === 'underwater';
  const out = [text(L, 92, 'COMPUTE FRONTIER', { size: 22, fill: INK2, bold: true, spacing: 4 }),
               text(L, 124, underwater ? 'Underwater data center · Compute Frontier research' : pipeline ? 'Pipeline project · researched by Compute Frontier from public sources' : 'AI campus · data: Epoch AI (CC BY 4.0)', { size: 20, fill: DIM })];
  // The name: as large as fits in two lines (three at the smallest size).
  let size = 64, lines = wrap(s.name, size, TW, true);
  for (const z of [64, 56, 48, 42]) {
    size = z; lines = wrap(s.name, z, TW, true);
    if (lines.length <= 2 && lines.every((l) => fits(l, z, TW, true))) break;
  }
  lines = lines.slice(0, 3);
  let y = 150 + size;
  for (const l of lines) { out.push(text(L, y, cut(l, size, TW, true), { size, bold: true })); y += size * 1.12; }
  y += 6;
  out.push(`<circle cx="${L + 10}" cy="${y - 9}" r="10" fill="${color(s.status)}" />`,
           text(L + 30, y, s.status || 'status unknown', { size: 28, fill: color(s.status) }));
  if (s.country) out.push(text(L + 30 + (s.status || 'status unknown').length * 28 * 0.5 + 12, y, cut(`· ${s.country}`, 28, 300), { size: 28, fill: INK2 }));
  // Two figures.
  const peak = Math.max(0, ...(s.timeline || []).map((t) => t.power_mw || 0));
  const figs = underwater
    ? [['Reported capacity', s.power_mw != null ? `${num(s.power_mw, 2)} MW` : '—'],
       ['Planned capacity', s.planned_power_mw != null ? `${num(s.planned_power_mw, 2)} MW` : '—']]
    : pipeline
    ? [['Announced', s.power_mw ? `${num(s.power_mw)} MW` : '—'], ['Stage date', s.stage_date || '—']]
    : [[s.power_mw > 0 ? 'Power now' : 'Timeline peak', s.power_mw > 0 ? `${num(s.power_mw)} MW` : peak ? `${num(peak)} MW` : '—'],
       ['H100 equivalents', s.h100e > 0 ? compact(s.h100e) : '—']];
  y += 34;
  figs.forEach(([k, v], i) => {
    const x = L + i * 290;
    out.push(`<rect x="${x}" y="${y}" width="270" height="96" rx="10" fill="#151924" stroke="#262b36" />`,
      text(x + 18, y + 32, k, { size: 20, fill: INK2 }), text(x + 18, y + 76, v, { size: 38, bold: true }));
  });
  y += 96 + 40;
  const owner = pipeline ? s.operator || s.developer : names(s.owners) || s.operator;
  const who = [owner && `${underwater ? 'Operator' : pipeline ? 'Developer' : 'Owner'}: ${owner}`, s.users?.length && `User: ${names(s.users)}`].filter(Boolean).join(' · ');
  if (who) out.push(text(L, y, cut(who, 24, TW + 20), { size: 24, fill: INK }));
  out.push(footer(siteUrl));
  const at = [s.lon, s.lat];
  if (at.every(Number.isFinite)) {
    out.push(globe({ center: [at[0], Math.max(-50, Math.min(50, at[1]))], cx: 950, cy: 315, r: 225, dots, mark: { at, status: s.status } }));
  }
  return svg(out.join('\n'));
}

function defaultCard(sites, dots, siteUrl) {
  const epoch = sites.filter((s) => s.source === 'epoch');
  const gw = epoch.reduce((a, s) => a + (s.status === 'operational' && s.power_mw > 0 ? s.power_mw : 0), 0) / 1000;
  const out = [text(64, 150, 'COMPUTE FRONTIER', { size: 64, bold: true, spacing: 4 }),
    text(64, 204, 'Every known AI data center on one map,', { size: 30, fill: INK }),
    text(64, 244, 'with a dossier per campus and how fast', { size: 30, fill: INK }),
    text(64, 284, 'the scalers build.', { size: 30, fill: INK })];
  if (sites.length) {
    const figs = [['AI campuses', num(epoch.length)], ['GW operational', gw.toFixed(1)], ['In the pipeline', num(sites.filter((s) => s.source === 'pipeline').length)]];
    figs.forEach(([k, v], i) => {
      const x = 64 + i * 200;
      out.push(`<rect x="${x}" y="330" width="184" height="104" rx="10" fill="#151924" stroke="#262b36" />`,
        text(x + 16, 362, k, { size: 19, fill: INK2 }), text(x + 16, 412, v, { size: 40, bold: true }));
    });
  }
  out.push(footer(siteUrl, 'Epoch AI (CC BY 4.0), OpenStreetMap, EIA, EPA, SEC filings'));
  out.push(globe({ center: [-45, 28], cx: 935, cy: 315, r: 245, dots }));
  return svg(out.join('\n'));
}

/**
 * Writes dist/og/default.png and one PNG per site at `cardPath(site)`; returns paths relative to
 * dist, by site id, plus `default`.
 */
export function renderCards(dist, sites, cardPath, siteUrl) {
  const dots = sites.filter((s) => Number.isFinite(s.lon) && Number.isFinite(s.lat))
    .map((s) => ({ at: [s.lon, s.lat], status: s.status, r: 3 + Math.sqrt(Math.max(0, s.power_mw || 0)) / 6 }));
  png(defaultCard(sites, dots, siteUrl), join(dist, 'og', 'default.png'));
  const out = { default: 'og/default.png' };
  for (const s of sites) {
    const rel = cardPath(s);
    png(campusCard(s, dots, siteUrl), join(dist, rel));
    out[s.id] = rel;
  }
  return out;
}
