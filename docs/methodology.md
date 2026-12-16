# Methodology — archetype-overlap build guide

Clone this repo and you can continue the work anywhere. Season 20 / Patch 20.3 baseline.

## Principle

Do not rank builds by average wins alone. A forcing ("대깨") route needs
**archetype-axis overlap**: builds sharing 1–2 archetype tags (Relic, Burn,
Poison, Weapon, Crit, Flying, Lifesteal, Slow, Tempo, Instrument, Haste)
share early-pick items, so early buys stay useful whichever core appears.
Item-name overlap without archetype overlap is weak; archetype overlap is
what makes pivots cheap.

## Data sources and rules

- BazaarHub comp pages (`bazaarhub.gg/meta/comps?hero=<hero>` and
  `/meta/<hero>/<comp>`): avg wins, 10-win rate, runs, core/flex items.
  Numbers move daily; record check date and runs. Small samples
  (20–40 runs) swing ±1 avg win — say so.
- BazaarDB card pages: item effects, tier numbers, prices, merchants,
  enchants. Manual visible aggregate only — no bulk crawling, no API
  bypass (robots.txt disallows /api/ and /run?*).
- Card art: `https://cdn.bazaarhub.gg/cards/512/<uuid>.webp` returns 403
  to direct requests; download with a browser UA and
  `Referer: https://bazaarhub.gg/`. UUIDs come from comp-page image
  footnotes. Card images stay local-only / gitignored in this repo.
- Never invent size/tier/price/image URLs. Unknown stays null.

## Build selection procedure

1. List hero comps by avg wins with runs and 10-win rate.
2. Tag each comp with archetypes (1–4 tags).
3. Group by archetype axis; inside an axis, prefer builds whose
   core/flex items overlap (shared items in ≥2 builds).
4. Pick a forcing trio per axis, then fallback branches:
   - core appears → main build
   - shared item missing (e.g. Blank Slate) → check whether core alone
     still works, else pivot to another axis sharing small items
     (e.g. Mak Weapon/Crit: Scalpel + Basilisk Fang in all three).
5. Early-pick priority = shared items sorted by number of builds, then
   core appearances.
6. Add comps to `data/builds.json` with `archetypes`, update hero
   baseline in `scripts/score_builds_v2.py` (HERO_BASELINE from BazaarHub
   hero average), verify with `score_builds_v3.py` on a sample board.

## Scorer

`scripts/score_builds_v3.py` is the deterministic ranker (v2 shrinkage +
space/economy/merchant/enchant terms). Board JSON `hero` must be the exact
hero name only. Output shows archetypes per build. The LLM reads numbers
and delivers results; it does not re-decide ranking free-form.
Item identification from screenshots is image-only
(`scripts/identify_items.py`, MATCH ≥ 0.60, MIN_STD empty-slot guard).

## Current catalog (2026-12-16)

34 builds: 6 Stelle + 15 Karnok + 10 Mak + 3 The Dragons.
Mak axes: Relic/Burn/Poison (Eternal Torch, Life Conduit, Soul Ring,
Blank Slate, Sunlight Spear), Relic/Weapon/Slow (Magnus' Femur, Spiked
Censer), Weapon/Crit (Wind Dragon, Runic Double Bow, Magic Carpet —
shared Scalpel + Basilisk Fang).
Dragons axes: Slow/Tempo (Bass, Flame Skirt — shared Tuba, Cobweb Chibi,
ISO-Belle), Burn/Instrument/Tempo (Pipe Organ).
Visualizations: `docs/mak-dragons-overlap-builds.png`,
`docs/mak-relic-fallback-branches.png`, `docs/mak-no-blank-slate.png`,
`docs/mak-weapon-pivot-overlap.png` (regenerate with PIL from local card
art; scripts were ad-hoc, data is in builds.json).

## BPP fork integration

Fork: `fito-cheol/BazaarPlusPlus`, branch `feature/sample-export`.
`ArchetypeGuideCatalog.cs` holds Mak/Dragons catalog grouped
hero → archetype axis → build, computes shared items and early-pick
priority; choice-guide export writes `archetype-guide-*.html` plus an
`archetype_guide` JSON section. Practice/review only; live ranked advice
disabled. Read BPP internal structured data directly — no screenshot or
image-recognition routes when internal readers exist. Sample sync is
manual only. GitHub pushes need per-push user approval.
