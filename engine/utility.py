"""Which utilities serve each US AI campus, and their retail prices, from EIA-861 (annual, keyless).

EIA-861 lists every utility serving each county (Service Territory) and each utility's revenue and
sales by sector and state (Sales to Ultimate Customers). We find the campus's county from its point
with the FCC Census Area API, then list every utility serving that county, ranked by its industrial
sales, with its average commercial and industrial price (revenue / sales, in ¢/kWh) and the state
average for comparison.

County data can't say which of those utilities supplies the campus: a county often has an
investor-owned utility, co-ops and municipal systems side by side. A campus this size usually has
a special contract, so the averages are context, not its rate.

Where customers can choose a supplier (retail choice, as in Ohio or Texas's ERCOT), the utility
reports "bundled" sales for customers on its default service and "delivery only" sales for those
who buy energy from a competitive supplier; a delivery-only price is the wires charge alone.
"""
from __future__ import annotations

import asyncio
import io
import logging
import re
import time
import zipfile

import httpx

from . import datacenters as dc
from . import xlsx

log = logging.getLogger("atlas.utility")
PAGE = "https://www.eia.gov/electricity/data/eia861/"
FCC = "https://geo.fcc.gov/api/census/area"
MONTH = 30 * 86400
CACHE = "utility/territory.json"
SECTORS = ("commercial", "industrial")
NOTE = ("EIA lists every utility serving part of the county; which one supplies the campus isn't known "
        "from county data. Sales and prices are each utility's statewide averages.")


def _num(s) -> float | None:
    try:
        return float(str(s).strip())
    except (TypeError, ValueError):
        return None


def county_key(state: str, county: str) -> str:
    """'IN', 'St. Joseph County' and 'IN', 'St Joseph' -> 'IN|stjoseph'."""
    c = (county or "").lower().replace("saint ", "st ")
    c = re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality)$", "", c.strip())
    return f"{(state or '').upper()}|{re.sub(r'[^a-z]', '', c)}"


def _member(z: zipfile.ZipFile, prefix: str) -> bytes:
    name = next((n for n in z.namelist() if re.fullmatch(prefix + r"_\d{4}\.xlsx", n)), None)
    if name is None:
        raise ValueError(f"no {prefix} file in the EIA-861 zip")
    return z.read(name)


async def _download(c: httpx.AsyncClient, page: str) -> tuple[bytes, str]:
    """The newest annual zip on the page (final data, not an early release) that is really a zip."""
    hrefs = sorted(set(re.findall(r'href="([^"]*f861(\d{4})\.zip)"', page)), key=lambda h: h[1], reverse=True)
    for href, _ in hrefs:
        r = await c.get(httpx.URL(PAGE).join(href))
        if r.status_code == 200 and r.content[:2] == b"PK":
            return r.content, href.rsplit("/", 1)[-1]
    raise ValueError("no EIA-861 zip found on the page")


def _newest(page: str) -> str | None:
    years = [y for _, y in re.findall(r'href="([^"]*f861(\d{4})\.zip)"', page)]
    return f"f861{max(years)}.zip" if years else None


def _sales(data: bytes, sheet: str, utilities: dict, states: dict | None) -> int:
    """Add one Sales_Ult_Cust-shaped sheet (also Delivery_Companies) to utilities and state totals."""
    top, head, year = None, None, None
    for r in xlsx.rows(data, sheet):
        if top is None:
            top = r                                    # sector names over their three columns
            cols = {s: top.index(s.upper()) for s in SECTORS}
            continue
        if head is None:
            if "Utility Number" in r and "Part" in r:
                head = r
            continue
        row = dict(zip(head, r))
        if not re.fullmatch(r"\d{4}", (row.get("Data Year") or "").strip()):
            continue                                   # footnotes
        year = int(row["Data Year"])
        part, state = row.get("Part", "").strip(), row.get("State", "").strip()
        uid = row.get("Utility Number", "").strip()
        for sector in SECTORS:
            i = cols[sector]                           # Revenues (thousand $), Sales (MWh), Customers
            rev, mwh = _num(r[i] if i < len(r) else None), _num(r[i + 1] if i + 1 < len(r) else None)
            if rev is None or mwh is None:
                continue
            if states is not None:                     # EIA: revenue from Parts A-D, sales from A, B and D
                t = states.setdefault(state, {s: {"rev": 0.0, "mwh": 0.0, "competitive_mwh": 0.0} for s in SECTORS})[sector]
                t["rev"] += rev
                if part != "C":
                    t["mwh"] += mwh
                if part in ("B", "D"):
                    t["competitive_mwh"] += mwh
            if uid in ("99999", "88888") or part not in ("A", "C"):
                continue                               # adjustments, withheld, energy-only marketers
            u = utilities.setdefault(f"{uid}|{state}", {"id": uid, "name": row.get("Utility Name"), "state": state,
                                                         "ownership": row.get("Ownership"), "ba": row.get("BA Code"),
                                                         "short_form": False})
            kind = "bundled" if part == "A" else "delivery"
            x = u.setdefault(sector, {}).setdefault(kind, {"rev": 0.0, "mwh": 0.0})
            x["rev"] += rev
            x["mwh"] += mwh
    return year


def _tables(blob: bytes) -> dict:
    z = zipfile.ZipFile(io.BytesIO(blob))
    utilities: dict[str, dict] = {}
    states: dict[str, dict] = {}
    year = _sales(_member(z, "Sales_Ult_Cust"), "States", utilities, states)
    # Texas's ERCOT wires utilities (Oncor, AEP Texas...) file their delivery separately: their
    # energy is already counted under the retailers (Part D), so this skips the state totals.
    try:
        _sales(_member(z, "Delivery_Companies"), "Delivery Companies", utilities, None)
    except (ValueError, KeyError) as e:
        log.warning("utility: no delivery companies (%s)", e)
    head = None
    for r in xlsx.rows(_member(z, "Short_Form"), "861S"):       # small utilities: totals only
        if head is None:
            head = r if "Utility Number" in r else None
            continue
        row = dict(zip(head, r))
        rev, mwh = _num(row.get("Total Revenue (Thousand Dollars)")), _num(row.get("Total Sales (MWh)"))
        key = f"{row.get('Utility Number', '').strip()}|{row.get('State', '').strip()}"
        if key not in utilities and row.get("Utility Number"):
            utilities[key] = {"id": row["Utility Number"].strip(), "name": row.get("Utility Name"),
                              "state": row.get("State"), "ownership": row.get("Ownership"),
                              "ba": row.get("BA Code"), "short_form": True,
                              "total": {"rev": rev, "mwh": mwh} if rev is not None and mwh else None}
    territory: dict[str, list[str]] = {}
    head = None
    for r in xlsx.rows(_member(z, "Service_Territory"), "Counties_States"):
        if head is None:
            head = r if "Utility Number" in r and "County" in r else None
            continue
        row = dict(zip(head, r))
        uid, state = (row.get("Utility Number") or "").strip(), (row.get("State") or "").strip()
        if not uid or not row.get("County"):
            continue
        ids = territory.setdefault(county_key(state, row["County"]), [])
        if uid not in ids:
            ids.append(uid)
        utilities.setdefault(f"{uid}|{state}", {"id": uid, "name": row.get("Utility Name"), "state": state,
                                                "ownership": None, "ba": None,
                                                "short_form": row.get("Short Form") == "Y"})
    for u in utilities.values():
        for s in SECTORS:
            for x in (u.get(s) or {}).values():
                x["rev"], x["mwh"] = round(x["rev"], 1), round(x["mwh"])
    for t in states.values():
        for x in t.values():
            x["rev"], x["mwh"], x["competitive_mwh"] = round(x["rev"], 1), round(x["mwh"]), round(x["competitive_mwh"])
    return {"year": year, "territory": territory, "utilities": utilities, "states": states}


def _campuses() -> list[dict]:
    return [s for s in (dc.get(i) for i in dc.ids("epoch"))
            if s and s.get("country") == "United States" and s.get("lat") is not None]


def _key(s: dict) -> str:
    return f'{s["lat"]:.3f},{s["lon"]:.3f}'


async def _counties(c: httpx.AsyncClient, cache: dict) -> int:
    """The county of each campus (once per campus, again if its point moves), from the FCC."""
    sites = cache.setdefault("sites", {})
    todo = [s for s in _campuses() if sites.get(s["id"], {}).get("key") != _key(s)]
    for s in todo:
        try:
            r = await c.get(FCC, params={"lat": f'{s["lat"]:.6f}', "lon": f'{s["lon"]:.6f}', "format": "json"})
            res = r.raise_for_status().json().get("results")
        except (httpx.HTTPError, ValueError) as e:
            log.warning("utility: county lookup failed for %s (%s)", s["id"], e)
            continue                                   # try again next refresh
        x = (res or [{}])[0]
        sites[s["id"]] = {"key": _key(s), "county": x.get("county_name"), "county_fips": x.get("county_fips"),
                          "state": x.get("state_code")}
        await asyncio.sleep(0.3)
    return len(todo)


async def refresh() -> None:
    cache = dc._read(CACHE, {})
    async with httpx.AsyncClient(timeout=180, follow_redirects=True, verify=dc.HTTPX_VERIFY,
                                 headers={"User-Agent": dc.UA}) as c:
        # EIA publishes the year's final data each autumn: look monthly, download only a new year.
        if not cache.get("utilities") or time.time() - cache.get("checked_at", 0) > MONTH:
            page = (await c.get(PAGE)).raise_for_status().text
            if not cache.get("utilities") or _newest(page) != cache.get("file"):
                blob, name = await _download(c, page)
                cache = {**cache, **_tables(blob), "file": name, "fetched_at": time.time()}
                log.info("utility: %d utilities, %d counties from %s", len(cache["utilities"]),
                         len(cache["territory"]), name)
            cache["checked_at"] = time.time()
            dc._write(CACHE, cache)
        if await _counties(c, cache):
            dc._write(CACHE, cache)


def _cents(x: dict | None) -> float | None:
    return round(x["rev"] * 100 / x["mwh"], 2) if x and x.get("mwh") else None


def _sector(u: dict, s: str) -> dict | None:
    b, d = (u.get(s) or {}).get("bundled"), (u.get(s) or {}).get("delivery")
    if not b and not d:
        return None
    return {"price": _cents(b), "mwh": b["mwh"] if b else 0,
            "delivery_price": _cents(d), "delivery_mwh": d["mwh"] if d else 0}


def for_site(s: dict) -> dict | None:
    """Candidate utilities for a US campus's county, with commercial and industrial prices."""
    if s.get("country") != "United States" or s.get("lat") is None:
        return None
    cache = dc._read(CACHE, {})
    site = (cache.get("sites") or {}).get(s["id"])
    if not cache.get("utilities") or not site:
        return {"configured": False}
    state = site.get("state")
    ids = cache["territory"].get(county_key(state, site.get("county")), []) if site.get("county") else []
    out = []
    for uid in ids:
        u = cache["utilities"].get(f"{uid}|{state}")
        if not u:
            continue
        com, ind = _sector(u, "commercial"), _sector(u, "industrial")
        delivered = sum((x or {}).get("mwh", 0) + (x or {}).get("delivery_mwh", 0) for x in (com, ind))
        out.append({"id": uid, "name": u["name"], "ownership": u.get("ownership"), "ba": u.get("ba"),
                    "short_form": u.get("short_form"), "commercial": com, "industrial": ind,
                    "total_price": _cents(u.get("total")),
                    "industrial_mwh": ((ind or {}).get("mwh", 0) + (ind or {}).get("delivery_mwh", 0)) or None,
                    "delivery_share": round(sum((x or {}).get("delivery_mwh", 0) for x in (com, ind)) / delivered, 2)
                    if delivered else None})
    out.sort(key=lambda u: (-(u["industrial_mwh"] or 0), u["name"] or ""))
    st = (cache.get("states") or {}).get(state) or {}
    avg = {k: _cents(st.get(k)) for k in SECTORS}
    sold = sum((st.get(k) or {}).get("mwh", 0) for k in SECTORS)
    competitive = round(sum((st.get(k) or {}).get("competitive_mwh", 0) for k in SECTORS) / sold, 2) if sold else 0
    choice = None
    if state == "TX" and any(u.get("ba") == "ERCO" for u in out):
        choice = ("ERCOT retail choice: where an investor-owned wires utility (such as AEP Texas or Oncor) serves, "
                  "customers buy energy from a competitive retailer and the utility only delivers it. "
                  "Most co-ops and municipal utilities haven't opted in.")
    elif competitive >= 0.05 or any(u["delivery_share"] for u in out):
        choice = (f"Retail choice: {competitive:.0%} of {state}'s commercial and industrial sales come from "
                  "competitive suppliers; their customers pay the utility only for delivery.")
    return {"configured": True, "file": cache.get("file"), "year": cache.get("year"),
            "county": site.get("county"), "county_fips": site.get("county_fips"), "state": state,
            "candidates": out, "state_avg": avg, "competitive_share": competitive,
            "retail_choice": choice, "note": NOTE}
