"""Power plants around each US AI campus, from EIA-860M (monthly generator inventory, keyless).

EIA publishes every US generator of 1 MW or more each month, operating and planned, with plant
coordinates. We keep plants (generators summed per plant and status), then for each US campus
report what generates within 10 and 50 km, by fuel, and what is planned.

Plants within 3 km are "adjacent". Being next door says nothing about who buys the power: most
adjacent plants predate the campus and sell into the regional grid. A plant is "possibly built for
the campus" only when it is named for the campus's companies, or it is adjacent and some of its
capacity came (or is planned to come) online from the year before construction started. Even then
it's a timing and location match, not proof of a contract.
"""
from __future__ import annotations

import logging
import math
import re
import time

import httpx

from . import datacenters as dc
from . import xlsx

log = logging.getLogger("atlas.power")
PAGE = "https://www.eia.gov/electricity/data/eia860m/"
MONTH = 30 * 86400
NEAR_KM, AREA_KM, ADJACENT_KM = 10, 50, 3
MIN_MW = 1.0

# EIA energy source codes -> fuel groups shown on the map.
FUEL = {"NG": "gas", "OG": "gas", "BFG": "gas", "PG": "gas", "SGC": "gas",
        "SUN": "solar", "WND": "wind", "NUC": "nuclear", "WAT": "hydro",
        "BIT": "coal", "SUB": "coal", "LIG": "coal", "RC": "coal", "ANT": "coal", "WC": "coal", "SGP": "coal",
        "MWH": "battery", "DFO": "oil", "RFO": "oil", "JF": "oil", "KER": "oil", "WO": "oil", "PC": "oil",
        "GEO": "geothermal", "WDS": "biomass", "WDL": "biomass", "BLQ": "biomass", "OBG": "biomass",
        "OBS": "biomass", "OBL": "biomass", "LFG": "biomass", "MSW": "biomass", "AB": "biomass"}


def _num(s) -> float | None:
    try:
        return float(str(s).strip())
    except (TypeError, ValueError):
        return None


def _table(data: bytes, sheet: str) -> list[dict]:
    head, out = None, []
    for r in xlsx.rows(data, sheet):
        if head is None:
            if "Plant ID" in r and "Latitude" in r:
                head = r
            continue
        if not any(x.strip() for x in r):
            continue
        out.append(dict(zip(head, r)))
    return out


async def _download(c: httpx.AsyncClient) -> tuple[bytes, str]:
    """The newest generator file that is really a spreadsheet (EIA lists some months before they exist)."""
    page = (await c.get(PAGE)).raise_for_status().text
    for href in re.findall(r'href="([^"]*_generator\d{4}\.xlsx)"', page):
        r = await c.get(httpx.URL(PAGE).join(href))
        if r.status_code == 200 and r.content[:2] == b"PK":
            return r.content, href.rsplit("/", 1)[-1]
    raise ValueError("no EIA-860M generator spreadsheet found on the page")


def _plants(data: bytes) -> dict:
    plants: dict[str, dict] = {}
    for sheet, status in (("Operating", "operating"), ("Planned", "planned")):
        for g in _table(data, sheet):
            mw, lat, lon = _num(g.get("Nameplate Capacity (MW)")), _num(g.get("Latitude")), _num(g.get("Longitude"))
            if mw is None or lat is None or lon is None:
                continue
            p = plants.setdefault(g["Plant ID"], {"id": g["Plant ID"], "name": g.get("Plant Name"),
                                                  "operator": g.get("Entity Name"), "state": g.get("Plant State"),
                                                  "lat": round(lat, 5), "lon": round(lon, 5),
                                                  "operating_mw": 0.0, "planned_mw": 0.0, "fuels": {}, "planned": [],
                                                  "years": []})
            fuel = FUEL.get((g.get("Energy Source Code") or "").strip(), "other")
            if status == "operating":
                p["operating_mw"] += mw
                p["fuels"][fuel] = p["fuels"].get(fuel, 0) + mw
                y = _num(g.get("Operating Year"))
                if y:
                    p["years"].append([int(y), round(mw, 1)])
            else:
                p["planned_mw"] += mw
                p["planned"].append({"mw": mw, "fuel": fuel, "tech": g.get("Technology"),
                                     "year": g.get("Planned Operation Year"), "status": g.get("Status")})
    for p in plants.values():
        p["operating_mw"], p["planned_mw"] = round(p["operating_mw"], 1), round(p["planned_mw"], 1)
        mix = p["fuels"] or {x["fuel"]: x["mw"] for x in p["planned"]}
        p["fuel"] = max(mix, key=mix.get) if mix else "other"
        ys = [y for y, _ in p["years"]]
        p["first_year"], p["last_year"] = (min(ys), max(ys)) if ys else (None, None)
    return {k: v for k, v in plants.items() if v["operating_mw"] + v["planned_mw"] >= MIN_MW}


async def refresh() -> None:
    cache = dc._read("power/plants.json", {})
    if cache and time.time() - cache.get("fetched_at", 0) < MONTH:
        return
    async with httpx.AsyncClient(timeout=180, follow_redirects=True, verify=dc.HTTPX_VERIFY,
                                 headers={"User-Agent": dc.UA}) as c:
        data, name = await _download(c)
    plants = _plants(data)
    dc._write("power/plants.json", {"fetched_at": time.time(), "file": name, "plants": plants})
    log.info("power: %d plants from %s", len(plants), name)


def _km(a, b) -> float:
    p = math.pi / 180
    x = (b["lon"] - a["lon"]) * p * math.cos((a["lat"] + b["lat"]) / 2 * p)
    return 6371 * math.hypot(x, (b["lat"] - a["lat"]) * p)


def for_site(s: dict) -> dict | None:
    """Generation within 10 and 50 km of a US campus, by fuel, plus planned additions."""
    if s.get("country") != "United States" or s.get("lat") is None:
        return None
    cache = dc._read("power/plants.json", {})
    if not cache.get("plants"):
        return {"configured": False}
    from .dedup import _campus_tokens, _tokens
    ctok = _campus_tokens(s)
    dates = [t["date"] for t in s.get("timeline") or [] if t.get("date")]
    start = int(min(dates)[:4]) if dates else None       # first dated entry, usually land clearing
    near = []
    for p in cache["plants"].values():
        if abs(p["lat"] - s["lat"]) > 0.5 or abs(p["lon"] - s["lon"]) > 0.7:
            continue
        d = _km(s, p)
        if d <= AREA_KM:
            named = bool(ctok & _tokens(p["name"], p["operator"]))
            adjacent = d <= ADJACENT_KM
            new_mw = round(sum(mw for y, mw in p.get("years") or [] if start and y >= start - 1), 1)
            reason = ("named for the campus's companies" if named
                      else f"{new_mw:,.0f} MW online since {start - 1}" if adjacent and start and new_mw
                      else "planned capacity next to the campus" if adjacent and p["planned_mw"] else None)
            near.append({**{k: p[k] for k in ("id", "name", "operator", "operating_mw", "planned_mw", "fuel", "planned")},
                         "first_year": p.get("first_year"), "last_year": p.get("last_year"),
                         "km": round(d, 1), "adjacent": adjacent, "named": named,
                         "dedicated": bool(reason), "reason": reason})
    near.sort(key=lambda p: p["km"])

    def mix(r):
        out: dict[str, float] = {}
        for p in near:
            if p["km"] <= r:
                for f, mw in cache["plants"][p["id"]]["fuels"].items():
                    out[f] = round(out.get(f, 0) + mw, 1)
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))
    planned = sorted(({**x, "plant": p["name"], "km": p["km"]} for p in near for x in p["planned"]),
                     key=lambda x: (x["km"]))
    return {"configured": True, "file": cache.get("file"),
            "within_10km": mix(NEAR_KM), "within_50km": mix(AREA_KM),
            "plants_10km": [p for p in near if p["km"] <= NEAR_KM][:15],
            "campus_start": start,
            "adjacent": [p for p in near if p["adjacent"] or p["dedicated"]],
            "planned": planned[:20], "planned_mw_50km": round(sum(x["mw"] for x in planned), 1)}


def geojson(min_mw: float = 20) -> dict:
    """Plants for the map layer (operating or planned capacity of at least min_mw)."""
    cache = dc._read("power/plants.json", {})
    feats = []
    for p in (cache.get("plants") or {}).values():
        mw = p["operating_mw"] + p["planned_mw"]
        if mw < min_mw:
            continue
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                      "properties": {"name": p["name"], "operator": p["operator"], "fuel": p["fuel"],
                                     "operating_mw": p["operating_mw"], "planned_mw": p["planned_mw"],
                                     "planned_only": p["operating_mw"] == 0}})
    return {"type": "FeatureCollection", "features": feats, "file": cache.get("file")}
