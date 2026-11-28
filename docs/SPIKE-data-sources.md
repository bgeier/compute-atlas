# Spike: every input to the atlas, and how each one stays current

Status: spike, 28 November 2026. Companion to `docs/PLAN-public.md` (M1–M3) and tracked in its own
GitHub issue (#22). Answers three questions for each input: **who updates it** (a third-party API, a page
we scrape, or a person), **how** (which code or file), and **how often it should run** once the
refresh moves to GitHub Actions (#17).

## The short version

- **Third-party, fetched by code (14 inputs):** Epoch AI's two CSVs and its map page, OpenStreetMap,
  PeeringDB, Nominatim, WRI Aqueduct, EPA ECHO, NASA CMR and OPeNDAP (NO₂), SEC EDGAR (two
  endpoints), Yahoo prices and EIA-860M. Today they refresh inside the engine on a 6-hour check, with a 7-day
  cache. On GitHub Actions they run on a schedule instead (table below).
- **Third-party, loaded by the visitor's browser (3):** EOX Sentinel-2 tiles, Esri imagery and
  Carto's basemap. All three are being replaced for the public site (#11, #12).
- **By hand (9):** the scaler list (`SCALERS`), the scorecard's metric choice, the OSM regions,
  the timeline-basis word list, the company headquarters, the reported users, and the HQ-less
  names, the planned-projects file and the dedup rules. Each lives in code or `engine/data/` and changes through a reviewed PR.
- **Derived (not inputs):** the scorecard, water filter, NO₂ excess, timeline basis marks and
  owner/user lines are computed from the inputs on every export.

## Third-party inputs fetched by code

Cadence today is what the engine does now. Proposed is what the Actions refresh should do.

| Input | What it gives us | Code | Auth | Cadence today | Proposed | Why that cadence | When it breaks |
|---|---|---|---|---|---|---|---|
| Epoch AI data centers CSV | Campuses, owners, users, power, chips, sources | `datacenters._fetch_epoch` | none | weekly (7-day cache) | **weekly** | Epoch updates roughly weekly | Column renames; the export checks (#18) catch a drop in rows |
| Epoch AI timelines CSV | Dated status, MW, H100e, capex, water per campus | `datacenters._fetch_epoch` | none | weekly | **weekly** | Same release as the campuses | Same |
| Epoch AI map page (scraped) | Campus coordinates and per-date notes | `datacenters._fetch_epoch_map` | none | weekly | **weekly** | Same; ask Epoch for a coordinates file so this stops being a scrape | Page layout changes; fall back to Nominatim |
| OpenStreetMap via Overpass | ~5,000 data center sites, operator tags | `datacenters._fetch_osm` | none | each region weekly, 10 s apart | **monthly**, a few regions per weekly run | OSM tags change slowly; Overpass is shared and rate-limited | Overpass busy: keeps the last region cache |
| PeeringDB facilities | ~5,300 colocation sites | `datacenters._fetch_peeringdb` | none | weekly | **local only**; not in the public build | Its AUP forbids passing data on in bulk (#12) | — |
| Nominatim geocoding | Coordinates for campuses not on Epoch's map | `datacenters._geocode_epoch` | none | once per new address | **once per new address** | Addresses don't move; Nominatim forbids bulk use | Rate limit: retries next run |
| WRI Aqueduct 4.0 (Carto SQL) | Basin water stress and risk per campus and per 0.01° cell | `surroundings._water`, `_water_cells` | none | once per new campus or cell | **once per new location; full rerun on a new Aqueduct version** | Baseline data covers 1979–2019 and changes every few years | Carto table renamed |
| EPA ECHO air permits | Permitted air sources within 3 miles of US campuses | `surroundings._air` | none | weekly per campus | **weekly** | New permits are what the change log reports | API slow: keeps last result |
| NASA CMR + GES DISC OPeNDAP | Annual TROPOMI NO₂ around US campuses | `surroundings._no2` | `EARTHDATA_TOKEN` | per new site-year | **monthly check**; new annual file lands around March | One product per year | Token expires every 60 days (#20 reminds) |
| SEC EDGAR companyfacts | Capex, debt, leases, interest, cash flow, shares | `scalers._fetch_sec` | none (declared User-Agent) | weekly | **weekly; daily in filing season** | 10-Qs land in four windows a year | A company changes XBRL tags: the debt-jump check flags it |
| SEC EDGAR submissions | Ticker per company | `scalers._fetch_sec` | none | weekly | **weekly** (with the facts) | Rarely changes | — |
| Yahoo chart endpoint | Share price, for market cap | `scalers._fetch_prices` | none | daily | **local only**; not in the public build | Its terms don't allow republishing (#12) | — |
| EIA-860M generator inventory (xlsx) | Every US generator ≥1 MW, operating and planned, with coordinates; power near each campus | `power.refresh`, read with `engine/xlsx.py` | none | monthly (30-day cache) | **monthly** | EIA publishes monthly; the page lists some months before the file exists, so the code takes the newest link that is a real spreadsheet | Column renames (headers are matched by name) |

## Third-party inputs loaded by the visitor's browser

| Input | Used for | Status for the public site |
|---|---|---|
| EOX Sentinel-2 cloudless tiles (yearly) | "From orbit, year by year" | Replace with our own chips, made **yearly in January plus on each new campus** (#11) |
| Esri World Imagery | Current high-resolution view | Drop (#12) |
| Carto dark basemap | Map background | Switch to OpenFreeMap (#12) |

## Inputs kept by hand

Each changes only through a pull request, so every edit has an author, a date and a review.

| Input | Where | What it holds | How to update | Cadence |
|---|---|---|---|---|
| Scaler list | `engine/scalers.py` `SCALERS` | Which companies the growth panel and scorecard cover, their SEC CIK, and which Epoch owner/user names count for each | Add or edit an entry; find the CIK on EDGAR; check the Epoch name spelling | **When a company newly appears as an Epoch owner with 2+ campuses, or lists publicly**; review quarterly |
| Scorecard metrics | `engine/scalers.py` `FAMILIES`, `CONTEXT` | Which metrics are scored and which are context only | Methodology change: PR plus a note on the methodology page (M4) | **Only on purpose**, announced in the change log |
| OSM regions | `engine/datacenters.py` `OSM_REGIONS` | Bounding boxes queried from Overpass | Edit when a region times out or coverage is missing | As needed |
| Timeline basis words | `engine/datacenters.py` `_INFERRED` | Words that mark an Epoch entry as inferred (`**`) | Add a word when a review finds a mislabelled entry | As needed; spot-check 20 entries a quarter |
| Company headquarters and parents | Wikidata (`engine/companies.py`), overrides in `engine/data/companies.json` | HQ (P159) and parent (P749 / P127) per owner, user and OSM operator, for the links overlay | Weekly from Wikidata; add an override (or a `qid`) when the export reports a company under `no_hq` | **Weekly check of `no_hq`** |
| Reported users | `engine/data/reported_users.json` | Users Epoch doesn't list, with evidence, note, sources, date | Research, cite only pages read, PR; candidates proposed automatically (#21) | **Weekly review of proposed candidates**; re-check each entry every 90 days |
| Planned projects | `engine/data/planned.json` | Projects Epoch doesn't track yet: developer, location, MW announced, stage, sources | Research or accept candidates from the weekly PR (#25, #21); drop an entry once Epoch tracks it | **Weekly review of candidates**; re-check stage every 60 days |
| Dedup rules | `engine/dedup.py` | Distances and company aliases that fold OSM buildings into Epoch campuses | Add an alias when a spot check finds a missed or wrong match | Spot-check 20 campuses a quarter |
| Scaler name mapping | `engine/scalers.py` (owners, users per scaler) | e.g. Alphabet ↔ Google, SpaceX / xAI ↔ SpaceXAI | Edit with the scaler list | With the scaler list |

What a person must do on a schedule, once M3 is done:
- **Weekly (about 15 minutes):** read the refresh issue if one opened (#20); review the proposed
  connections PR (#21); add any `no_hq` company.
- **Every 60 days:** renew the Earthdata token (the workflow opens an issue 10 days before).
- **Quarterly:** check the scaler list against Epoch's owners; re-read reported users older than
  90 days; spot-check timeline basis marks.
- **Yearly:** confirm the new NO₂ annual file and the new imagery year landed; check whether WRI
  has released a new Aqueduct version.

## Derived data (recomputed on every export, nothing to update)

- Timeline basis (`cited`, `inferred`, `observed`, projected) from Epoch's text.
- Water stress per site, from the cached Aqueduct cells.
- NO₂ excess (3 km mean against a 15–30 km ring) per campus and year.
- Scaler quarters, TTM ratios and the rank-product scorecard.
- Owner/user lines and their strength.
- OSM sites folded into Epoch campuses, and OSM sites mapped twice (`engine/dedup.py`).
- Power near each US campus, by fuel, from the cached EIA plants.
- The weekly change log (#19).

## Open questions

1. Will Epoch publish coordinates and notes as a file, so the map-page scrape can go? (Ask with the
   credit request, M1.)
2. Is ArusGrid's tenant data licensed for reuse, or only for linking? Linking is safe today.
3. Should PeeringDB come back with written permission, or stay local only?
