"""Who owns and uses each AI campus, and lines from campus to company headquarters.

Two sources, kept apart: Epoch AI's owners and users (with Epoch's confidence), and our own
hand-researched reported users in engine/data/reported_users.json. Every connection gets a
strength, which sets the line style on the map:

  strong  Epoch "confident", or confirmed by the operator, the user or an official filing
  medium  Epoch "likely", or reported by press or a tracker (unconfirmed)
  weak    Epoch "speculative" or unrated, or our own inference
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from . import datacenters as dc

DATA = Path(__file__).parent / "data"
STRENGTH = {"confident": "strong", "confirmed": "strong", "likely": "medium", "reported": "medium",
            "speculative": "weak", None: "weak"}


@lru_cache(maxsize=1)
def _companies() -> dict:
    return json.loads((DATA / "companies.json").read_text())["companies"]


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


def geojson() -> dict:
    """Lines from each Epoch campus to the headquarters of its owners and users, plus HQ points."""
    comps, feats, used, missing = _companies(), [], {}, set()
    for s in dc.all_sites():
        if s["source"] not in ("epoch", "pipeline") or s.get("lat") is None:
            continue
        for c in for_site(s):
            hq = comps.get(c["company"])
            if not hq:
                missing.add(c["company"])
                continue
            used.setdefault(c["company"], hq)
            feats.append({"type": "Feature",
                          "geometry": {"type": "LineString",
                                       "coordinates": _arc((s["lon"], s["lat"]), (hq["lon"], hq["lat"]))},
                          "properties": {"site_id": s["id"], "site": s["name"], "power_mw": s.get("power_mw"), **c}})
    for name, hq in used.items():
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [hq["lon"], hq["lat"]]},
                      "properties": {"company": name, "hq": hq["hq"], "kind": "hq"}})
    return {"type": "FeatureCollection", "features": feats, "no_hq": sorted(missing)}
