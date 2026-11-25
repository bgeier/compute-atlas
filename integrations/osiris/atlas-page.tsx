'use client';

/**
 * compute-atlas — /atlas
 * Every known data center on one map (Epoch AI campuses, OpenStreetMap, PeeringDB), and a dossier
 * per site with yearly Sentinel-2 cloudless imagery to watch construction. Data comes from the
 * engine (engine/datacenters.py) through the /api/engine proxy. See docs/SPEC-poc.md.
 *
 * Site names, tags and links come from public sources: render them as text, never as HTML.
 */
import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import 'maplibre-gl/dist/maplibre-gl.css';

const E = (p: string) => `/api/engine${p}`;
const YEARS = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025];
const S2 = (y: number) => `https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-${y}_3857/default/g/{z}/{y}/{x}.jpg`;
const ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';
const DARK_STYLE = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';

const SOURCES = [
  { key: 'epoch', label: 'AI campuses (Epoch AI)', color: '#f5b83d' },
  { key: 'osm', label: 'OpenStreetMap', color: '#4fb3ff' },
  { key: 'peeringdb', label: 'Colocation (PeeringDB)', color: '#9b8cff' },
] as const;
const STATUS_COLOR: Record<string, string> = {
  operational: '#3ddc84', 'under construction': '#f5b83d', planned: '#ff7a59', unknown: '#9aa4b2',
};

type Feature = { geometry: { coordinates: [number, number] }; properties: any };

// ── imagery: a tile mosaic centered on a point ────────────────────────────────
function tileXY(lat: number, lon: number, z: number) {
  const n = 2 ** z;
  const x = ((lon + 180) / 360) * n * 256;
  const r = (lat * Math.PI) / 180;
  const y = ((1 - Math.asinh(Math.tan(r)) / Math.PI) / 2) * n * 256;
  return { x, y };
}

function Mosaic({ lat, lon, url, z, size, span }: { lat: number; lon: number; url: string; z: number; size: number; span: number }) {
  // `span` world pixels at zoom z are shown in a `size` px box.
  const { x, y } = tileXY(lat, lon, z);
  const scale = size / span;
  const tiles = [];
  const x0 = Math.floor((x - span / 2) / 256), x1 = Math.floor((x + span / 2) / 256);
  const y0 = Math.floor((y - span / 2) / 256), y1 = Math.floor((y + span / 2) / 256);
  for (let tx = x0; tx <= x1; tx++) for (let ty = y0; ty <= y1; ty++) {
    tiles.push(
      <img key={`${tx}-${ty}`} alt="" loading="lazy" draggable={false}
        src={url.replace('{z}', String(z)).replace('{x}', String(tx)).replace('{y}', String(ty))}
        style={{ position: 'absolute', width: 256 * scale, height: 256 * scale,
                 left: (tx * 256 - (x - span / 2)) * scale, top: (ty * 256 - (y - span / 2)) * scale }} />);
  }
  return (
    <div style={{ position: 'relative', width: size, height: size, overflow: 'hidden', background: '#111' }}>
      {tiles}
      <div style={{ position: 'absolute', left: size / 2 - 5, top: size / 2 - 5, width: 10, height: 10,
                    border: '2px solid #ff4d6d', borderRadius: 10 }} />
    </div>
  );
}

function PowerChart({ timeline }: { timeline: any[] }) {
  const pts = timeline.filter((t) => t.date && t.power_mw != null);
  if (pts.length < 2) return null;
  const t0 = Date.parse(pts[0].date), t1 = Date.parse(pts[pts.length - 1].date);
  const max = Math.max(...pts.map((p) => p.power_mw));
  const W = 360, H = 90;
  const today = Date.now();
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${((Date.parse(p.date) - t0) / (t1 - t0 || 1)) * W},${H - (p.power_mw / (max || 1)) * (H - 10)}`).join(' ');
  const tx = ((today - t0) / (t1 - t0 || 1)) * W;
  return (
    <svg width={W} height={H + 16} style={{ display: 'block' }}>
      <path d={d} fill="none" stroke="#f5b83d" strokeWidth={2} />
      {tx > 0 && tx < W && <line x1={tx} x2={tx} y1={0} y2={H} stroke="#9aa4b2" strokeDasharray="3 3" />}
      <text x={0} y={H + 13} fill="#9aa4b2" fontSize={10}>{pts[0].date.slice(0, 7)}</text>
      <text x={W} y={H + 13} fill="#9aa4b2" fontSize={10} textAnchor="end">{pts[pts.length - 1].date.slice(0, 7)}</text>
      <text x={2} y={10} fill="#9aa4b2" fontSize={10}>{Math.round(max)} MW</text>
    </svg>
  );
}

function No2Chart({ years }: { years: any[] }) {
  if (years.length < 2) return null;
  const W = 360, H = 90;
  const max = Math.max(...years.flatMap((y) => [y.site, y.background]));
  const min = Math.min(...years.flatMap((y) => [y.site, y.background]));
  const X = (i: number) => (i / (years.length - 1)) * (W - 8) + 4;
  const Y = (v: number) => H - ((v - min) / (max - min || 1)) * (H - 14) - 4;
  const line = (k: string) => years.map((y, i) => `${i ? 'L' : 'M'}${X(i)},${Y(y[k])}`).join(' ');
  return (
    <svg width={W} height={H + 16} style={{ display: 'block' }} role="img"
         aria-label="NO2 at the campus and in the surrounding ring, by year">
      <path d={line('background')} fill="none" stroke="#9aa4b2" strokeWidth={1.5} strokeDasharray="4 3" />
      <path d={line('site')} fill="none" stroke="#ff7a59" strokeWidth={2} />
      {years.map((y, i) => <text key={y.year} x={X(i)} y={H + 13} fill="#9aa4b2" fontSize={10}
        textAnchor={i === 0 ? 'start' : i === years.length - 1 ? 'end' : 'middle'}>{y.year}</text>)}
    </svg>
  );
}

const STRESS_COLOR = (label?: string) => !label ? '#9aa4b2' : /extremely/i.test(label) ? '#ff4d6d'
  : /^high/i.test(label) ? '#ff7a59' : /medium/i.test(label) ? '#f5b83d' : '#3ddc84';

function Surroundings({ s }: { s: any }) {
  const sur = s.surroundings || {};
  const h3 = (t: string) => <h3 style={{ fontSize: 13, fontWeight: 600, margin: '14px 0 6px' }}>{t}</h3>;
  const note = (t: any) => <p style={{ fontSize: 10, color: '#6b7280', marginTop: 4 }}>{t}</p>;
  const row = (k: string, v: any) => (<div style={{ display: 'flex', gap: 8, fontSize: 12, padding: '2px 0' }}>
    <span style={{ color: '#9aa4b2', minWidth: 110 }}>{k}</span><span>{v}</span></div>);
  const past = (s.timeline || []).filter((t: any) => t.date && t.date <= new Date().toISOString().slice(0, 10) && t.water_mgd != null);
  const water = past.length ? past[past.length - 1].water_mgd : null;
  const w = sur.water, air = sur.air, no2 = sur.no2 || {};
  const yrs = no2.years || [];
  return (<>
    {h3('Water')}
    {row('Campus water use', water == null ? '—' : `${fmt(water, 2)} million gal/day (Epoch estimate)`)}
    {w ? (<>
      {row('Basin water stress', <span style={{ color: STRESS_COLOR(w.stress) }}>{w.stress || 'no data'}</span>)}
      {row('Depletion', w.depletion || '—')}
      {row('Drought risk', w.drought_risk || '—')}
      {note('Water stress: share of the river basin’s renewable supply that is withdrawn each year. WRI Aqueduct 4.0 (CC-BY 4.0), baseline 1979–2019.')}
    </>) : row('Basin water stress', 'not looked up yet')}

    {s.country === 'United States' && (<>
      {h3(`Air permits within ${air?.radius_mi ?? 3} miles`)}
      {!air && <p style={{ fontSize: 12, color: '#9aa4b2' }}>Not looked up yet.</p>}
      {air && air.facilities?.length === 0 && <p style={{ fontSize: 12, color: '#9aa4b2' }}>No air-permitted facilities on record nearby.</p>}
      {air?.facilities?.length > 0 && (
        <div style={{ fontSize: 11 }}>
          {air.facilities.map((f: any, i: number) => (
            <div key={i} style={{ padding: '4px 0', borderBottom: '1px solid #1c2029' }}>
              <div style={{ display: 'flex', gap: 6, alignItems: 'baseline' }}>
                {f.flag && <span style={{ fontSize: 10, padding: '0 5px', borderRadius: 3, color: '#000',
                  background: f.flag === 'data center' ? '#f5b83d' : '#ff7a59' }}>{f.flag}</span>}
                {/^\d+$/.test(f.registry_id || '')
                  ? <a href={`https://echo.epa.gov/detailed-facility-report?fid=${f.registry_id}`} target="_blank"
                       rel="noopener noreferrer nofollow" style={{ color: '#4fb3ff' }}>{f.name}</a>
                  : <span>{f.name}</span>}
                <span style={{ color: '#9aa4b2', marginLeft: 'auto', whiteSpace: 'nowrap' }}>{f.km} km</span>
              </div>
              <div style={{ color: '#9aa4b2' }}>{[f.class, f.status, f.compliance].filter(Boolean).join(' · ')}</div>
            </div>))}
          {air.total > air.facilities.length && note(`${air.total - air.facilities.length} more not shown.`)}
        </div>)}
      {note('EPA ECHO. On-site turbines and backup generators are usually permitted under the campus’s or a power company’s name; “Synthetic minor” means the operator accepted limits to stay under major-source thresholds.')}
    </>)}

    {h3('NO₂ from orbit')}
    {no2.configured === false && <p style={{ fontSize: 12, color: '#9aa4b2' }}>
      Off: add a free NASA Earthdata token as <code>EARTHDATA_TOKEN</code> in <code>.devcontainer/.env</code> and restart the app.</p>}
    {no2.error && <p style={{ fontSize: 12, color: '#ff7a59' }}>{no2.error}</p>}
    {no2.configured && !no2.error && yrs.length === 0 && <p style={{ fontSize: 12, color: '#9aa4b2' }}>
      {s.country === 'United States' ? 'Loading, or outside the product’s coverage.' : 'Only available for the continental US.'}</p>}
    {yrs.length > 0 && (<>
      <No2Chart years={yrs} />
      <div style={{ fontSize: 10, color: '#9aa4b2', display: 'flex', gap: 12 }}>
        <span><span style={{ color: '#ff7a59' }}>━</span> within 3 km</span>
        <span><span style={{ color: '#9aa4b2' }}>╌</span> 15–30 km ring</span>
      </div>
      <table style={{ width: '100%', fontSize: 11, marginTop: 6 }}>
        <thead><tr style={{ color: '#9aa4b2', textAlign: 'left' }}><th>Year</th><th>Campus</th><th>Ring</th><th>Excess</th></tr></thead>
        <tbody>{yrs.map((y: any) => (
          <tr key={y.year}><td>{y.year}</td><td>{y.site.toPrecision(3)}</td><td>{y.background.toPrecision(3)}</td>
            <td style={{ color: (y.excess_pct ?? 0) > 10 ? '#ff7a59' : undefined }}>{y.excess_pct == null ? '—' : `${y.excess_pct > 0 ? '+' : ''}${y.excess_pct}%`}</td></tr>))}
        </tbody>
      </table>
      {note(`Tropospheric NO₂ column${no2.units ? ` (${no2.units})` : ''}, yearly mean. NASA HAQAST oversampled Sentinel-5P TROPOMI, ~1 km. A rising excess over the ring points to a local source such as on-site turbines; roads and industry nearby also count.`)}
    </>)}
  </>);
}

const fmt = (v: any, digits = 0) => (v == null ? '—' : Number(v).toLocaleString(undefined, { maximumFractionDigits: digits }));
const names = (xs?: any[]) => (xs && xs.length ? xs.map((x) => x.name + (x.confidence && x.confidence !== 'confident' ? ` (${x.confidence})` : '')).join(', ') : '—');

function Dossier({ id, onClose }: { id: string; onClose: () => void }) {
  const [s, setS] = useState<any>(null);
  const [err, setErr] = useState('');
  const [big, setBig] = useState<number | 'esri' | null>(null);
  useEffect(() => {
    setS(null); setErr('');
    fetch(E('/datacenters/site/' + id.split('/').map(encodeURIComponent).join('/')))
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(setS).catch(() => setErr('Could not load this site.'));
  }, [id]);
  const row = (k: string, v: any) => (<div style={{ display: 'flex', gap: 8, fontSize: 12, padding: '2px 0' }}>
    <span style={{ color: '#9aa4b2', minWidth: 110 }}>{k}</span><span>{v}</span></div>);
  return (
    <aside style={{ position: 'absolute', top: 0, right: 0, bottom: 0, width: 420, maxWidth: '100%', overflowY: 'auto', overflowX: 'hidden',
                    background: 'rgba(12,14,20,0.97)', borderLeft: '1px solid #262b36', color: '#e6e9ef', padding: 16, zIndex: 10 }}>
      <button onClick={onClose} style={{ float: 'right', color: '#9aa4b2' }} aria-label="Close">✕</button>
      {err && <p>{err}</p>}
      {!s && !err && <p style={{ color: '#9aa4b2' }}>Loading…</p>}
      {s && (<>
        <h2 style={{ fontSize: 18, fontWeight: 700, marginRight: 24 }}>{s.name}</h2>
        <div style={{ fontSize: 12, color: '#9aa4b2', margin: '4px 0 10px' }}>
          {SOURCES.find((x) => x.key === s.source)?.label} ·{' '}
          <span style={{ color: STATUS_COLOR[s.status] || '#9aa4b2' }}>{s.status}</span>
        </div>
        {row('Operator', s.operator || '—')}
        {s.users && row('Users', names(s.users))}
        {row('Country', s.country || '—')}
        {row('Address', s.address || '—')}
        {s.source === 'epoch' && row('Location', s.geocode_quality === 'epoch' ? "Epoch AI's map"
          : s.geocode_quality === 'exact' ? 'geocoded from address'
          : s.geocode_quality === 'approximate' ? 'approximate (city level)' : 'not found')}
        {s.source === 'epoch' && (<>
          {row('Power', `${fmt(s.power_mw)} MW`)}
          {row('H100 equivalents', fmt(s.h100e))}
          {row('Capital cost', s.capex_usd_bn == null ? '—' : `$${fmt(s.capex_usd_bn, 1)}B (2025 USD)`)}
          {row('Chips', (s.chips || []).join(', ') || '—')}
          {row('Project', s.project || '—')}
          {row('Investors', names(s.investors))}
          {row('Builders', names(s.builders))}
          {row('Energy', names(s.energy))}
        </>)}
        {s.lat != null && (<>
          <h3 style={{ fontSize: 13, fontWeight: 600, margin: '14px 0 6px' }}>From orbit, year by year</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 6 }}>
            {YEARS.map((y) => (
              <button key={y} onClick={() => setBig(y)} style={{ textAlign: 'left' }}>
                <Mosaic lat={s.lat} lon={s.lon} url={S2(y)} z={15} size={124} span={512} />
                <div style={{ fontSize: 11, color: '#9aa4b2' }}>{y}</div>
              </button>))}
          </div>
          <button onClick={() => setBig('esri')} style={{ marginTop: 6, textAlign: 'left' }}>
            <Mosaic lat={s.lat} lon={s.lon} url={ESRI} z={17} size={388} span={2048} />
            <div style={{ fontSize: 11, color: '#9aa4b2' }}>Current high-resolution view (Esri, date not shown)</div>
          </button>
          <p style={{ fontSize: 10, color: '#6b7280', marginTop: 4 }}>
            Sentinel-2 cloudless by EOX IT Services GmbH (contains modified Copernicus Sentinel data), 10 m. Area ≈ 2 km across.
          </p>
        </>)}
        {s.timeline?.length > 0 && (<>
          <h3 style={{ fontSize: 13, fontWeight: 600, margin: '14px 0 6px' }}>Timeline (Epoch AI estimates)</h3>
          <PowerChart timeline={s.timeline} />
          <table style={{ width: '100%', fontSize: 11, marginTop: 6 }}>
            <thead><tr style={{ color: '#9aa4b2', textAlign: 'left' }}><th>Date</th><th>Status</th><th>MW</th><th>H100e</th><th>$B</th><th>Water</th></tr></thead>
            <tbody>{s.timeline.map((t: any, i: number) => {
              // Epoch's status is sometimes a sentence (often the same as the note): show it under the row.
              const long = (t.status || '').length > 30;
              const extra = [long ? t.status : null, t.notes && t.notes !== t.status ? t.notes : null]
                .filter(Boolean).map((x: string) => x.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1'));   // markdown links -> their text
              return (<Fragment key={i}>
                <tr style={{ verticalAlign: 'top' }}><td style={{ whiteSpace: 'nowrap' }}>{t.date}</td><td>{long ? '—' : t.status}</td><td>{fmt(t.power_mw)}</td><td>{fmt(t.h100e)}</td><td>{fmt(t.capex_usd_bn, 1)}</td><td>{fmt(t.water_mgd, 2)}</td></tr>
                {extra.map((x, k) => <tr key={k}><td colSpan={6} style={{ color: '#9aa4b2', paddingBottom: 4 }}>{x}</td></tr>)}
              </Fragment>); })}
            </tbody>
          </table>
        </>)}
        {s.source === 'epoch' && <Surroundings s={s} />}
        {s.sources?.length > 0 && (<>
          <h3 style={{ fontSize: 13, fontWeight: 600, margin: '14px 0 6px' }}>Sources</h3>
          <ul style={{ fontSize: 12, paddingLeft: 16, listStyle: 'disc' }}>
            {s.sources.map((x: any, i: number) => (/^https?:\/\//.test(x.url) &&
              <li key={i}><a href={x.url} target="_blank" rel="noopener noreferrer nofollow" style={{ color: '#4fb3ff' }}>{x.title}</a></li>))}
            {s.calc_sheet && /^https?:\/\//.test(s.calc_sheet) && <li><a href={s.calc_sheet} target="_blank" rel="noopener noreferrer nofollow" style={{ color: '#4fb3ff' }}>Epoch calculations sheet</a></li>}
          </ul>
        </>)}
        {s.tags && Object.keys(s.tags).length > 0 && (<>
          <h3 style={{ fontSize: 13, fontWeight: 600, margin: '14px 0 6px' }}>Source tags</h3>
          <div style={{ fontSize: 11, fontFamily: 'monospace', color: '#c3c9d4' }}>
            {Object.entries(s.tags).map(([k, v]) => <div key={k}>{k} = {String(v)}</div>)}
          </div>
        </>)}
      </>)}
      {s && big != null && (
        <div onClick={() => setBig(null)} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.85)', zIndex: 20,
                                                   display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
          <div onClick={(e) => e.stopPropagation()}>
            <Mosaic lat={s.lat} lon={s.lon} url={big === 'esri' ? ESRI : S2(big)} z={big === 'esri' ? 17 : 15}
                    size={Math.min(640, typeof window !== 'undefined' ? window.innerWidth - 32 : 640)} span={big === 'esri' ? 2048 : 512} />
            <div style={{ display: 'flex', gap: 8, justifyContent: 'center', marginTop: 8, flexWrap: 'wrap' }}>
              {YEARS.map((y) => <button key={y} onClick={() => setBig(y)} style={{ padding: '2px 8px', borderRadius: 4,
                background: big === y ? '#f5b83d' : '#262b36', color: big === y ? '#000' : '#e6e9ef' }}>{y}</button>)}
              <button onClick={() => setBig('esri')} style={{ padding: '2px 8px', borderRadius: 4,
                background: big === 'esri' ? '#f5b83d' : '#262b36', color: big === 'esri' ? '#000' : '#e6e9ef' }}>Now (hi-res)</button>
            </div>
          </div>
        </div>)}
    </aside>
  );
}

export default function AtlasPage() {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<any>(null);
  const [features, setFeatures] = useState<Feature[]>([]);
  const [on, setOn] = useState<Record<string, boolean>>({ epoch: true, osm: true, peeringdb: false });
  const [sel, setSel] = useState<string | null>(null);
  const [q, setQ] = useState('');
  const [satellite, setSatellite] = useState(false);
  const [status, setStatus] = useState<any>(null);

  // data
  useEffect(() => {
    const load = () => {
      fetch(E('/datacenters')).then((r) => r.json()).then((g) => setFeatures(g.features || [])).catch(() => {});
      fetch(E('/datacenters/status')).then((r) => r.json()).then(setStatus).catch(() => {});
    };
    load();
    const iv = setInterval(load, 20000);   // campuses and OSM regions fill in while the engine fetches them
    return () => clearInterval(iv);
  }, []);

  // map
  useEffect(() => {
    let dead = false;
    (async () => {
      const maplibregl = (await import('maplibre-gl')).default;
      if (dead || !el.current) return;
      const m = new maplibregl.Map({
        container: el.current,
        style: DARK_STYLE,
        center: [-40, 30], zoom: 1.6, attributionControl: { compact: true },
        // Carto serves its basemap only through Osiris's same-origin tile proxy.
        transformRequest: (url: string) => url.includes('cartocdn.com')
          ? { url: `${window.location.origin}/api/proxy-tiles?url=${encodeURIComponent(url)}` } : { url },
      });
      m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
      m.on('load', () => {
        const first = m.getStyle().layers.find((l: any) => l.type === 'symbol')?.id;   // keep labels above imagery
        m.addSource('sat', { type: 'raster', tiles: [ESRI], tileSize: 256, attribution: 'Esri, Maxar, Earthstar Geographics' });
        m.addLayer({ id: 'sat', type: 'raster', source: 'sat', layout: { visibility: 'none' } }, first);
        m.addSource('dc', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
        m.addLayer({ id: 'peeringdb', type: 'circle', source: 'dc', filter: ['==', ['get', 'source'], 'peeringdb'],
          paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 2, 1.5, 10, 4], 'circle-color': '#9b8cff', 'circle-opacity': 0.7 } });
        m.addLayer({ id: 'osm', type: 'circle', source: 'dc', filter: ['==', ['get', 'source'], 'osm'],
          paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 2, 1.8, 10, 5], 'circle-color': '#4fb3ff', 'circle-opacity': 0.8 } });
        m.addLayer({ id: 'epoch', type: 'circle', source: 'dc', filter: ['==', ['get', 'source'], 'epoch'],
          paint: {
            'circle-radius': ['interpolate', ['linear'], ['sqrt', ['coalesce', ['get', 'power_mw'], 20]], 0, 4, 45, 18],
            'circle-color': ['match', ['get', 'status'], 'operational', '#3ddc84', 'under construction', '#f5b83d', 'planned', '#ff7a59', '#9aa4b2'],
            'circle-opacity': 0.85, 'circle-stroke-color': '#000', 'circle-stroke-width': 1,
          } });
        for (const id of ['epoch', 'osm', 'peeringdb']) {
          m.on('click', id, (e: any) => { e.preventDefault(); setSel(e.features[0].properties.id); });
          m.on('mouseenter', id, () => (m.getCanvas().style.cursor = 'pointer'));
          m.on('mouseleave', id, () => (m.getCanvas().style.cursor = ''));
        }
        const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
        m.on('mousemove', 'epoch', (e: any) => {
          const p = e.features[0].properties;
          const div = document.createElement('div');
          div.style.color = '#111'; div.style.fontSize = '12px';
          div.textContent = `${p.name} — ${p.operator || ''} ${p.power_mw ? `(${Math.round(p.power_mw)} MW)` : ''}`;
          popup.setLngLat(e.lngLat).setDOMContent(div).addTo(m);
        });
        m.on('mouseleave', 'epoch', () => popup.remove());
        map.current = m;
        setFeatures((f) => [...f]);   // trigger the data effect now that the source exists
      });
    })();
    return () => { dead = true; map.current?.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    const src = map.current?.getSource('dc');
    if (src) src.setData({ type: 'FeatureCollection', features });
  }, [features]);
  useEffect(() => {
    const m = map.current; if (!m) return;
    for (const k of ['epoch', 'osm', 'peeringdb']) if (m.getLayer(k)) m.setLayoutProperty(k, 'visibility', on[k] ? 'visible' : 'none');
  }, [on, features]);
  useEffect(() => {
    const m = map.current; if (!m?.getLayer('sat')) return;
    m.setLayoutProperty('sat', 'visibility', satellite ? 'visible' : 'none');
  }, [satellite]);

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const f of features) c[f.properties.source] = (c[f.properties.source] || 0) + 1;
    return c;
  }, [features]);
  const matches = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (s.length < 2) return [];
    return features.filter((f) => on[f.properties.source] &&
      `${f.properties.name} ${f.properties.operator || ''} ${f.properties.country || ''}`.toLowerCase().includes(s))
      .sort((a, b) => (a.properties.source === 'epoch' ? -1 : 0) - (b.properties.source === 'epoch' ? -1 : 0))
      .slice(0, 10);
  }, [q, features, on]);
  const fly = (f: Feature) => {
    map.current?.flyTo({ center: f.geometry.coordinates, zoom: 13 });
    setSel(f.properties.id); setQ('');
  };

  return (
    <main style={{ position: 'fixed', inset: 0, background: '#0b0d12', color: '#e6e9ef', fontFamily: 'system-ui, sans-serif' }}>
      <div ref={el} style={{ position: 'absolute', inset: 0 }} />
      <div style={{ position: 'absolute', top: 12, left: 12, width: 300, maxWidth: 'calc(100% - 24px)', zIndex: 5,
                    background: 'rgba(12,14,20,0.92)', border: '1px solid #262b36', borderRadius: 8, padding: 12 }}>
        <div style={{ fontWeight: 700, letterSpacing: 1 }}>COMPUTE ATLAS</div>
        <div style={{ fontSize: 11, color: '#9aa4b2', marginBottom: 8 }}>Known data centers, and how they grow</div>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, operator, country"
          style={{ width: '100%', padding: '6px 8px', borderRadius: 6, background: '#151924', border: '1px solid #262b36', fontSize: 13 }} />
        {matches.length > 0 && (
          <div style={{ marginTop: 4, maxHeight: 240, overflowY: 'auto' }}>
            {matches.map((f) => (
              <button key={f.properties.id} onClick={() => fly(f)} style={{ display: 'block', width: '100%', textAlign: 'left', fontSize: 12, padding: '4px 2px' }}>
                <span style={{ color: SOURCES.find((s) => s.key === f.properties.source)?.color }}>●</span> {f.properties.name}
                <span style={{ color: '#9aa4b2' }}> · {f.properties.operator || f.properties.country || ''}</span>
              </button>))}
          </div>)}
        <div style={{ marginTop: 10 }}>
          {SOURCES.map((s) => (
            <label key={s.key} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, padding: '2px 0' }}>
              <input type="checkbox" checked={on[s.key]} onChange={() => setOn({ ...on, [s.key]: !on[s.key] })} />
              <span style={{ color: s.color }}>●</span> {s.label}
              <span style={{ marginLeft: 'auto', color: '#9aa4b2' }}>{(counts[s.key] || 0).toLocaleString()}</span>
            </label>))}
          <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, padding: '6px 0 0' }}>
            <input type="checkbox" checked={satellite} onChange={() => setSatellite(!satellite)} /> Satellite basemap
          </label>
        </div>
        <div style={{ fontSize: 11, color: '#9aa4b2', marginTop: 8 }}>
          AI campus color: <span style={{ color: STATUS_COLOR.operational }}>operational</span> ·{' '}
          <span style={{ color: STATUS_COLOR['under construction'] }}>building</span> ·{' '}
          <span style={{ color: STATUS_COLOR.planned }}>planned</span>; size = power
        </div>
        {status?.osm_regions_missing?.length > 0 && (
          <div style={{ fontSize: 11, color: '#9aa4b2', marginTop: 6 }}>
            OpenStreetMap: {status.osm_regions_cached.length} of {status.osm_regions_cached.length + status.osm_regions_missing.length} regions
            loaded{status.refreshing ? ', fetching more…' : ''}
          </div>)}
        <div style={{ fontSize: 10, color: '#6b7280', marginTop: 8 }}>
          Data: Epoch AI “AI data centers” (CC-BY 4.0) · © OpenStreetMap contributors (ODbL) · PeeringDB · WRI Aqueduct 4.0 (CC-BY 4.0) · EPA ECHO · NASA HAQAST / Copernicus Sentinel-5P
        </div>
      </div>
      {sel && <Dossier id={sel} onClose={() => setSel(null)} />}
    </main>
  );
}
