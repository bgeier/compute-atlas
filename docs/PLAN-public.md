# compute-atlas: plan for a public site

Status: draft, November 2026. Builds on `docs/SPEC-poc.md` (what exists) and issue #1 (intent).
Tracked on GitHub as one north star issue and one issue per milestone (M1–M7 below).

## North star

A free, trusted public atlas of the AI compute build-out: **where it is, how fast it is going up,
what it asks of local water and air, and how much of it is paid for with debt.** Refreshed weekly,
summarized monthly, every number traceable to a public source.

How we'll know it's working, 6 months after launch:

| Measure | Target |
|---|---|
| Data freshness | No source more than 8 days stale (SEC: within 7 days of a filing) |
| Monthly report subscribers | 1,000 |
| Returning visitors | 25% of monthly visitors |
| Citations | Cited or linked by 3+ news outlets, newsletters or papers |
| Donations | Cover hosting (about $10–30 a month) |
| Corrections | Every reported error answered within 7 days |

## What changes from the PoC

The PoC is a local tool on top of a forecasting app. A public site needs a smaller surface:

- **Static, read-only site.** Precompute everything into JSON and pre-render pages; no public engine.
  The FastAPI engine has no auth and runs Pythia's forecasting and LLM calls, so it stays private
  (or runs only as the refresh job). Pythia's oracle, chat and feeds are not part of the public site.
- **Pages search engines can read.** `/atlas` is a client-rendered map. Add server-rendered pages:
  one per campus (`/site/stargate-abilene`), per company (`/company/meta`), the scorecard, the monthly
  reports and a methodology page.
- **Smaller payloads.** `/datacenters` is 2.7 MB of uncompressed GeoJSON. Serve it gzipped and split
  (campuses first, OSM by region), so a first visit is about 1 MB.
- **Sources we're allowed to republish** (see Legal).

## Architecture on Google Cloud

```text
Cloud Scheduler ──weekly / on SEC filing days──▶ Cloud Run Job "refresh"
   (engine/datacenters.py, surroundings.py, scalers.py; snapshots + diff)
        │ writes JSON, campus image chips, change log
        ▼
Cloud Storage bucket (versioned snapshots) ──▶ static build (Next export) ──▶ Firebase Hosting (CDN)
                                                       ▲
                                     Cloud Build on push to main / after each refresh
Email: monthly report via a newsletter service (Buttondown or similar), archive pages on the site
```

- Basemap: switch from Carto (now needs an API key, and has usage tiers) to **OpenFreeMap** or a
  self-hosted Protomaps PMTiles extract.
- Imagery: replace live EOX and Esri tiles with **precomputed yearly Sentinel-2 chips per campus**,
  made from Copernicus data (free with attribution), and stored in the bucket. About 100 campuses ×
  9 years × ~100 KB is under 100 MB.

## Cost on Google Cloud (per two weeks)

Prices from Google's published rates (Cloud Run: 180k vCPU-s, 360k GiB-s and 2M requests free per
month; hosting egress about $0.15/GB after 10 GB/month). Check with the pricing calculator before
launch; set a budget alert at $25/month.

| Item | Quiet (2k visits) | Steady (25k visits) | Viral day (+200k visits) |
|---|---|---|---|
| Hosting egress (~1 MB/visit) | $0 (free tier) | ~$3 | +~$30 one-off |
| Cloud Run refresh job (2 runs, ~30 min) | $0 (free tier) | $0 | $0 |
| Cloud Scheduler (≤3 jobs) | $0 | $0 | $0 |
| Cloud Storage (snapshots, chips, ~5 GB) | ~$0.10 | ~$0.10 | ~$0.10 |
| Artifact Registry (images) | ~$0.05 | ~$0.05 | ~$0.05 |
| Domain (~$12/yr) | ~$0.50 | ~$0.50 | ~$0.50 |
| Email service | $0 (free tier) | ~$4.50 | — |
| Claude Haiku for report drafts (optional) | <$0.05 | <$0.05 | — |
| **Total per two weeks** | **~$1** | **~$8** | **+~$30 per spike** |

The money risk isn't Google; it's licensed tiles. Using Carto, Esri or EOX tiles at scale could cost
$500+/month or need a license, which is why imagery and basemap move to our own files.

## Keeping the data fresh

| Source | Changes | Refresh | What can break |
|---|---|---|---|
| Epoch AI campuses + timelines (CSV) | Weekly | Weekly | Column renames |
| Epoch map page (points, notes) | Weekly | Weekly | Page layout (it's scraped); ask Epoch for a feed |
| OpenStreetMap (Overpass) | Continuous | Monthly, region by region | Overpass capacity |
| SEC filings (capex, debt, cash flow) | Quarterly | Daily in filing season, else weekly | Companies switching XBRL tags |
| EPA ECHO air permits | Weekly | Weekly | — |
| WRI Aqueduct water stress | Every few years | On new version | Carto table names |
| NASA HAQAST NO2 (annual) | Yearly (~March) | Monthly check | Earthdata token expiry (60 days) |
| Sentinel-2 yearly chips | Yearly | Yearly, plus new campuses | — |

Also needed:
- **Snapshots and a change log.** Keep every refresh in a versioned bucket and diff it: new campuses,
  status changes, MW online, new permits, scorecard moves. This feeds the monthly report and a
  "What changed" page.
- **Checks before publishing.** Row counts, no campus moving more than 5 km, debt series without jumps
  over 50% unless a filing says so, and a refresh that fails keeps the last good data.
- **Alerts** when a source fails twice in a row, and a reminder to renew the Earthdata token.
- **A small manual queue:** new scalers and owner names, ticker changes, reader corrections.

## Why people come back and share

- **The monthly report** (email plus a page on the site): what came online, what broke ground, who
  borrowed how much, scorecard moves, and one before/after image of the month. Short, one chart,
  every number linked.
- **Shareable pages:** a permalink per campus and company, with a social card that shows the campus's
  before/after imagery and its MW.
- **Before/after slider** on each campus: the most shareable thing on the site.
- **Follow a campus or company** and get an email when it changes status or files.
- **Quarterly scorecard** timed to earnings season, with methodology and the ranks behind it.
- **Downloads:** CSV/JSON of the joined dataset, with a Zenodo DOI per quarterly snapshot so
  researchers can cite it. RSS for the change log.

### The monthly report

1. Headline: GW online across tracked campuses, change from last month.
2. New and changed campuses (status, MW, owner), with images.
3. Money: new debt and capex from filings this month; scorecard changes.
4. Siting: new campuses in high water-stress basins; new air permits near campuses.
5. One chart, one image, three links. Plain text alternative. Unsubscribe link and postal address.

## Donations

- A `/support` page: what it costs to run (live numbers from the budget), what donations pay for
  (hosting, imagery processing, time), and what they don't buy (no influence on rankings, no ads).
- GitHub Sponsors (no fees for individuals) plus one card option (Ko-fi or Stripe Payment Link).
- Say clearly that donations aren't tax-deductible, unless the project later joins a fiscal sponsor.
- No perks that make the site commercial, because several sources allow non-commercial use only.

## Legal

Not legal advice; the items marked **blocker** should be settled before launch.

| Topic | Issue | Plan |
|---|---|---|
| Code | Pythia and Osiris are MIT | Keep both copyright notices; ours MIT |
| **PeeringDB** (blocker) | AUP forbids passing data on in bulk without approval, and commercial use | Drop the layer at launch, or get written permission |
| **Yahoo Finance prices** (blocker) | Unofficial endpoint; its terms don't allow republishing | Drop market cap from the public site, or license a price feed |
| **EOX Sentinel-2 cloudless** (blocker) | Free tiles are CC BY-NC-SA, non-commercial; commercial use needs a license | Use our own Copernicus chips, or get EOX's written OK for a donation-funded, ad-free site |
| **Esri World Imagery** (blocker) | Keyless use in non-Esri apps is restricted; needs an ArcGIS account and limits | Drop, or use an ArcGIS Location Platform key within its free tier |
| Carto basemap | Needs a key; free tiers cap tile requests | Switch to OpenFreeMap / Protomaps |
| Epoch AI | Data is CC-BY 4.0; the map page is scraped | Credit on every page; ask Epoch for coordinates or permission |
| OpenStreetMap | ODbL: attribution; derived databases we distribute stay ODbL | Credit; license OSM-derived downloads under ODbL |
| SEC EDGAR | Public; fair-access rules ask for a declared User-Agent with contact | Use a project contact address; stay under 10 requests/s |
| NASA / Copernicus | Free; GES DISC asks for the dataset citation with "Copernicus Sentinel data processed by ESA" | Keep the citation (doi:10.5067/ACADNS5UBWPQ) |
| WRI Aqueduct, EPA ECHO, Nominatim | CC-BY; public; Nominatim forbids heavy use | Precompute everything; never geocode per visitor |
| Statements about companies | Rankings of named companies can read as accusations | Neutral wording ("funding strain", not "toxic"), sources and methodology on every claim, a corrections process, "not investment advice" |
| Privacy | Email list (CAN-SPAM, GDPR for EU readers) | Double opt-in, unsubscribe, postal address, privacy policy, cookieless analytics |
| Critical infrastructure | Mapping data centers | Only data already public (OSM, filings, Epoch); no site security details |
| Donations | Personal income; not tax-deductible | Say so; consider a fiscal sponsor later |

## Audiences

1. **Energy and grid people:** utility planners, ISO analysts, energy consultants and researchers.
2. **Investors and credit analysts** following hyperscaler capex and debt, and neoclouds like CoreWeave.
3. **Journalists:** tech, climate, energy and local reporters (data center fights are local stories).
4. **Communities and advocates** near proposed campuses: water, air permits, power.
5. **AI policy and research:** compute governance, AI economics, Epoch's own readers.
6. **Curious public** drawn in by satellite before/after images.

## Expectations

Honest ranges for a niche data site with no budget:

- **Launch month:** a Show HN or a widely shared post can bring 10k–50k visits in a few days; without
  one, expect a few hundred.
- **Steady state after 6 months:** 3k–15k visits a month, mostly from search on campus names,
  newsletters and journalists; returning readers come through the monthly report.
- **Subscribers:** 1–3% of engaged visitors; 300–1,500 in the first year.
- **Donations:** typically 0.05–0.2% of visitors give, most $5–25. Expect $20–150 a month: enough for
  hosting, not for time. Bigger support would come from a grant or a sponsor (foundations funding
  energy or AI-governance research), which a citable dataset makes possible.

## Getting it in front of people

- **GitHub:** public repo with a clear README, screenshots, the methodology, a data dictionary and
  quarterly releases. Topics: `data-centers`, `ai-compute`, `satellite-imagery`, `open-data`.
- **Paper (arXiv):** a dataset and methods paper: building the atlas, the before/after imagery, the
  scorecard method and its limits, and findings (for example, no detectable NO2 change at most
  campuses at 1 km). Category cs.CY with a cross-list to econ.GN. A first-time submitter needs an
  endorsement from someone who has published in that category. Pair it with a Zenodo DOI.
- **LinkedIn and Bluesky/X:** one chart or before/after image per post, from the monthly report. Credit
  and tag Epoch AI and the reporters who cover this.
- **Direct outreach:** Epoch AI (credit, possible feed), energy and AI newsletters, data-center trade
  press, local reporters near new campuses, environmental law groups following permits.
- **Communities:** Show HN, r/dataisbeautiful, r/energy, r/datacenter, with the most striking image.

### Search

Ranking first for "data center" isn't realistic: that term belongs to Wikipedia, vendors and
operators. Aim for long-tail searches where this site can be the best answer:

- Campus names ("Stargate Abilene", "Meta Hyperion", "Colossus 2 satellite"), one page each.
- "AI data center map", "data centers in water-stressed areas", "hyperscaler capex vs debt".
- Company pages ("Meta data centers", "CoreWeave debt").

How: server-rendered pages with unique titles and descriptions, schema.org `Place` and `Dataset`
markup (also gets the data into Google Dataset Search), a sitemap, fast pages, Search Console, and
links from news, newsletters and the paper.

## Milestones

| # | Milestone | Done when |
|---|---|---|
| M1 | Sources cleared for public use | Every source on the site is licensed for it; blockers above resolved |
| M2 | Static site on Google Cloud | Pre-rendered site on Firebase Hosting, refresh job on schedule, budget alerts |
| M3 | Fresh data and a change log | Weekly refresh with checks, versioned snapshots, a diff the report can use |
| M4 | Trust pages | Methodology, sources and credits, corrections, terms, privacy, disclaimers |
| M5 | Reasons to return and share | Monthly report, campus and company pages, before/after slider, follow alerts, downloads |
| M6 | Donations | `/support` page with costs, GitHub Sponsors and a card option |
| M7 | Launch and outreach | Search setup, Show HN, outreach list worked, arXiv paper submitted |

Order: M1 and M2 first (nothing goes public without them), then M3 and M4, then M5 and M6, then M7.
