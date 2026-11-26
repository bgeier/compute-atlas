"""What surrounds each Epoch AI campus: water stress, air permits, and the NO2 trend from orbit.

  water  WRI Aqueduct 4.0 (CC-BY 4.0): baseline water stress, depletion and drought risk of the
         river basin, looked up through Resource Watch's public Carto SQL API. Worldwide, keyless.
  air    EPA ECHO: air-permitted facilities within AIR_RADIUS_MI of each US campus, flagging data
         centers and power plants (on-site turbines are often permitted under the campus's name).
         Keyless.
  no2    NASA HAQAST oversampled TROPOMI tropospheric NO2, annual, continental US at 0.01°
         (~1 km), read through NASA's cloud OPeNDAP. Needs a free Earthdata token in
         EARTHDATA_TOKEN. For each year: mean NO2 within ~3 km of the campus, the mean of a
         15–30 km ring around it, and the excess of one over the other, so regional trends cancel.

Results are cached in runs/datacenters/surroundings/ and merged into each campus's dossier.
Everything these services return is untrusted data.
"""
from __future__ import annotations

import asyncio
import logging
import math
import os
import re
import time
import xml.etree.ElementTree as ET

import httpx

from . import datacenters as dc

log = logging.getLogger("atlas.surroundings")

CARTO = "https://wri-rw.carto.com/api/v2/sql"
ECHO = "https://echodata.epa.gov/echo/air_rest_services"
CMR = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
NO2_COLLECTION = "C2839237129-GES_DISC"     # HAQ_TROPOMI_NO2_CONUS_A_L3 v2.4 (annual, 0.01°)
CONUS = (24.5, -124.75, 49.49, -66.76)      # the product's extent (S, W, N, E)
AIR_RADIUS_MI = 3
NO2_INNER_KM, NO2_RING_KM = (0, 3), (15, 30)
WEEK = 7 * 86400


def _key(s: dict) -> str:
    """Refetch a campus's context when its point moves by more than ~100 m."""
    return f'{s["lat"]:.3f},{s["lon"]:.3f}'


def _campuses() -> list[dict]:
    return [s for s in (dc.get(i) for i in dc.ids("epoch")) if s and s.get("lat") is not None]


def _km(lat1, lon1, lat2, lon2) -> float:
    p = math.radians
    a = (math.sin(p(lat2 - lat1) / 2) ** 2
         + math.cos(p(lat1)) * math.cos(p(lat2)) * math.sin(p(lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(a))


def _label(v):
    return None if v in (None, "", "-9999", -9999) else v


# ── water: WRI Aqueduct 4.0 ───────────────────────────────────────────────────

async def _water(c: httpx.AsyncClient) -> None:
    cache = dc._read("surroundings/water.json", {})
    todo = [s for s in _campuses() if cache.get(s["id"], {}).get("key") != _key(s)]
    for s in todo:
        lon, lat = float(s["lon"]), float(s["lat"])
        q = ("SELECT w.pfaf_id, w.bws_raw, w.bws_label, w.bwd_label, w.drr_label "
             "FROM wat_050_aqueduct_baseline_water_stress b "
             "JOIN water_risk_indicators_annual w ON w.pfaf_id = b.pfaf_id "
             f"WHERE ST_Intersects(b.the_geom, ST_SetSRID(ST_Point({lon:.6f}, {lat:.6f}), 4326)) LIMIT 1")
        try:
            r = await c.get(CARTO, params={"q": q})
            rows = r.json().get("rows") if r.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            rows = None
        if rows is None:
            continue                      # try again next refresh
        row = rows[0] if rows else {}
        cache[s["id"]] = {"key": _key(s), "basin": row.get("pfaf_id"),
                          "stress": _label(row.get("bws_label")),
                          "stress_ratio": row.get("bws_raw") if (row.get("bws_raw") or -1) >= 0 else None,
                          "depletion": _label(row.get("bwd_label")),
                          "drought_risk": _label(row.get("drr_label"))}
        dc._write("surroundings/water.json", cache)
        await asyncio.sleep(0.3)
    if todo:
        log.info("water: looked up %d campuses", len(todo))


# Every site on the map (OSM and PeeringDB too), for the water filter: baseline water stress and
# Aqueduct's overall water risk, both 0 (low) to 4 (extremely high), -1 arid and low water use.
# Looked up per ~1 km cell, 400 cells per query.
WATER_BATCH = 400


def cell(lat: float, lon: float) -> str:
    return f"{lat:.2f},{lon:.2f}"


async def _water_cells(c: httpx.AsyncClient) -> None:
    cells: dict = dc._read("surroundings/water_cells.json", {})
    todo = sorted({cell(s["lat"], s["lon"]) for s in dc.all_sites() if s.get("lat") is not None} - set(cells))
    for i in range(0, len(todo), WATER_BATCH):
        batch = todo[i:i + WATER_BATCH]
        pts = []
        for k, key in enumerate(batch):
            lat, lon = (float(x) for x in key.split(","))
            pts.append(f"({k},ST_SetSRID(ST_Point({lon:.2f},{lat:.2f}),4326))")
        q = (f"WITH p(i, g) AS (VALUES {','.join(pts)}) "
             "SELECT p.i, w.bws_cat, w.w_awr_def_tot_cat FROM p "
             "JOIN wat_050_aqueduct_baseline_water_stress b ON ST_Intersects(b.the_geom, p.g) "
             "JOIN LATERAL (SELECT bws_cat, w_awr_def_tot_cat FROM water_risk_indicators_annual w "
             "WHERE w.pfaf_id = b.pfaf_id LIMIT 1) w ON true")
        try:
            r = await c.post(CARTO, data={"q": q})
            rows = r.raise_for_status().json().get("rows")
        except (httpx.HTTPError, ValueError) as e:
            log.warning("water cells batch failed: %s", e)
            break                              # try the rest next refresh
        got = {row["i"]: row for row in rows or []}
        for k, key in enumerate(batch):        # a cell with no basin (offshore) is stored as unknown
            row = got.get(k, {})
            cat = lambda v: int(v) if isinstance(v, (int, float)) and v >= -1 else None  # noqa: E731
            cells[key] = [cat(row.get("bws_cat")), cat(row.get("w_awr_def_tot_cat"))]
        dc._write("surroundings/water_cells.json", cells)
        log.info("water cells: %d/%d", min(i + WATER_BATCH, len(todo)), len(todo))
        await asyncio.sleep(1)


def water_of(lat: float, lon: float, _cells: dict | None = None) -> list:
    cells = _cells if _cells is not None else dc._read("surroundings/water_cells.json", {})
    return cells.get(cell(lat, lon), [None, None])


# ── air: EPA ECHO air permits ─────────────────────────────────────────────────

def _flag(f: dict) -> str | None:
    naics, sic = f.get("AIRNAICS") or "", f.get("FacSICCodes") or ""
    name = (f.get("AIRName") or "").upper()
    if "518210" in naics or "7374" in sic or "DATA CENTER" in name or "DATACENTER" in name:
        return "data center"
    if re.search(r"\b2211\d\d\b", naics) or "4911" in sic:
        return "power plant"
    return None


def _rank(f: dict):
    """Data centers first, then power plants, then the rest; nearest first within each."""
    return ({"data center": 0, "power plant": 1}.get(f.get("flag"), 2), f.get("km") or 0)


async def _echo(c: httpx.AsyncClient, **params) -> list[dict]:
    r = await c.get(f"{ECHO}.get_facilities", params={"output": "JSON", **params})
    res = r.raise_for_status().json()["Results"]
    facs, qid, page = [], res.get("QueryID"), 1
    while qid and int(res.get("QueryRows") or 0) > len(facs) and page <= 5:
        pr = await c.get(f"{ECHO}.get_qid", params={"output": "JSON", "qid": qid, "pageno": page})
        got = pr.raise_for_status().json()["Results"].get("Facilities") or []
        if not got:
            break
        facs += got
        page += 1
    return facs


async def _air(c: httpx.AsyncClient) -> None:
    cache = dc._read("surroundings/air.json", {})
    now = time.time()
    todo = [s for s in _campuses() if s.get("country") == "United States"
            and (cache.get(s["id"], {}).get("key") != _key(s)
                 or now - cache.get(s["id"], {}).get("fetched_at", 0) > WEEK)]
    if not todo:
        return
    # ECHO's radius search misses some facilities (xAI's Colossus permit, for one), so also pull
    # every data center (NAICS 518210) and fossil power plant (221112) permit in the US once.
    national: list[dict] = []
    for naics in ("518210", "221112"):
        try:
            national += await _echo(c, p_ncs=naics)
        except (httpx.HTTPError, ValueError, KeyError) as e:
            log.warning("ECHO national list %s failed: %s", naics, e)
    radius_km = AIR_RADIUS_MI * 1.609
    for s in todo:
        try:
            facs = await _echo(c, p_lat=f'{s["lat"]:.5f}', p_long=f'{s["lon"]:.5f}', p_radius=AIR_RADIUS_MI)
        except (httpx.HTTPError, ValueError, KeyError) as e:
            log.warning("air permits for %s failed: %s", s["id"], e)
            continue
        out, seen = [], set()
        for f in facs + national:
            try:
                d = _km(s["lat"], s["lon"], float(f["FacLat"]), float(f["FacLong"]))
            except (KeyError, TypeError, ValueError):
                continue
            ident = (f.get("RegistryID"), f.get("AIRName"))
            if d > radius_km + 0.5 or ident in seen:
                continue
            seen.add(ident)
            flag = _flag(f)
            closed = "closed" in (f.get("AIRStatus") or "").lower()
            if closed and not flag:
                continue
            out.append({"name": f.get("AIRName"), "street": f.get("AIRStreet"), "city": f.get("AIRCity"),
                        "km": round(d, 1), "flag": flag, "status": f.get("AIRStatus"),
                        "class": f.get("AIRUniverse"), "programs": f.get("AIRPrograms"),
                        "compliance": f.get("AIRComplStatus"), "registry_id": f.get("RegistryID")})
        out.sort(key=_rank)
        cache[s["id"]] = {"key": _key(s), "fetched_at": time.time(), "radius_mi": AIR_RADIUS_MI,
                          "total": len(out), "facilities": out[:30]}
        dc._write("surroundings/air.json", cache)
        await asyncio.sleep(1)
    if todo:
        log.info("air permits: looked up %d US campuses", len(todo))


# ── no2: NASA HAQAST TROPOMI, annual ──────────────────────────────────────────

def _token() -> str:
    return os.environ.get("EARTHDATA_TOKEN", "").strip()


def _ascii_values(text: str) -> list[float]:
    """Values from an OPeNDAP DAP2 .ascii response; the first field of each row is a label."""
    vals = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            continue
        for p in parts[1:]:
            try:
                vals.append(float(p))
            except ValueError:
                pass
    return vals


async def _granules(c: httpx.AsyncClient) -> list[dict]:
    r = await c.get(CMR, params={"collection_concept_id": NO2_COLLECTION, "page_size": 50,
                                 "sort_key": "start_date"})
    out = []
    for it in r.raise_for_status().json().get("items", []):
        u = it["umm"]
        start = (u.get("TemporalExtent", {}).get("RangeDateTime", {}) or {}).get("BeginningDateTime", "")
        dap = next((x["URL"] for x in u.get("RelatedUrls", []) if "opendap" in x["URL"].lower()), None)
        if start and dap:
            out.append({"year": int(start[:4]), "url": dap})
    return out


async def _layout(c: httpx.AsyncClient, url: str) -> dict:
    """Find the NO2 variable and the lat/lon grid from the granule's DMR."""
    r = await c.get(url + ".dmr.xml")
    root = ET.fromstring(r.raise_for_status().text)
    ns = lambda tag: tag.split("}")[-1]                       # noqa: E731
    vars_ = {}
    for el in root.iter():
        if ns(el.tag) in ("Float32", "Float64", "Int16", "Int32") and el.get("name"):
            dims = [d.get("name", "").lstrip("/") for d in el if ns(d.tag) == "Dim"]
            attrs = {a.get("name"): (a.findtext("{*}Value") or "") for a in el if ns(a.tag) == "Attribute"}
            vars_[el.get("name")] = {"dims": dims, "attrs": attrs}
    lat = next((n for n in vars_ if n.lower() in ("lat", "latitude")), None)
    lon = next((n for n in vars_ if n.lower() in ("lon", "longitude")), None)
    no2 = next((n for n, v in vars_.items() if "no2" in n.lower() and len(v["dims"]) >= 2), None)
    if not (lat and lon and no2):
        raise ValueError(f"unexpected layout: {sorted(vars_)[:20]}")
    lats = _ascii_values((await c.get(f"{url}.ascii?{lat}")).raise_for_status().text)
    lons = _ascii_values((await c.get(f"{url}.ascii?{lon}")).raise_for_status().text)
    if len(lats) < 10 or len(lons) < 10:
        raise ValueError("could not read the lat/lon grid")
    v = vars_[no2]
    return {"var": no2, "dims": v["dims"], "units": v["attrs"].get("units"),
            "fill": v["attrs"].get("_FillValue"), "lat0": lats[0], "dlat": lats[1] - lats[0],
            "nlat": len(lats), "lon0": lons[0], "dlon": lons[1] - lons[0], "nlon": len(lons)}


async def _no2_window(c: httpx.AsyncClient, url: str, lay: dict, lat: float, lon: float) -> dict | None:
    half_lat = math.ceil(NO2_RING_KM[1] / 111 / abs(lay["dlat"]))
    half_lon = math.ceil(NO2_RING_KM[1] / (111 * math.cos(math.radians(lat))) / abs(lay["dlon"]))
    i0 = round((lat - lay["lat0"]) / lay["dlat"])
    j0 = round((lon - lay["lon0"]) / lay["dlon"])
    ia, ib = max(0, i0 - half_lat), min(lay["nlat"] - 1, i0 + half_lat)
    ja, jb = max(0, j0 - half_lon), min(lay["nlon"] - 1, j0 + half_lon)
    # DAP4 CSV (the DAP2 .ascii form adds a longitude row); brackets must be percent-encoded.
    sel = "".join("[0:0]" for _ in lay["dims"][:-2]) + f"[{ia}:{ib}][{ja}:{jb}]"
    sel = sel.replace("[", "%5B").replace("]", "%5D")
    vals = _ascii_values((await c.get(f'{url}.dap.csv?dap4.ce=/{lay["var"]}{sel}')).raise_for_status().text)
    ncol = jb - ja + 1
    if len(vals) != (ib - ia + 1) * ncol:
        raise ValueError(f"expected {(ib - ia + 1) * ncol} values, got {len(vals)}")
    try:
        fill = float(lay["fill"]) if lay.get("fill") else None
    except ValueError:
        fill = None
    inner, ring = [], []
    for k, v in enumerate(vals):
        if v != v or (fill is not None and v == fill) or abs(v) > 1e25 or v < -1e14:
            continue
        i, j = ia + k // ncol, ja + k % ncol
        d = _km(lat, lon, lay["lat0"] + i * lay["dlat"], lay["lon0"] + j * lay["dlon"])
        if NO2_INNER_KM[0] <= d <= NO2_INNER_KM[1]:
            inner.append(v)
        elif NO2_RING_KM[0] <= d <= NO2_RING_KM[1]:
            ring.append(v)
    if not inner or not ring:
        return None
    a, b = sum(inner) / len(inner), sum(ring) / len(ring)
    return {"site": a, "background": b, "excess_pct": round(100 * (a - b) / b, 1) if b else None}


async def _no2(c: httpx.AsyncClient) -> None:
    cache = dc._read("surroundings/no2.json", {"meta": {}, "sites": {}})
    s0, w0, n0, e0 = CONUS
    sites = [s for s in _campuses() if s0 <= s["lat"] <= n0 and w0 <= s["lon"] <= e0]
    granules = await _granules(c)
    if not granules:
        raise ValueError("no NO2 granules listed in CMR")
    lay = None
    for g in granules:
        for s in sites:
            rec = cache["sites"].setdefault(s["id"], {"key": _key(s), "years": {}})
            if rec.get("key") != _key(s):
                rec.update(key=_key(s), years={})
            if str(g["year"]) in rec["years"]:
                continue
            if lay is None:
                try:
                    lay = await _layout(c, granules[-1]["url"])
                except (httpx.HTTPError, ValueError, ET.ParseError) as e:
                    denied = isinstance(e, httpx.HTTPStatusError) and e.response.status_code in (401, 403)
                    cache["meta"] = {"configured": True, "error": (
                        "NASA refused access. In your Earthdata profile (urs.earthdata.nasa.gov), approve the "
                        "“NASA GESDISC DATA ARCHIVE” application and accept its EULA, then restart the app."
                        if denied else f"could not read the NO2 product ({e})"[:300])}
                    dc._write("surroundings/no2.json", cache)
                    raise
                cache["meta"] = {"configured": True, "units": lay["units"], "variable": lay["var"]}
            try:
                rec["years"][str(g["year"])] = await _no2_window(c, g["url"], lay, s["lat"], s["lon"])
            except (httpx.HTTPError, ValueError) as e:
                if isinstance(e, httpx.HTTPStatusError) and e.response.status_code in (401, 403):
                    cache["meta"] = {"configured": True, "error": "Earthdata rejected the token"}
                    dc._write("surroundings/no2.json", cache)
                    raise
                log.warning("no2 %s %s: %s", s["id"], g["year"], e)
                continue
            dc._write("surroundings/no2.json", cache)
            await asyncio.sleep(0.5)
    cache["meta"]["error"] = None
    dc._write("surroundings/no2.json", cache)


# ── entry points ──────────────────────────────────────────────────────────────

async def refresh() -> None:
    async with httpx.AsyncClient(timeout=90, headers={"User-Agent": dc.UA}, follow_redirects=True,
                                 verify=dc.HTTPX_VERIFY) as c:
        for name, step in (("water", _water), ("water cells", _water_cells), ("air", _air)):
            try:
                await step(c)
            except Exception as e:  # noqa: BLE001 — keep the last cache
                log.warning("%s refresh failed (%s: %s)", name, type(e).__name__, e)
    tok = _token()
    if tok:
        async with httpx.AsyncClient(timeout=120, follow_redirects=True, verify=dc.HTTPX_VERIFY,
                                     headers={"User-Agent": dc.UA, "Authorization": f"Bearer {tok}"}) as c:
            try:
                await _no2(c)
            except Exception as e:  # noqa: BLE001
                log.warning("no2 refresh failed (%s: %s)", type(e).__name__, e)
    else:
        no2 = dc._read("surroundings/no2.json", {"meta": {}, "sites": {}})
        no2["meta"] = {"configured": False}
        dc._write("surroundings/no2.json", no2)


def _air_view(rec: dict | None) -> dict | None:
    if not rec:
        return None
    return {**{k: v for k, v in rec.items() if k != "key"},
            "facilities": sorted(rec.get("facilities") or [], key=_rank)}


def for_site(site_id: str) -> dict:
    no2 = dc._read("surroundings/no2.json", {"meta": {}, "sites": {}})
    rec = no2["sites"].get(site_id, {})
    years = sorted(((int(y), v) for y, v in rec.get("years", {}).items() if v), key=lambda x: x[0])
    return {
        "water": {k: v for k, v in dc._read("surroundings/water.json", {}).get(site_id, {}).items() if k != "key"} or None,
        "air": _air_view(dc._read("surroundings/air.json", {}).get(site_id)),
        "no2": {**{k: v for k, v in no2.get("meta", {}).items()},
                "years": [{"year": y, **v} for y, v in years]},
    }
