"""Find OpenStreetMap sites that are the same place as an Epoch campus, or as each other.

OSM often maps a campus building by building, so without this the same capacity appears as an
Epoch campus plus several OSM dots. Distance alone is wrong (Meta Prometheus sits within 1 km of
AWS buildings), so a match also needs the names to agree:

- part_of: an OSM site within PART_KM of an Epoch campus whose name or operator shares a company
  token with the campus, or an untagged OSM site (no name, no operator) within BARE_KM.
  An OSM site naming another company is a neighbour, never a part.
- Numbered campuses ("QTS Richmond 2"): an OSM site naming the same place and number ("RIC2 DC5",
  "Hillsboro 2") is a part even without a company tag, and goes there before any nearer sibling;
  one naming another number ("Hillsboro 1") is never a part of it.
- Untagged sites go as a group: sites within LINK_KM of each other (one building mapped in
  pieces, or a row of halls) all join the campus nearest to any of them. An untagged site within
  NEXT_KM of a site naming another company is that neighbour's, not the campus's.
- dup_of: a node with the same non-generic name as a way or relation within SAME_KM: one
  building mapped twice. Two ways with one name are separate buildings and both stay.
"""
from __future__ import annotations

import math
import re

PART_KM = 1.5
BARE_KM = 1.0
SAME_KM = 0.1
LINK_KM = 0.2    # untagged sites this close form one group
NEXT_KM = 0.15   # an untagged site this close to a named site belongs to it
CELL = 0.05   # degrees; grid for neighbour lookups (~5 km)

# Words that say nothing about who runs a site.
_GENERIC = {"data", "center", "centre", "datacenter", "datacentre", "campus", "building", "bldg", "inc", "llc",
            "ltd", "the", "of", "and", "dc", "tech", "park", "services", "service", "web", "infrastructure",
            "co", "corp", "corporation", "company", "group", "facility", "site", "phase", "project", "hyperscale"}
# Different spellings of one company.
_ALIAS = {"aws": "amazon", "facebook": "meta", "xai": "spacexai", "spacex": "spacexai", "quality": "qts",
          "alphabet": "google", "deepmind": "google", "msft": "microsoft", "oci": "oracle", "dataone": "nebius",
          "yandex": "nebius"}
# Companies hosting a campus that Epoch doesn't list as owner or user: Firmus's Southgate is in a CDC
# building, and Meta Prometheus counts Vantage's buildings 13-15 (Epoch's notes).
_HOSTS = {"epoch:southgate-melbourne": {"cdc"}, "epoch:meta-prometheus": {"vantage"}}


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
    return _tokens(*names, *first.split("-")) | _HOSTS.get(s.get("id"), set())


def _site_no(c: dict, o: dict) -> bool | None:
    """True if the OSM site names the campus's place and number ("Richmond 2", "RIC2"), False if it
    names that place with another number, None if the campus isn't numbered or the site doesn't say."""
    m = re.search(r"([a-z]+)[ -]+(\d+)$", (c.get("name") or "").lower())
    if not m:
        return None
    place, no = m.groups()
    t = o.get("tags") or {}
    text = " ".join(filter(None, (t.get("name"), t.get("alt_name")))).lower()
    found = re.findall(rf"\b(?:{place}[ -]*|{place[:3]})(\d+)\b", text)
    return (no in found) if found else None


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

    # A company word in a campus name counts when it is some campus's company ("xAI QTS Atlanta").
    known = set().union(*(_campus_tokens(c) for c in campuses))
    ctoks = {c["id"]: _campus_tokens(c) | (_tokens(c.get("name")) & known) for c in campuses}
    tok = lambda o: _tokens(*((o.get("tags") or {}).get(k) for k in ("name", "alt_name", "operator", "owner", "brand")))  # noqa: E731
    beside = {o["id"]: [tok(p) for p in _near(grid, o) if not _bare(p) and _km(o, p) <= NEXT_KM]
              for o in osm if _bare(o)}      # untagged site -> names of the named sites right next to it

    parts = neighbours = 0
    best: dict[str, tuple[tuple, dict]] = {}   # site -> ((rank, km), campus); lower rank wins
    bare_d: dict[str, dict[str, float]] = {}   # untagged site -> {campus id: km}
    for c in campuses:
        for o in _near(grid, c):
            d = _km(c, o)
            if d > PART_KM:
                continue
            if _bare(o):
                if not any(n and not n & ctoks[c["id"]] for n in beside[o["id"]]):   # not a neighbour's
                    bare_d.setdefault(o["id"], {})[c["id"]] = d
                continue
            no = _site_no(c, o)
            if no or (no is None and tok(o) & ctoks[c["id"]]):
                score = (0 if no else 1, d)
                if o["id"] not in best or score < best[o["id"]][0]:
                    best[o["id"]] = (score, c)
            else:
                neighbours += 1
    # Untagged sites: link those within LINK_KM of each other; each group joins the campus nearest
    # to any of its sites, when that is within BARE_KM.
    byid = {c["id"]: c for c in campuses}
    seen_bare: set[str] = set()
    for oid in bare_d:
        if oid in seen_bare:
            continue
        seen_bare.add(oid)
        stack, members = [oid], []
        while stack:
            o = sites[stack.pop()]
            members.append(o["id"])
            for p in _near(grid, o):
                if p["id"] in bare_d and p["id"] not in seen_bare and _km(o, p) <= LINK_KM:
                    seen_bare.add(p["id"])
                    stack.append(p["id"])
        d, cid = min((d, cid) for m in members for cid, d in bare_d[m].items())
        if d > BARE_KM:
            continue
        for m in members:
            if cid in bare_d[m]:
                best[m] = ((2, bare_d[m][cid]), byid[cid])
    for c in campuses:
        c["osm_parts"] = []
    for oid, ((_, d), c) in best.items():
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
