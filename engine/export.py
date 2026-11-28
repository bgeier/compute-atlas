"""Write everything the atlas page reads from the engine as static files (issue #14).

    uv run python -m engine.export --out site/public/data            # from the caches
    uv run python -m engine.export --out ... --refresh               # refresh sources first
    uv run python -m engine.export --out ... --refresh --only scalers
    PUBLIC=1 uv run python -m engine.export --out ...                # public build: no PeeringDB, no prices

Set ATLAS_CACHE_DIR to keep the caches somewhere other than runs/datacenters (the GitHub Actions
refresh points it at the data branch), and ATLAS_CONTACT to a project contact for SEC's
User-Agent. Nothing here imports Pythia's oracle, feeds or models.

Files written (paths match the engine endpoints the page used):

    campuses.json          GeoJSON: Epoch campuses and researched pipeline projects
    osm.json               GeoJSON: OpenStreetMap sites (light properties)
    peeringdb.json         GeoJSON: PeeringDB facilities (not in a public build)
    sites/<source>/<slug>.json   one dossier per Epoch campus and pipeline project
    scalers.json           growth panel and scorecard
    connections.json       owner/user lines to headquarters
    power.json             US power plants of 20 MW or more
    status.json            source counts, dedup counts, export time and build flags
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time
from pathlib import Path

from . import datacenters as dc

log = logging.getLogger("atlas.export")
DOSSIER_SOURCES = ("epoch", "pipeline")


def site_path(site_id: str) -> str:
    """'epoch:meta-hyperion' -> 'sites/epoch/meta-hyperion.json' (the static app uses the same rule)."""
    source, slug = site_id.split(":", 1)
    return f"sites/{source}/{slug.replace('/', '_')}.json"


def _dump(out: Path, rel: str, data) -> int:
    path = out / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, default=str)
    path.write_text(text)
    return len(text)


async def _refresh(only: str | None) -> None:
    from . import power, scalers, surroundings, utility
    if only == "scalers":
        await scalers.refresh()
    elif only == "power":
        await power.refresh()
    elif only == "utility":
        await utility.refresh()
    elif only == "surroundings":
        await surroundings.refresh()
    else:
        await dc.refresh()          # Epoch, OSM, geocoding, then scalers, surroundings, power and utility


def export(out: Path) -> dict:
    from . import connections, power, scalers
    dc._load()
    geo = dc.geojson()
    by: dict[str, list] = {}
    for f in geo["features"]:
        by.setdefault(f["properties"]["source"], []).append(f)
    sizes = {}
    fc = lambda feats: {"type": "FeatureCollection", "features": feats}   # noqa: E731
    sizes["campuses.json"] = _dump(out, "campuses.json", fc(by.get("epoch", []) + by.get("pipeline", [])))
    sizes["osm.json"] = _dump(out, "osm.json", fc(by.get("osm", [])))
    if not dc.PUBLIC:
        sizes["peeringdb.json"] = _dump(out, "peeringdb.json", fc(by.get("peeringdb", [])))
    n = 0
    for s in dc.all_sites():
        if s["source"] in DOSSIER_SOURCES:
            _dump(out, site_path(s["id"]), dc.dossier(s["id"]))
            n += 1
    sizes["scalers.json"] = _dump(out, "scalers.json", scalers.summary())
    sizes["connections.json"] = _dump(out, "connections.json", connections.geojson())
    sizes["power.json"] = _dump(out, "power.json", power.geojson())
    status = {**dc.status(), "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "public": dc.PUBLIC, "dossiers": n,
              "source_dates": _source_dates()}
    status.pop("refreshing", None)
    sizes["status.json"] = _dump(out, "status.json", status)
    return {"dossiers": n, "bytes": sizes}


def _source_dates() -> dict:
    """When each cached source was last fetched, for the site's freshness line and the checks."""
    out = {}
    for name in ("epoch.json", "epoch_map.json", "peeringdb.json", "power/plants.json", "utility/territory.json",
                 "surroundings/air.json", "surroundings/no2.json", "surroundings/water.json",
                 "wikidata/companies.json"):
        p = dc._path(name)
        if p.exists() and not (dc.PUBLIC and name == "peeringdb.json"):
            out[name] = time.strftime("%Y-%m-%d", time.gmtime(p.stat().st_mtime))
    osm = sorted((dc.DIR / "osm").glob("*.json")) if (dc.DIR / "osm").exists() else []
    if osm:
        out["osm (oldest region)"] = time.strftime("%Y-%m-%d", time.gmtime(min(p.stat().st_mtime for p in osm)))
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m engine.export", description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, type=Path, help="directory to write the static data into")
    ap.add_argument("--refresh", action="store_true", help="refresh sources before exporting")
    ap.add_argument("--only", choices=["scalers", "power", "utility", "surroundings"], help="refresh just this part")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")
    if args.refresh:
        asyncio.run(_refresh(args.only))
    args.out.mkdir(parents=True, exist_ok=True)
    r = export(args.out)
    print(json.dumps({"out": str(args.out), "public": dc.PUBLIC, **r}))


if __name__ == "__main__":
    main()
