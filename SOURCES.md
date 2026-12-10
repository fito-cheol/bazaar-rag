# Sources — The Bazaar RAG

Fetched: 2026-12-10. Baseline: Season 20, Patch 20.3 (2026-12-01). Patch 21.0 delayed ~2 weeks.

| # | Source | URL | What it covers | Updated |
| --- | --- | --- | --- | --- |
| 1 | Mobalytics — Meta Builds (Season 20) | https://mobalytics.gg/the-bazaar/guides/meta-builds | 24 meta builds (3 per hero), core items | 2026-11-16 |
| 2 | GameHandbooks — Season 20 builds by hero | https://gamehandbooks.com/the-bazaar/guides/season-20-builds/ | Carry routes, Hotfix 20.2 changes per build | Nov 2026 |
| 3 | GameHandbooks — First 10-win run | https://gamehandbooks.com/the-bazaar/guides/first-ten-win-run/ | Day-by-day plan, openers, why boards lose | Nov 2026 |
| 4 | SenseOS — All Heroes | https://senseos.gg/guides/the-bazaar/all-heroes/ | 8-hero roster, mechanics, release dates | 2026-11-04 / 2026-12-05 check |
| 5 | Steam — Beginners' guide | https://steamcommunity.com/sharedfiles/filedetails/?id=3573365196 | Keywords, heroes, BazaarDB / HowBazaar pointers | — |
| 6 | Mobalytics — Dooley Launcher Core, Haste Poison Vanessa, Freeze Control Pygmalien | https://mobalytics.gg/the-bazaar/builds/dooley-launcher-core etc. | Hero-specific deep guides | 2024-11 to 2026-11 |
| 7 | BazaarDB — Items (1,387) | https://bazaardb.gg/search?c=items | Item numbers, merchants, enchantments, deep mechanics | Patch 20.3 |
| 8 | TheBazaarZone — Patch 20.2 Hotfix | https://thebazaarzone.com/patch-20-2-hotfix/ | Official patch notes 20.2 | 2026-11-19 |
| 9 | Bazaardex — Patch notes | https://www.bazaardex.com/patch-notes | Data-mined diffs, 20.0/20.2/20.3 | 2026-12-02 |
| 10 | BazaarHub — Patch 20.2 | https://bazaarhub.gg/patch-notes/20.2 | Pick rates, changed cards | 2026-11-26 |

## Trust order

1. Patch notes (Tempo via Steam / TheBazaarZone / Bazaardex) — for numbers after a patch
2. BazaarDB — for item stats, merchants, enchantments
3. Mobalytics Season 20 meta — for which builds are currently viable
4. GameHandbooks — for synthesis / cross-check, with Hotfix 20.2 notes
5. SenseOS / Steam guides — for roster, mechanics, beginner concepts

## What is NOT in here yet

- Full 1,387-item dump (too large, changes every patch — use BazaarDB live instead)
- Individual hero deep guides for all 24 builds (Mobalytics links in file 03)
- Korean guides (most sources are English; ask if you want Korean summaries added)
- Video guides (YouTube — Kripp/Rarran Freeze, Baelish 10-2 replay, etc. — mentioned in sources, not transcribed)

## Update checklist (when a new patch lands)

1. Add `sources/06-patch-XX.md` or update it, with date + changed items
2. Update `03-season20-meta-builds.md` carry values if Mobalytics updates
3. Run `python3 scripts/build_index.py`
4. Test: `python3 scripts/search.py "<changed item>"`
