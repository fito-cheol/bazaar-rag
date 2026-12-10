# Photo workflow — what the LLM does, and what it does NOT do

User rule (2026-12-10): LLM should only parse the screenshot into item info and deliver the result. It should NOT re-decide the build from scratch every time with free-form reasoning.

## Step 0 — Script only: identify items by image (no LLM)

`scripts/identify_items.py` — 보드 카드의 아트를 `cards/` 참조 아트와 NCC로
매칭한다. LLM은 아트 판독을 하지 않는다. LLM이 하는 일은 숫자 읽기
(영웅, Day, 체력, 골드, 수입)와 결과 전달뿐이다.

```bash
python3 scripts/identify_items.py --board-row <보드줄-크롭.jpg>  # 슬롯 자동 검출
python3 scripts/identify_items.py --shot <스크린샷.jpg> --crop 0.40,0.28,0.47,0.50 --slot 1
```

- 보드줄 크롭은 카드가 화면을 가득 채우게 타이트하게 자른다. 여백(빈 파란
  판)이 들어가면 슬롯 검출이 틀어진다.
- 판정: MATCH ≥ 0.50, WEAK 0.40–0.50(탭 클로즈업으로 확인), UNKNOWN < 0.40.
  실측 2026-12-10: 스텔레 Day 5 보드에서 Boosted Saucer 0.727 MATCH,
  라이브러리 밖 7장 중 최고 0.455 WEAK 1장, 나머지 UNKNOWN. 카르녹 Day 1
  보드 3장 전부 UNKNOWN(참조 아트 없음).
- 참조 아트가 없는 아이템은 UNKNOWN이다. 이름을 추측해서 채우지 말고,
  탭 클로즈업 한 장으로 등록한다:
  `python3 scripts/identify_items.py --enroll "이름" --image <클로즈업.jpg> --origin <영웅> --size <크기> --tier <티어> --buy <가격>`
  등록된 카드는 다음 사진부터 이미지 인식만으로 분별된다. `cards/`는
  로컬 전용(gitignore)이라 공개 저장소에는 안 올라간다.
- 상점 진열대는 3D 물건이라 카드 아트와 매칭이 안 된다. 물건을 탭해서
  뜬 카드를 찍어 식별/등록한다.

## Step 1 — LLM only: parse the photo

Output a board JSON, same shape as `runs/2026-12-10-stelle-day5-board.json`:
- hero, day, level, prestige, health, gold
- board left to right: slot, name, confidence (high/medium/low), cooldown / damage / shield as read
- UNKNOWN if the art is not legible — do not guess a name. Mark confidence low and ask for a tap close-up next time.

## Stash — yes, show it
- The Stash matters as much as the board: income items pay from the Stash,
  a carry sitting in the Stash is a pivot trigger, and a Stash item does not
  need to be bought. Show it in the same screenshot if it fits, or send a
  second screenshot of the open Stash.
- Board JSON carries `"stash": [...]` (names, same shape as board items) or
  `null` when the Stash was not shown — null means unknown, not empty.
- Scoring (v3): a Stash item counts as owned for "missing" and economy
  (no need to buy it), but its owned bonus is half the board bonus
  (carry +0.3, other +0.2) because it still needs a board slot to be used.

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
- Local cache: `cards/` holds all 10 card images (512×512 WebP, downloaded 2026-12-10 via the browser, verified with `file`). `builds.json` records each item's `local_img` path. The cache is local-only (see `.gitignore`) — game art is not redistributed in the public repo.
- Known gap 2026-12-10: in the chat widget checker, Cruise Ship / Inertial Dampener / Fire Hose images failed to download (HTTP 200 on direct fetch, but widget checker reported unavailable), while Weather Machine / Flare Gun / Stellar Swallowtail loaded. With the local cache, deliver those three from `cards/` instead of the CDN. Do not ship a widget with blank cards.

## Update cadence

- After each patch, refresh `data/builds.json` from BazaarHub comps (avg wins, runs, 10-win rate). Do not carry old numbers forward.
- After each photo run, save the board JSON + the script output in `runs/`.
