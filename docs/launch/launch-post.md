# Launch post (#49)

Lead with one story and link the map at the end. Drafts only; the owner posts them by hand once
the quiet launch (#48), campus URLs, link previews and analytics are done.

## The lead finding: Anthropic-Amazon New Carlisle, Indiana

Source: `sites/epoch/anthropic-amazon-new-carlisle.json` in the export of 2026-11-29 (Epoch AI data
retrieved 2026-11-28). Campus page:
https://bgeier.github.io/compute-atlas/site/epoch/anthropic-amazon-new-carlisle/

Why this one: it's the biggest campus whose timeline runs from bare land to about 1 GW, almost all
of it dated from imagery. It's unusually well evidenced (one cited CEO statement, a calculations
sheet, air permits). And the power around it makes a story that needs no contested claim. Don't
lead with the reported ByteDance links to Johor campuses.

Facts, all from the dossier (marks as in the data: cited = a linked source, `**` inferred = Epoch's
judgment, `†` observed = Epoch's reading of imagery, no source linked):

| What | Value | Basis |
|---|---|---|
| Owner / user | Amazon (confident) / Anthropic (confident); Project Rainier; Trainium2 chips | Epoch |
| Address | 55001 Larrison Blvd, New Carlisle, IN 46552 (St. Joseph County) | Epoch |
| Power, current | **1,037 MW** | Epoch estimate (headline figure) |
| H100-equivalents | **about 818,000** (818,428) | Epoch estimate |
| Capital cost | **$39.3B** (2025 USD) | Epoch estimate |
| 2024-02-09 | Land clearing begins in the northern section | observed `†` |
| 2024-06-10 | Land clearing begins in the southern section | observed `†` |
| 2025-05-10 | Roof complete on building 11 | observed `†` |
| 2025-06-23 | Buildings 1–7 operational; 478 MW facility power (398 MW IT) | inferred `**` |
| 2025-10-17 | AWS CEO: about 500,000 Trainium2 chips running in Indiana (fits buildings 1–7) | cited (interview) |
| 2025-12-23 | Buildings 8–11 operational; 751 MW | observed `†` |
| 2026-03-23 | Buildings 12–16 operational; 1,092 MW | inferred `**` |
| 2026-10-19 | Buildings 17–18 operational; 1,244 MW facility (1,037 MW IT); water 21 million gal/day | inferred `**` |
| 2028-03-17 (projected) | Buildings 19–32; 2,310 MW, from an air permit filed May 2026; 1.75M H100e | inferred `**`, projected |
| Adjacent plant | St Joseph Energy Center, gas, 780 MW, 2.3 km, online 2018: **predates the campus** (work began 2024) and likely sells into the regional grid | EIA-860M |
| Within 10 km | gas 780 MW, solar 155 MW | EIA-860M |
| Within 50 km | nuclear 2,285 MW, gas 1,996 MW, coal 540 MW, solar 186 MW | EIA-860M |
| Planned within 50 km | 150 MW (Gemstone Solar, 2028, 42.6 km) | EIA-860M |
| Water | basin stress **High (40–80%)**, depletion Low–Medium, drought risk Medium | WRI Aqueduct 4.0 |
| Air permits within 3 mi | 8 facilities; 2 are Amazon Data Services, both "Major Emissions" | EPA ECHO |
| Atlas totals | 109 campuses with dossiers (99 Epoch, 10 researched pipeline), 11.8 GW operational, 16.17M H100e; 4,767 OpenStreetMap sites | export 2026-11-29 |

Three things to get right in the copy:

- **1,037 vs 1,244 MW.** The dossier's headline "Power" is Epoch's current figure, 1,037 MW. That
  equals the IT power of the latest timeline entry; the timeline's MW column shows *facility*
  power, 1,244 MW for the same date. Say "about 1 GW" in the lead and keep the two apart in the
  details. Check with Epoch which one their headline is before quoting either as "the" number.
- **The gas plant is context, not supply.** St Joseph Energy Center came online in 2018, six years
  before work on the campus began; the site itself says it "predates the campus; likely sells into
  the regional grid". Don't imply it was built for Amazon.
- The atlas has **no satellite images of its own yet** (Sentinel-2 chips are #11). "Observed"
  entries are Epoch's readings of imagery, so credit Epoch for them and don't post imagery as ours.

## Thread (X, Bluesky; LinkedIn as one post)

Each post is 280 characters or fewer (counted with the link as written). Screenshot notes are for
the owner and aren't part of the text.

**1/**
> Outside New Carlisle, Indiana, Amazon has built an AI campus for Anthropic that Epoch AI now puts at about 1 GW and 818,000 H100-equivalents. Nearly every step is dated, and each is marked as observed from imagery, inferred, or cited. A thread:

*Screenshot: the New Carlisle dossier header (Owner, Users, Power, H100 equivalents, Capital cost)
next to the map zoomed to northern Indiana.*

**2/**
> Feb 2024: land clearing starts in the north. June: the south. May 2025: roof done on building 11. All three are Epoch's readings of satellite imagery. By June 2025 Epoch infers buildings 1–7 are running: 478 MW at the facility.

*Screenshot: "Timeline (Epoch AI)" table, first five rows, with the † and \*\* marks visible.*

**3/**
> Oct 2025 brings the one cited fact: AWS's CEO says about 500,000 Trainium2 chips are running in Indiana, which fits buildings 1–7. Dec 2025: buildings 8–11 (observed), 751 MW. Mar 2026: buildings 12–16 (inferred), 1,092 MW.

*Screenshot: the timeline power chart above the table.*

**4/**
> Oct 2026: buildings 17–18 (inferred), 1,244 MW at the facility and an estimated 21 million gallons of water a day. Projected for Mar 2028: buildings 19–32 and 2,310 MW, sized from an air permit filed in May 2026.

*Screenshot: the last timeline rows, including the italic projected 2028 entry and its note.*

**5/**
> The power around it, from EIA: a 780 MW gas plant 2.3 km away, online since 2018, so it predates the campus and likely sells into the grid. Within 50 km: 2,285 MW nuclear, 1,996 MW gas, 540 MW coal.

*Screenshot: "Power nearby" section, plus the map with "Power plants (US, 20 MW+)" switched on
around the campus.*

**6/**
> Water and air: the campus sits in a basin WRI Aqueduct rates High stress (40–80%). EPA lists two major-source air permits under Amazon Data Services within 3 miles; on-site generators are usually permitted this way.

*Screenshot: the "Water" and "Air permits within 3 miles" sections of the dossier.*

**7/**
> New Carlisle is one of 109 campuses on Compute Atlas, built on Epoch AI's data (CC BY) plus EIA, EPA, WRI, SEC and OpenStreetMap. Every claim links a source; unconfirmed ones say "reported". Data and code are open. Corrections welcome: https://bgeier.github.io/compute-atlas/

*Screenshot: the world map with campuses sized by power.*

Tag Epoch AI on posts 1 and 7 (#49 plan: credit and tag Epoch). On Bluesky the limit is 300
characters, so the same text fits.

**LinkedIn (one post):** posts 1–6 joined into paragraphs, with three or four images (dossier
header, timeline chart, power nearby, world map), and post 7 as the closing paragraph with the link.

## Show HN

**Title** (≤80 characters):

> Show HN: Compute Atlas – a sourced map of AI data centers and the power nearby

**URL:** https://bgeier.github.io/compute-atlas/

**Text:**

> Compute Atlas is a map of the AI compute build-out. It has 109 AI campuses with a page each, and
> about 4,800 other data centers from OpenStreetMap.
>
> The core is Epoch AI's Frontier Data Centers dataset (CC BY 4.0): owners, users, power,
> H100-equivalents, capital cost and a dated timeline per campus. Around each campus the atlas adds
> public context: power plants within 10 and 50 km (EIA-860M), basin water stress (WRI Aqueduct),
> air permits nearby (EPA ECHO), NO₂ from Sentinel-5P, and the local utilities (EIA-861). A
> second page compares each company's power online at these campuses with its capex, debt and
> leases from SEC filings.
>
> Example: Anthropic-Amazon New Carlisle, Indiana. Land clearing begins in Feb 2024. Epoch puts it
> at about 1 GW now and projects 2,310 MW by 2028 from a new air permit:
> https://bgeier.github.io/compute-atlas/site/epoch/anthropic-amazon-new-carlisle/
>
> How claims are marked: every timeline entry keeps Epoch's basis. Cited means a linked source,
> `**` means inferred (Epoch's judgment) and `†` means observed (usually imagery, no source
> linked). Company links we researched ourselves say "reported" and cite their sources; where an
> operator denies one, the atlas says so. A plant next to a campus is flagged "possibly built for
> the campus" only on a timing or name match, which is not evidence of a contract.
>
> It's a static site, refreshed weekly by a GitHub Action that publishes a change log (JSON and
> RSS). The data is on the repo's `data` branch, under each source's license. The code is MIT:
> https://github.com/bgeier/compute-atlas
>
> Limits: it only covers the campuses Epoch tracks plus a few researched pipeline projects, the
> nearby generation is context rather than a campus's supply, and there are no satellite images of
> our own yet. Corrections with a better source are very welcome.

## Reddit

Read each sub's rules the day you post; they change. Known ones: r/dataisbeautiful wants `[OC]` in
the title only for your own visualization, and the author must comment with the data source and
tools. The energy subs generally want a discussion angle, not a bare link.

**r/dataisbeautiful** (image post: the New Carlisle timeline chart, or the map with power plants):

> **Title:** [OC] One AI campus in Indiana went from land clearing to about 1 GW in under three years, per Epoch AI's dated timeline
>
> **Source comment:** Data: Epoch AI, Frontier Data Centers (CC BY 4.0), each timeline entry marked
> observed (imagery), inferred or cited; power plants from EIA-860M. Tools: Python for the data
> pipeline, React and MapLibre for the site. Interactive version and the other 108 campuses:
> https://bgeier.github.io/compute-atlas/ (data and code open).

**r/energy, r/datacenter** (link post to the New Carlisle page):

> **Title:** Mapping 109 AI data center campuses against the power plants, water stress and air permits around them
>
> **Body:** I built an open map of the AI campuses Epoch AI tracks. Each one shows EIA plants
> within 10 and 50 km, WRI basin water stress and EPA air permits nearby. Example: New Carlisle,
> Indiana, which Epoch puts at about 1 GW now and 2,310 MW projected by 2028. It sits 2.3 km from
> a 780 MW gas plant that predates it, with 2,285 MW of nuclear within 50 km. Grid people: what's
> wrong or missing? https://bgeier.github.io/compute-atlas/site/epoch/anthropic-amazon-new-carlisle/

## Newsletters and outlets covering AI compute and energy

Names only. Find each one's own tip or pitch route; don't guess addresses. Send one personal note
each, with the New Carlisle page and the one finding that fits that outlet's beat.

| Type | Examples | Angle |
|---|---|---|
| AI compute and data (the data's source) | Epoch AI's own newsletter and Data Insights | credit first; they may share it |
| AI industry and policy newsletters | Import AI, Transformer, Interconnects, ChinaTalk | compute build-out, open data |
| Semiconductor and infrastructure analysis | SemiAnalysis, Fabricated Knowledge | campus-level power, H100e, timelines |
| Climate and energy news | Heatmap, Canary Media, Latitude Media, Volts | gas, nuclear and water near campuses |
| Utility and grid trade press | Utility Dive, E&E News, RTO Insider, Grid Status (blog) | load growth, planned generation within 50 km |
| Data-center trade press | DatacenterDynamics (DCD), Data Center Frontier, Data Center Knowledge | the map itself; weekly change log |
| Finance and credit | analysts' newsletters on hyperscaler capex and neocloud debt | the scalers page: MW added per $10B borrowed |
| Local and regional papers | see `local-interest.md` and `reporter-kit.md` | the campus in their county |
