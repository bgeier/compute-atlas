"""Company headquarters and parent companies, from Wikidata (CC0, keyless SPARQL), refreshed weekly.

Each company named as an owner or user of an AI campus (Epoch AI, engine/data/reported_users.json,
engine/data/planned.json) and each Wikidata item tagged as an OSM site's operator:wikidata is
resolved to a Wikidata item: through the "qid" set in engine/data/companies.json where there is
one, otherwise by a label search restricted to businesses. For each item we take its headquarters
(P159, with coordinates from the statement's P625 qualifier or the HQ item's own P625) and its
parent organization (P749) when it is a business, or failing that the business it is owned by
(P127) when it holds a stated majority or is the only owner listed. Ended statements don't count.

engine/data/companies.json holds the overrides: an entry's hq/lat/lon or parent win over Wikidata,
except an hq marked "fallback", which is used only while Wikidata has no coordinates for it.
Wikidata labels and values are untrusted data. Cache: wikidata/companies.json in the atlas cache.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Awaitable, Callable

from . import datacenters as dc

log = logging.getLogger("atlas.companies")
SPARQL = "https://query.wikidata.org/sparql"
CACHE = "wikidata/companies.json"
DATA = Path(__file__).parent / "data"
BATCH = 50          # items per detail query
PAUSE = 1.0         # seconds between queries: WDQS is a shared public service
MAX_DEPTH = 4       # parent chain levels to follow (Google DeepMind -> Google -> Alphabet)
# Classes a label search hit must be an instance of (or of a subclass of): business, enterprise.
BUSINESS = ("wd:Q4830453", "wd:Q6881511")

Post = Callable[[str], Awaitable[dict]]


@lru_cache(maxsize=1)
def overrides() -> dict:
    return json.loads((DATA / "companies.json").read_text())["companies"]


def names() -> set[str]:
    """Every company named as an owner or user of a campus or pipeline project."""
    out = set()
    for s in dc.all_sites():
        if s["source"] == "epoch":
            out.update(x["name"] for k in ("owners", "users") for x in s.get(k) or [] if x.get("name"))
        elif s["source"] == "pipeline":
            out.update(u["name"] for u in s.get("users") or [] if u.get("name"))
    try:
        rep = json.loads((DATA / "reported_users.json").read_text())["sites"]
        out.update(r["company"] for v in rep.values() for r in v if r.get("company"))
    except (OSError, ValueError, KeyError) as e:
        log.warning("reported_users.json unreadable: %s", e)
    return out


def osm_qid(s: dict) -> str | None:
    """The first operator:wikidata id on an OSM site, if it looks like one."""
    q = ((s.get("tags") or {}).get("operator:wikidata") or "").split(";")[0].strip()
    return q if q[:1] == "Q" and q[1:].isdigit() else None


def osm_qids() -> set[str]:
    return {q for s in dc.all_sites() if s["source"] == "osm" for q in [osm_qid(s)] if q}


# ── Wikidata ──────────────────────────────────────────────────────────────────

def _lit(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def _point(wkt: str | None) -> tuple[float, float] | None:
    """'Point(lon lat)' -> (lat, lon). Wikidata also has coordinates on the Moon and Mars; those
    carry a globe IRI prefix and are dropped."""
    if not wkt or not wkt.startswith("Point("):
        return None
    try:
        lon, lat = map(float, wkt[6:-1].split())
    except ValueError:
        return None
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


def _search_query(name: str) -> str:
    return f"""SELECT ?item ?ord WHERE {{
  SERVICE wikibase:mwapi {{
    bd:serviceParam wikibase:api "EntitySearch"; wikibase:endpoint "www.wikidata.org";
                    mwapi:search {_lit(name)}; mwapi:language "en"; mwapi:limit "10".
    ?item wikibase:apiOutputItem mwapi:item. ?ord wikibase:apiOrdinal true.
  }}
  FILTER EXISTS {{ VALUES ?cls {{ {' '.join(BUSINESS)} }} ?item wdt:P31/wdt:P279* ?cls. }}
}} ORDER BY ?ord LIMIT 1"""


def _details_query(qids: list[str]) -> str:
    vals = " ".join(f"wd:{q}" for q in qids)
    return f"""SELECT ?item ?label ?hq ?hqLabel ?hqRank ?qc ?hc ?parent ?pRank ?owner ?share ?ownerBiz WHERE {{
  VALUES ?item {{ {vals} }}
  OPTIONAL {{ ?item rdfs:label ?label. FILTER(LANG(?label) IN ("en", "mul", "en-gb", "en-us")) }}
  OPTIONAL {{ ?item p:P159 ?st. ?st ps:P159 ?hq; wikibase:rank ?hqRank. FILTER(?hqRank != wikibase:DeprecatedRank)
             OPTIONAL {{ ?st pq:P625 ?qc. }} OPTIONAL {{ ?hq wdt:P625 ?hc. }}
             OPTIONAL {{ ?hq rdfs:label ?hqLabel. FILTER(LANG(?hqLabel) IN ("en", "mul", "en-gb", "en-us")) }} }}
  OPTIONAL {{ ?item p:P749 ?pst. ?pst ps:P749 ?parent; wikibase:rank ?pRank.
             FILTER(?pRank != wikibase:DeprecatedRank) FILTER NOT EXISTS {{ ?pst pq:P582 ?pEnd. }}
             FILTER EXISTS {{ VALUES ?cls {{ {' '.join(BUSINESS)} }} ?parent wdt:P31/wdt:P279* ?cls. }} }}
  OPTIONAL {{ ?item p:P127 ?ost. ?ost ps:P127 ?owner; wikibase:rank ?oRank.
             FILTER(?oRank != wikibase:DeprecatedRank) FILTER NOT EXISTS {{ ?ost pq:P582 ?oEnd. }}
             OPTIONAL {{ ?ost pq:P1107 ?share. }}
             BIND(NOT EXISTS {{ ?owner wdt:P31 wd:Q5. }} &&
                  EXISTS {{ VALUES ?cls {{ {' '.join(BUSINESS)} }} ?owner wdt:P31/wdt:P279* ?cls. }} AS ?ownerBiz) }}
}}"""


def _val(b: dict, k: str) -> str | None:
    return b[k]["value"] if k in b else None


def _items(rows: list[dict]) -> dict[str, dict]:
    """Fold SPARQL rows (one per HQ x parent x owner combination) into one record per item."""
    acc: dict[str, dict] = {}
    for b in rows:
        q = _qid(_val(b, "item"))
        a = acc.setdefault(q, {"label": None, "hqs": {}, "parents": {}, "owners": {}})
        a["label"] = a["label"] or _val(b, "label")
        if _val(b, "hq"):
            h = a["hqs"].setdefault(_qid(_val(b, "hq")), {"label": None, "pt": None, "preferred": False})
            h["label"] = h["label"] or _val(b, "hqLabel")
            h["pt"] = h["pt"] or _point(_val(b, "qc")) or _point(_val(b, "hc"))
            h["preferred"] |= (_val(b, "hqRank") or "").endswith("PreferredRank")
        if _val(b, "parent"):
            pq = _qid(_val(b, "parent"))
            a["parents"][pq] = a["parents"].get(pq, False) or (_val(b, "pRank") or "").endswith("PreferredRank")
        if _val(b, "owner"):
            o = a["owners"].setdefault(_qid(_val(b, "owner")), {"biz": False, "share": None})
            o["biz"] |= _val(b, "ownerBiz") == "true"
            try:
                o["share"] = max(o["share"] or 0.0, float(_val(b, "share"))) if _val(b, "share") else o["share"]
            except ValueError:
                pass
    out = {}
    for q, a in acc.items():
        # Preferred rank first, then an HQ with coordinates, then the lowest QID (stable).
        hqs = sorted(a["hqs"].items(), key=lambda kv: (not kv[1]["preferred"], kv[1]["pt"] is None, int(kv[0][1:])))
        hq = hqs[0] if hqs else None
        a["parents"].pop(q, None)
        parents = sorted(a["parents"], key=lambda x: (not a["parents"][x], int(x[1:])))
        a["owners"].pop(q, None)
        # A business holding a stated majority, or the only owner listed (public companies list
        # their big shareholders, and founders, under P127).
        major = sorted(o for o, v in a["owners"].items() if v["biz"] and (v["share"] or 0) > 0.5)
        sole = [o for o, v in a["owners"].items() if v["biz"] and v["share"] is None] if len(a["owners"]) == 1 else []
        owner = (major or sole or [None])[0]
        parent, via = (parents[0], "P749") if parents else (owner, "P127") if owner else (None, None)
        out[q] = {"qid": q, "label": a["label"],
                  "hq": hq[1]["label"] if hq else None, "hq_qid": hq[0] if hq else None,
                  "lat": round(hq[1]["pt"][0], 4) if hq and hq[1]["pt"] else None,
                  "lon": round(hq[1]["pt"][1], 4) if hq and hq[1]["pt"] else None,
                  "parent": parent, "parent_via": via}
    return out


async def _search(post: Post, name: str) -> str | None:
    rows = (await post(_search_query(name)))["results"]["bindings"]
    return _qid(rows[0]["item"]["value"]) if rows else None


async def _details(post: Post, qids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(qids), BATCH):
        if i:
            await asyncio.sleep(PAUSE)
        out.update(_items((await post(_details_query(qids[i:i + BATCH])))["results"]["bindings"]))
    return out


async def build(post: Post, cached: dict | None = None, force: bool = False) -> dict:
    """Resolve names and OSM ids, then fetch details for them and up their parent chains.
    With a fresh cache, only names and ids not seen before are looked up."""
    cached = cached or {}
    resolved: dict[str, dict] = {} if force else dict(cached.get("resolved", {}))
    items: dict[str, dict] = {} if force else dict(cached.get("items", {}))
    ov = overrides()
    for n in sorted(names()):
        pinned = ov.get(n, {}).get("qid")
        if pinned:
            resolved[n] = {"qid": pinned, "how": "override"}
            continue
        if resolved.get(n, {}).get("how") == "search":
            continue
        try:
            resolved[n] = {"qid": await _search(post, n), "how": "search"}
        except Exception as e:  # noqa: BLE001 — one failed search shouldn't lose the rest
            log.info("wikidata search for %r failed: %s", n, e)
        await asyncio.sleep(PAUSE)
    want = {r["qid"] for r in resolved.values() if r.get("qid")} | osm_qids()
    for _ in range(MAX_DEPTH + 1):
        new = sorted(want - set(items), key=lambda x: int(x[1:]))
        if not new:
            break
        got = await _details(post, new)
        for q in new:
            items[q] = got.get(q) or {"qid": q, "label": None, "hq": None, "lat": None, "lon": None,
                                      "parent": None, "parent_via": None}
        want = {i["parent"] for i in items.values() if i.get("parent")}
        await asyncio.sleep(PAUSE)
    fetched = cached.get("fetched_at") if not force and cached.get("items") else None
    return {"fetched_at": fetched or time.time(), "updated_at": time.time(), "resolved": resolved, "items": items}


def _httpx_post(c) -> Post:
    async def post(q: str) -> dict:
        r = await c.post(SPARQL, data={"query": q}, headers={"Accept": "application/sparql-results+json"})
        return r.raise_for_status().json()
    return post


async def refresh(force: bool = False, post: Post | None = None) -> None:
    """Weekly full refresh; between those, look up only names and OSM ids that are new."""
    cached = dc._read(CACHE, {})
    full = force or dc._stale(CACHE) or not cached.get("items")
    if post is None:
        import httpx
        from .config import HTTPX_VERIFY
        async with httpx.AsyncClient(verify=HTTPX_VERIFY, timeout=90, headers={"User-Agent": dc.UA}) as c:
            data = await build(_httpx_post(c), cached, force=full)
    else:
        data = await build(post, cached, force=full)
    if not full and data["resolved"] == cached.get("resolved") and data["items"] == cached.get("items"):
        return    # nothing new; keep the file's mtime so the weekly clock keeps running
    _write_keep_age(data, full)
    _merged.cache_clear()
    log.info("wikidata: %d names resolved of %d, %d items", sum(1 for r in data["resolved"].values() if r.get("qid")),
             len(data["resolved"]), len(data["items"]))


def _write_keep_age(data: dict, full: bool) -> None:
    old = None if full else dc._path(CACHE).stat().st_mtime if dc._path(CACHE).exists() else None
    dc._write(CACHE, data)
    if old:
        os.utime(dc._path(CACHE), (old, old))     # an incremental lookup doesn't reset the weekly refresh


# ── merged view ───────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _merged() -> tuple[dict, dict]:
    data = dc._read(CACHE, {})
    return data.get("resolved", {}), data.get("items", {})


def reload() -> None:
    _merged.cache_clear()
    overrides.cache_clear()


def _has_hq(q: str, items: dict, by_qid: dict[str, str]) -> bool:
    o = overrides().get(by_qid.get(q, ""), {})
    return (items.get(q) or {}).get("lat") is not None or o.get("lat") is not None


def _parent(q: str | None, items: dict, by_qid: dict[str, str]) -> tuple[str | None, list[str]]:
    """The nearest ancestor with a known HQ, and the ones skipped on the way (holding companies
    like Google's XXVI Holdings have no HQ on Wikidata)."""
    skipped: list[str] = []
    while q and not _has_hq(q, items, by_qid) and len(skipped) < MAX_DEPTH:
        skipped.append(by_qid.get(q, q))
        q = (items.get(q) or {}).get("parent")
    return (q, skipped) if q and _has_hq(q, items, by_qid) else (None, [])


def _record(name: str, it: dict | None, by_qid: dict[str, str], items: dict) -> dict:
    o = overrides().get(name, {})
    it = it or {}
    rec = {"name": name, "label": it.get("label"), "qid": it.get("qid") or o.get("qid"), "hq": it.get("hq"), "lat": it.get("lat"),
           "lon": it.get("lon"), "hq_origin": "wikidata" if it.get("lat") is not None else None,
           "parent": None, "parent_origin": None, "parent_via": it.get("parent_via")}
    if o.get("lat") is not None and o.get("lon") is not None and not (o.get("fallback") and rec["lat"] is not None):
        rec.update(hq=o.get("hq"), lat=o["lat"], lon=o["lon"], hq_origin="fallback" if o.get("fallback") else "override")
    pq, skipped = _parent(it.get("parent"), items, by_qid)
    if pq and pq != rec["qid"]:
        rec.update(parent=by_qid.get(pq, pq), parent_qid=pq, parent_origin="wikidata",
                   **({"parent_through": skipped} if skipped else {}))
    if "parent" in o:        # an override may also set parent to null to drop a wrong Wikidata parent
        rec.update(parent=o["parent"], parent_origin="override" if o["parent"] else None, parent_via=None)
    return rec


def companies() -> dict[str, dict]:
    """Every known company by name: our names first, then OSM operators and parents by their
    Wikidata label. Each record: qid, hq, lat, lon, hq_origin, parent (a name), parent_origin."""
    resolved, items = _merged()
    by_qid: dict[str, str] = {}
    for n, r in sorted(resolved.items()):
        if r.get("qid"):
            by_qid.setdefault(r["qid"], n)
    for q, it in items.items():
        if q not in by_qid and it.get("label"):
            by_qid[q] = it["label"]
    ours = set(resolved) | set(overrides())
    out = {n: {**_record(n, items.get(q), by_qid, items), "ours": n in ours} for q, n in by_qid.items()}
    for n in ours - set(out):
        q = (resolved.get(n) or {}).get("qid") or overrides().get(n, {}).get("qid")
        out[n] = {**_record(n, items.get(q or ""), by_qid, items), "ours": True}
    return out


def name_for_qid(qid: str) -> str | None:
    resolved, items = _merged()
    for n, r in sorted(resolved.items()):
        if r.get("qid") == qid:
            return n
    return (items.get(qid) or {}).get("label")


def status() -> dict:
    resolved, items = _merged()
    return {"names": len(resolved), "resolved": sorted(n for n, r in resolved.items() if r.get("qid")),
            "unresolved": sorted(n for n, r in resolved.items() if not r.get("qid")), "items": len(items)}
