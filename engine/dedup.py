"""Find OpenStreetMap sites that are the same place as an Epoch campus, or as each other.

OSM often maps a campus building by building, so without this the same capacity appears as an
Epoch campus plus several OSM dots. Distance alone is wrong (Meta Prometheus sits within 1 km of
AWS buildings), so a match also needs the names to agree:

- part_of: an OSM site within PART_KM of an Epoch campus whose name or operator shares a company
  token with the campus, or an untagged OSM site (no name, no operator) within BARE_KM.
  An OSM site naming another company is a neighbour, never a part.
- dup_of: a node with the same non-generic name as a way or relation within SAME_KM: one
  building mapped twice. Two ways with one name are separate buildings and both stay.
"""
from __future__ import annotations

import math
import re

PART_KM = 1.5
BARE_KM = 1.0
SAME_KM = 0.1
CELL = 0.05   # degrees; grid for neighbour lookups (~5 km)

# Words that say nothing about who runs a site.
_GENERIC = {"data", "center", "centre", "datacenter", "datacentre", "campus", "building", "bldg", "inc", "llc",
            "ltd", "the", "of", "and", "dc", "tech", "park", "services", "service", "web", "infrastructure",
            "co", "corp", "corporation", "company", "group", "facility", "site", "phase", "project", "hyperscale"}
# Different spellings of one company.
_ALIAS = {"aws": "amazon", "facebook": "meta", "xai": "spacexai", "spacex": "spacexai", "quality": "qts",
          "alphabet": "google", "deepmind": "google", "msft": "microsoft", "oci": "oracle", "dataone": "nebius",
          "yandex": "nebius", "cdc": "firmus"}


def _tokens(*texts) -> set[str]:
    out = set()
    for t in texts:
        for w in re.split(r"[^a-z0-9]+", (t or "").lower()):
            if len(w) >= 2 and not w.isdigit() and w not in _GENERIC:
                out.add(_ALIAS.get(w, w))
    return out


def _campus_tokens(s: dict) -> set[str]:
    """Company names only: place names ("Hillsboro", or a utility like Portland General Electric)
    would match the neighbours, so energy companies and investors are left out."""
    names = [s.get("operator")] + [x.get("name") for k in ("owners", "users", "builders")
                                    for x in s.get(k) or []]
    first = (s.get("name") or "").split(" ")[0]          # "QTS Richmond 1", "Meta-QTS Hillsboro 2"
    return _tokens(*names, *first.split("-"))


def _km(a: dict, b: dict) -> float:
    p = math.pi / 180
    x = (b["lon"] - a["lon"]) * p * math.cos((a["lat"] + b["lat"]) / 2 * p)
    return 6371 * math.hypot(x, (b["lat"] - a["lat"]) * p)


def _cell(s: dict) -> tuple[int, int]:
    return int(math.floor(s["lat"] / CELL)), int(math.floor(s["lon"] / CELL))


def _near(grid: dict, s: dict, reach: int = 1):
    i, j = _cell(s)
    for di in range(-reach, reach + 1):
        for dj in range(-reach, reach + 1):
            yield from grid.get((i + di, j + dj), ())


def _bare(o: dict) -> bool:
    t = o.get("tags") or {}
    return not (t.get("name") or t.get("alt_name") or t.get("operator") or t.get("owner") or t.get("brand"))


def apply(sites: dict[str, dict]) -> dict:
    """Mark OSM sites with part_of / dup_of and list each campus's OSM parts. Returns counts."""
    osm = [s for s in sites.values() if s["source"] == "osm" and s.get("lat") is not None]
    campuses = [s for s in sites.values() if s["source"] == "epoch" and s.get("lat") is not None]
    for s in osm:
        s.pop("part_of", None), s.pop("dup_of", None)
    grid: dict = {}
    for s in osm:
        grid.setdefault(_cell(s), []).append(s)

    parts = neighbours = 0
    best: dict[str, tuple[float, dict]] = {}
    for c in campuses:
        ctok = _campus_tokens(c)
        for o in _near(grid, c):
            d = _km(c, o)
            if d > PART_KM:
                continue
            t = o.get("tags") or {}
            otok = _tokens(t.get("name"), t.get("alt_name"), t.get("operator"), t.get("owner"), t.get("brand"))
            if (otok & ctok) or (_bare(o) and d <= BARE_KM):
                if o["id"] not in best or d < best[o["id"]][0]:
                    best[o["id"]] = (d, c)
            else:
                neighbours += 1
    for c in campuses:
        c["osm_parts"] = []
    for oid, (d, c) in best.items():
        o = sites[oid]
        o["part_of"] = c["id"]
        c["osm_parts"].append({"id": oid, "name": o["name"], "operator": o.get("operator"), "km": round(d, 2)})
        parts += 1
    for c in campuses:
        c["osm_parts"].sort(key=lambda x: x["km"])

    # Keep relations over ways over nodes: walk in that order, and fold later same-named sites into
    # the first one kept.
    rank = {"relation": 0, "way": 1, "node": 2}
    kind = lambda s: rank.get(s["id"].split(":", 1)[1].split("/")[0], 3)   # noqa: E731
    key = {s["id"]: " ".join(sorted(_tokens(s["name"], s.get("operator")))) for s in osm if not _bare(s)}
    seen, dups = set(), 0
    for o in sorted(osm, key=kind):
        seen.add(o["id"])
        if o.get("dup_of") or not key.get(o["id"]):
            continue
        for p in _near(grid, o):
            if (p["id"] in seen or p.get("dup_of") or kind(p) != rank["node"] or kind(o) == rank["node"]
                    or key.get(p["id"]) != key[o["id"]] or _km(o, p) > SAME_KM):
                continue
            p["dup_of"] = o["id"]
            dups += 1
    return {"osm_parts_of_campuses": parts, "osm_duplicates": dups, "osm_neighbours_kept": neighbours,
            "campuses_with_parts": sum(1 for c in campuses if c["osm_parts"])}
