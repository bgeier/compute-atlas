# Quiet launch (#48)

Before anything public: write to Epoch AI, send the site to 10–20 people who know the field and ask
them for corrections, and fix what they find. These are drafts for the owner to edit and send.
Nothing here has been sent. Addresses are placeholders: use the contact route Epoch lists on its
site, and reviewers' own addresses.

Done when Epoch has replied (or two weeks have passed) and the reviewers' corrections are in.

## 1. Email to Epoch AI

**To:** `<Epoch AI data contact>`
**Subject:** A map built on your Frontier Data Centers data, and a question about the campus points

> Hi `<name>`,
>
> I've built Compute Atlas (https://bgeier.github.io/compute-atlas/), an open map of the AI compute
> build-out, and its core is your Frontier Data Centers dataset. Before I share it more widely I
> wanted to show you how it uses your data, and to ask one question about the map points.
>
> **What it does with your data.** Each of the 99 campuses in your dataset gets a page. The page
> shows your owners, users, power, H100-equivalents and capital cost, and your dated timeline,
> with each entry marked the way you mark it: cited, inferred (`**`) or observed from imagery
> (`†`). It links your calculations sheet and the sources you cite. Around that it adds public
> context of our own: EIA power plants within 10 and 50 km, WRI Aqueduct water stress, EPA air
> permits nearby and NO₂ from Sentinel-5P. There's also a page comparing the companies' power
> online at your campuses with their capex and debt from SEC filings. A weekly job refreshes
> everything and publishes a change log.
>
> **How you're credited.** "Epoch AI, Frontier Data Centers (CC BY 4.0)" with a link to
> epoch.ai/data/ai-data-centers appears in the map's footer, on the company page, under every
> campus timeline (with the retrieval date), and in a NOTICE file that ships with each data export
> (https://bgeier.github.io/compute-atlas/data/NOTICE.md). Our own additions are labelled as ours,
> so nobody takes them for your claims. The code is MIT-licensed and open:
> https://github.com/bgeier/compute-atlas.
>
> **The question.** Your CSVs are clearly CC BY 4.0. The campus coordinates and the dated notes
> come from the data embedded in your map page (epoch.ai/data/ai-data-centers/map), because they
> place campuses far better than geocoding the addresses. I'm not sure the license covers that
> page. Are you happy for those points to be republished under the same CC BY terms and credit? Or,
> if you'd rather, would you consider adding latitude and longitude to the published CSVs? I'd
> switch to those right away. If neither works, I'll go back to geocoding.
>
> **Corrections.** When the atlas turns up something that looks wrong in a campus record, would you
> like me to send it to you? Tell me the best way.
>
> I'd value any reaction, critical ones included, before this goes out more widely.
>
> Thanks for publishing this data openly.
>
> `<owner name>`
> `<owner contact>`

Notes for the owner before sending:

- Check the credit line is the same everywhere. The footer and the scalers page say "AI data
  centers" and the dossier and NOTICE say "Frontier Data Centers". Use Epoch's current title in all
  of them.
- If campus pages (`/site/epoch/<slug>/`) are live by then, link one, for example
  https://bgeier.github.io/compute-atlas/site/epoch/anthropic-amazon-new-carlisle/.
- Also tracked in #38. Log the reply (or two weeks with no reply) in #48.

## 2. Note to reviewers

Send to 10–20 people across AI compute, energy and grid, and finance (credit and equity analysts).
Each one gets their own email, not a group list. Pick the line that fits each reader.

**Subject:** Can you find what's wrong with this? (AI data center map, before launch)

> Hi `<name>`,
>
> Before I launch this publicly, I'm asking a few people who know `<AI compute / the grid / the
> hyperscalers' balance sheets>` to look for mistakes:
>
> https://bgeier.github.io/compute-atlas/
>
> It maps the AI campuses Epoch AI tracks, plus OpenStreetMap data centers. Each campus page shows
> Epoch's timeline and its context: power plants nearby, water stress and air permits. A separate
> page compares power coming online with capex and debt from SEC filings.
>
> I'm not after praise. What I need is the things you'd correct: a wrong number, a claim stronger
> than its source, a plant or permit that has nothing to do with the campus, a label that
> misleads, or a missing caveat. Ten minutes on a campus you know well helps most. `<Suggest one:
> e.g. New Carlisle for a grid person, the scalers page for an analyst.>`
>
> Reply here, or open an issue at https://github.com/bgeier/compute-atlas/issues. I'll credit you in
> the change log unless you'd rather I didn't.
>
> Thanks,
> `<owner name>`

Reviewer tracker (fill in; keep personal details out of the repo if it's public):

| # | Field | Sent | Replied | Corrections | Logged |
|---|---|---|---|---|---|
| 1 | AI compute |  |  |  |  |
| 2 | Energy / grid |  |  |  |  |
| 3 | Finance |  |  |  |  |

## 3. Checklist

Before the public launch (#49):

- [ ] Email Epoch (above). Record the date sent.
- [ ] Send the reviewer note to 10–20 people.
- [ ] **Phone check**, on one iOS and one Android phone, in portrait:
  - [ ] the map loads, and the sidebar folds on a narrow screen
  - [ ] tapping a campus opens the dossier, which scrolls and closes
  - [ ] the timeline table and the "Power nearby" tables fit without horizontal page scroll
  - [ ] the scalers page charts and tabs are usable
  - [ ] the footer links (Data licenses, Send a correction, README) work
- [ ] **Slow connection**: in browser dev tools, throttle to "Slow 4G" with the cache disabled:
  - [ ] something useful shows within a few seconds (campuses before the OpenStreetMap sites)
  - [ ] note the transfer size of the first load and of `campuses.json`, `osm.json` and `power.json`
  - [ ] a dossier opens in reasonable time on the throttled connection
- [ ] Campus URLs and link previews work (paste one into a chat app and check the preview card).
- [ ] **Corrections logged**: each reviewer correction is fixed in data or code, and either shows up
      in the weekly change log or is noted in a PR labelled `changelog`. Reply to the reviewer with
      the fix.
- [ ] Epoch has replied, or two weeks have passed. Act on the answer about the map points.
