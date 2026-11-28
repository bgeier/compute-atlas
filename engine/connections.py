"""Who owns and uses each AI campus, and lines from campus to company headquarters.

Two sources, kept apart: Epoch AI's owners and users (with Epoch's confidence), and our own
hand-researched reported users in engine/data/reported_users.json. Every connection gets a
strength, which sets the line style on the map:

  strong  Epoch "confident", or confirmed by the operator, the user or an official filing
  medium  Epoch "likely", or reported by press or a tracker (unconfirmed)
  weak    Epoch "speculative" or unrated, or our own inference

Headquarters and parents come from Wikidata (engine/companies.py), with engine/data/companies.json
as overrides. Parent lines (role "parent") join a company's HQ to its parent's: strong from
Wikidata's parent organization (P749), medium from its owned by (P127, often a shareholder rather
than a parent) or from an override. Operator lines (role "operator", only with osm=True) join an
OSM site to its operator's HQ: strong when the site is tagged operator:wikidata, medium when its
operator name matches a known company.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import companies
from . import datacenters as dc
from .dedup import _tokens

DATA = Path(__file__).parent / "data"
STRENGTH = {"confident": "strong", "confirmed": "strong", "likely": "medium", "reported": "medium",
            "speculative": "weak", None: "weak"}


def _reported() -> dict:
    # Read each time: it's a small file edited by hand, and edits should show without a restart.
    return json.loads((DATA / "reported_users.json").read_text())["sites"]


def reported_for(site_id: str) -> list[dict]:
    return [{**r, "strength": STRENGTH.get(r.get("evidence"), "weak")} for r in _reported().get(site_id, [])]


def for_site(s: dict) -> list[dict]:
    """Every connection of one Epoch campus: Epoch's owners and users, then our reported users."""
    out = []
    for role, key in (("owner", "owners"), ("user", "users")):
        for x in s.get(key) or []:
            out.append({"company": x["name"], "role": role, "origin": "epoch",
                        "evidence": x.get("confidence") or "unrated",
                        "strength": STRENGTH.get(x.get("confidence"), "weak")})
    for r in reported_for(s["id"]):
        out.append({"company": r["company"], "role": r.get("role", "user"), "origin": "reported",
                    "evidence": r.get("evidence"), "strength": r["strength"],
                    "disputed": bool(r.get("disputed"))})
    return out


def _arc(a: tuple[float, float], b: tuple[float, float], n: int = 64) -> list[list[float]]:
    """Great-circle path from a to b (lon, lat), longitudes unwrapped so it never jumps at ±180."""
    lo1, la1, lo2, la2 = map(math.radians, (*a, *b))
    v1 = (math.cos(la1) * math.cos(lo1), math.cos(la1) * math.sin(lo1), math.sin(la1))
    v2 = (math.cos(la2) * math.cos(lo2), math.cos(la2) * math.sin(lo2), math.sin(la2))
    d = math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(v1, v2)))))
    if d < 1e-9:
        return [list(a), list(b)]
    pts, prev = [], None
    for i in range(n + 1):
        f = i / n
        k1, k2 = math.sin((1 - f) * d) / math.sin(d), math.sin(f * d) / math.sin(d)
        x, y, z = (k1 * p + k2 * q for p, q in zip(v1, v2))
        lon, lat = math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y)))
        if prev is not None:
            while lon - prev > 180:
                lon -= 360
            while lon - prev < -180:
                lon += 360
        prev = lon
        pts.append([round(lon, 4), round(lat, 4)])
    return pts


def _hq_point(name: str, c: dict) -> dict:
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [c["lon"], c["lat"]]},
            "properties": {"company": name, "hq": c.get("hq"), "kind": "hq", "qid": c.get("qid"),
                           "hq_origin": c.get("hq_origin")}}


def _line(a: tuple[float, float], b: tuple[float, float], props: dict, n: int = 64) -> dict:
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": _arc(a, b, n)}, "properties": props}


def _name_index(comps: dict) -> dict[frozenset, str]:
    """Company token sets -> name, for matching an OSM operator name to a known company."""
    idx: dict[frozenset, str] = {}
    # Our own names first, so "Google" wins over Wikidata's "Alphabet Inc." (both tokenize to google).
    for name, c in sorted(comps.items(), key=lambda kv: (not kv[1].get("ours"), kv[0])):
        if c.get("lat") is None:
            continue
        for label in (name, c.get("label")):
            t = frozenset(_tokens(label))
            if t:
                idx.setdefault(t, name)
    return idx


def _match(operator: str, idx: dict[frozenset, str]) -> str | None:
    """Same company tokens ("Amazon Web Services" = "Amazon"), or the operator's name starts with a
    known company and adds words ("Microsoft Azure" -> Microsoft)."""
    t = frozenset(_tokens(operator))
    if not t:
        return None
    if t in idx:
        return idx[t]
    for w in _tokens(operator.split(" ")[0]):
        if frozenset({w}) in idx:
            return idx[frozenset({w})]
    return None


def geojson(osm: bool = False) -> dict:
    """Lines from each Epoch campus and pipeline project to the headquarters of its owners and
    users, parent lines from a company's HQ to its parent's HQ, and HQ points. With osm=True, also
    operator lines from OSM sites (thousands of them)."""
    comps, feats, used, missing = companies.companies(), [], {}, set()
    for s in dc.all_sites():
        if s["source"] not in ("epoch", "pipeline") or s.get("lat") is None:
            continue
        for c in for_site(s):
            hq = comps.get(c["company"])
            if not hq or hq.get("lat") is None:
                missing.add(c["company"])
                continue
            used.setdefault(c["company"], hq)
            feats.append(_line((s["lon"], s["lat"]), (hq["lon"], hq["lat"]),
                               {"site_id": s["id"], "site": s["name"], "power_mw": s.get("power_mw"), **c}))
    operators = 0
    if osm:
        idx = _name_index(comps)
        for s in dc.all_sites():
            if s["source"] != "osm" or s.get("lat") is None or s.get("dup_of"):
                continue
            q, name, how = companies.osm_qid(s), None, None
            if q:
                name, how = companies.name_for_qid(q), "operator:wikidata"
            if (not name or comps.get(name, {}).get("lat") is None) and s.get("operator"):
                name, how = _match(s["operator"], idx), "name match"
            hq = comps.get(name or "")
            if not hq or hq.get("lat") is None:
                continue
            used.setdefault(name, hq)
            operators += 1
            feats.append(_line((s["lon"], s["lat"]), (hq["lon"], hq["lat"]),
                               {"site_id": s["id"], "site": s["name"], "company": name, "role": "operator",
                                "origin": "osm", "evidence": how, "operator": s.get("operator"),
                                "strength": "strong" if how == "operator:wikidata" else "medium"}, n=16))
    # Parent chains: from each company shown up through its parents, each link drawn once.
    todo, seen = list(used), set()
    while todo:
        name = todo.pop()
        c = comps.get(name) or {}
        p = comps.get(c.get("parent") or "")
        if name in seen or not p or p.get("lat") is None or c.get("parent") == name:
            seen.add(name)
            continue
        seen.add(name)
        used.setdefault(c["parent"], p)
        todo.append(c["parent"])
        feats.append(_line((c["lon"], c["lat"]), (p["lon"], p["lat"]),
                           {"company": name, "parent": c["parent"], "role": "parent",
                            "origin": c.get("parent_origin"), "evidence": c.get("parent_via") or c.get("parent_origin"),
                            "strength": "strong" if c.get("parent_via") == "P749" else "medium",
                            **({"through": c["parent_through"]} if c.get("parent_through") else {})}))
    for name, hq in used.items():
        feats.append(_hq_point(name, hq))
    return {"type": "FeatureCollection", "features": feats, "no_hq": sorted(missing),
            **({"operator_lines": operators} if osm else {})}
