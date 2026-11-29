# Reporter kit (#51)

Every campus is a local story about power, water and land. This page explains what a Compute Atlas
campus page shows, how to cite it, and gives a pitch template. The campuses most likely to interest
local readers are in [`local-interest.md`](local-interest.md), which `scripts/local_interest.py`
generates from the published data.

Campus pages: `https://bgeier.github.io/compute-atlas/site/<source>/<slug>/`, for example
https://bgeier.github.io/compute-atlas/site/epoch/anthropic-amazon-new-carlisle/. The raw data for
the same campus is at `https://bgeier.github.io/compute-atlas/data/sites/<source>/<slug>.json`.

## What a campus page shows

### AI campuses from Epoch AI (`site/epoch/...`)

About 100 frontier AI campuses (99 in the export of 2026-11-29).

- **The campus:** owner, users and investors, each with Epoch's confidence (confident, likely,
  speculative); address; current power (MW), H100-equivalents and capital cost (Epoch estimates);
  chips; project name.
- **Timeline (Epoch AI):** dated entries from land clearing to operation, each with the power, compute,
  cost and, where Epoch estimates it, water use. Each entry has a mark:
  - no mark: **cited**, meaning the linked source says it;
  - `**` **inferred**: Epoch's judgment from several signals (imagery, filings, posts), not a reported
    fact;
  - `†` **observed**: Epoch's own reading, usually of satellite imagery on that date, with no source
    linked;
  - *italic*: **projected**, dated after today.
- **Water:** the basin's water stress, depletion and drought risk from WRI Aqueduct 4.0. This describes
  the basin over 1979–2019, mostly before the campus existed, not the campus's own effect.
- **Air permits within 3 miles** (US): facilities in EPA ECHO, with class (major or minor source),
  status and compliance. On-site turbines and backup generators are usually permitted under the
  campus's or a power company's name.
- **NO₂ from orbit** (continental US): yearly NO₂ at the campus against a 15–30 km ring, from
  Sentinel-5P. Roads and industry nearby also count.
- **Power nearby** (US): EIA-860M generators within 10 and 50 km by fuel, planned generators within
  50 km, and plants within 3 km with the year they came online. A plant is flagged "possibly built for
  the campus" only when its timing or name matches. That is not evidence of a supply contract. A large
  campus draws from the regional grid, so nearby generation is context, not its supply.
- **Utilities** (US, in the data file): the utilities EIA-861 lists for the county, with their
  average commercial and industrial prices. Which one serves the campus isn't known from county data.
- **Sources:** Epoch's sources for the campus and its calculations sheet.

### Pipeline projects (`site/planned/...`)

Big announced projects that Epoch doesn't track yet (10 in the current export). Each has a
developer, announced power, stage (announced, under construction, stalled...) with a date, a note
and the sources it rests on. The location is often city-level; the page says so. This is the
atlas's own research, so anything unconfirmed says "reported".

### Other data centers (OpenStreetMap, PeeringDB)

These are map points with no dossier: name, operator and coordinates as mapped, and a link to the
source record. Treat them as leads, not facts.

### Reported users

Some campuses list users that aren't in Epoch's data, researched by the atlas from linked sources.
Each one carries its evidence (confirmed, reported, speculative), and "denied by the operator" where
that applies. Don't report a "reported" user as fact without your own confirmation.

## How to cite it

Cite the original source for a fact wherever you can. The campus page links it. When you use the
atlas's compilation:

> Compute Atlas (bgeier.github.io/compute-atlas), compiled from Epoch AI's Frontier Data Centers
> data (CC BY 4.0), US Energy Information Administration, EPA ECHO and WRI Aqueduct. Retrieved
> `<date>`.

For figures:

- **Power, H100-equivalents, capital cost, timeline:** "according to estimates by Epoch AI".
  Inferred and observed entries are Epoch's judgment or reading of imagery, so say so ("Epoch AI
  estimates from satellite imagery that..."). Projected dates are forecasts.
- **Power plants:** "EIA data shows a 780 MW gas plant 2.3 km from the campus". Not "the campus is
  powered by".
- **Water stress:** "the campus sits in a basin that WRI's Aqueduct rates as high water stress". Not
  "the campus is draining".
- **Air permits:** name the permit holder and class as EPA lists them, and check the ECHO facility
  report (linked from the page) before reporting a violation.

Epoch's data is CC BY 4.0, so credit "Epoch AI". The atlas's code is MIT. Corrections go to
https://github.com/bgeier/compute-atlas/issues (a better source is the most useful thing to send).
Nothing on the site is investment advice.

## Pitch template

Keep it short and lead with the local fact. One campus, one link. Fill the brackets from the
campus's row in `local-interest.md` and check every number on the page before sending.

> **Subject:** `<Campus>` in `<town>`: `<the one local fact, e.g. "2,310 MW planned, 2.3 km from a 780 MW gas plant">`
>
> Hi `<name>`,
>
> I run Compute Atlas, an open map of AI data centers built on Epoch AI's research data. The
> `<campus>` campus in `<town>, <county>` is one of the largest it tracks:
>
> - `<power now and planned, with Epoch's basis, e.g. "Epoch AI estimates 1,037 MW today and projects 2,310 MW by March 2028, based on an air permit filed in May 2026">`
> - `<the power or water fact, e.g. "EIA lists 1,996 MW of gas within 50 km, and 150 MW of new solar planned">`
> - `<the permit or status fact, if any>`
>
> The campus page has the dated timeline, each entry marked as cited, inferred or observed from
> imagery, plus the sources behind it: `<campus URL>`
>
> Everything is public data and free to use with credit. I'm happy to explain how any number was
> made, and to hear about anything that's wrong.
>
> `<owner name>`

Don't attach the data and don't speculate in the pitch. Send one pitch per outlet, and don't follow
up more than once. Track who was contacted and any replies in #51.
