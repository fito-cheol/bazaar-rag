# Photo workflow — what the LLM does, and what it does NOT do

User rule (2026-12-10): LLM should only parse the screenshot into item info and deliver the result. It should NOT re-decide the build from scratch every time with free-form reasoning.

## Step 1 — LLM only: parse the photo

Output a board JSON, same shape as `runs/2026-12-10-stelle-day5-board.json`:
- hero, day, level, prestige, health, gold
- board left to right: slot, name, confidence (high/medium/low), cooldown / damage / shield as read
- UNKNOWN if the art is not legible — do not guess a name. Mark confidence low and ask for a tap close-up next time.

## Step 2 — Script only: score builds deterministically

Current scorer is v3 (v1 kept for reference, v2 is the base of v3):

`python3 scripts/score_builds_v3.py --board-file runs/<date>-<hero>-day<N>-board.json`

v3 = v2 + space_fit + economy_fit + merchant_fit + enchant_fit
- space: -0.2 per missing Large core item when the board already holds a Large item that must be sold to fit it. Size unknown = 0, flagged, never assumed.
- economy: -0.3 if the sum of KNOWN lowest-tier buy prices of missing core items > gold + income*(online_day-day). Unknown prices are excluded and listed, never invented.
- merchant: Cruise Ship +0.3 (all 3 core in Cobweb's Slow pool), Stellar Swallowtail +0.1 (16 known merchants).
- enchant: +0.2 if best enchant is known with >=10 runs (Cruise Ship Restorative, 12 runs).

v2 (in `score_builds_v2.py`): shrunk avg wins (Bayesian, hero baseline 5.37, k=10) + timing + weighted owned + adjacency − missing − tiered off-hero − urgency.
v1 (in `score_builds.py`): score = avg_wins + popularity_bonus + owned_bonus - off_hero_penalty

Data: `data/builds.json` — BazaarHub comps, avg wins, 10-win rate, runs, core/flex items with origin hero and card image URL.

Score = avg_wins + popularity_bonus + owned_bonus - off_hero_penalty
- popularity: +0.5 if runs>=30, +0.3 if runs>=20. Popularity matters because a build that many people actually complete is a build whose items are findable.
- owned: +0.4 per core item already on board.
- off-hero: -1.2 per core item from another hero (not Common), -0.6 per flex off-hero item. Off-hero items only appear via Partner Portal / specific merchants / events, so they are much harder to get. A build that needs 2+ off-hero core pieces is almost never worth chasing, however high its paper win rate is.

## Step 3 — Deliver with card images

Shopping list is delivered as card art, not just names, so the user can recognise the item in the shop.
- Image source: BazaarHub CDN URLs in `data/builds.json` (verified from BazaarHub comp pages).
- Known gap 2026-12-10: in the chat widget checker, Cruise Ship / Inertial Dampener / Fire Hose images failed to download (HTTP 200 on direct fetch, but widget checker reported unavailable), while Weather Machine / Flare Gun / Stellar Swallowtail loaded. Until that is fixed, deliver those three as links to their BazaarHub / BazaarDB pages, where the art shows. Do not ship a widget with blank cards.
- Next fix: cache card art locally (via browser download, not exec curl) into `cards/` and serve from there.

## Update cadence

- After each patch, refresh `data/builds.json` from BazaarHub comps (avg wins, runs, 10-win rate). Do not carry old numbers forward.
- After each photo run, save the board JSON + the script output in `runs/`.
