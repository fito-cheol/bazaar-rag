#!/usr/bin/env python3
"""Score builds v2 — improved logic over v1 (score_builds.py).

v1 problems:
  - avg_wins used raw: a 20-run comp looked as reliable as a 46-run comp.
  - popularity was a cliff (+0.5 at 30 runs, +0.3 at 20) — arbitrary.
  - owned bonus was flat +0.4, whether the item was a Gold carry or a Bronze filler.
  - off-hero penalty was flat -1.2, ignoring tier and day.
  - no timing: a carry that comes online Day 8 scored the same on Day 5 and Day 9.
  - no board-space / missing-count / adjacency / prestige urgency.

v2 formula:
  score = shrunk_avg + timing_fit + owned_weighted + adjacency_bonus
          - missing_penalty - off_hero_weighted - urgency_penalty

  shrunk_avg = (runs*avg_wins + 10*HERO_BASELINE) / (runs + 10)
    HERO_BASELINE = 5.37 for Stelle (8.03 - 2.66 over hero, and 6.13 - 0.76,
    both from BazaarHub — consistent). Small samples shrink toward the hero mean.
  timing_fit: +0.3 online == day+1, +0.2 online <= day, +0.1 online == day+3,
    0 unknown, -0.5 online > day+3.
  owned_weighted: +0.6 if the owned core item is the comp's named carry,
    else +0.4.
  adjacency_bonus: +0.3 if both items of a known adjacency pair are owned
    (Inertial Dampener + Cruise Ship, Goggles + Stellar Swallowtail).
  missing_penalty: -0.15 per missing core item beyond the first.
  off_hero_weighted: Gold -1.5 / Silver -1.2 / Bronze -0.8 per core item,
    -0.6 per flex item. Tier unknown defaults to -1.2.
  urgency_penalty: prestige <= 8 and online > day+1 -> -0.5 (late build
    when you cannot afford to lose). Prestige >= 12 -> 0.

Usage:
  python3 scripts/score_builds_v2.py --board-file runs/2026-12-10-stelle-day5-board.json
  python3 scripts/score_builds_v2.py --hero Stelle --day 5 --prestige 14 --board "Wrench,Ornithopter,Flycycle,Boosted Saucer"
"""
import argparse, json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
HERO_BASELINE = {"Stelle": 5.37, "Karnok": 5.0, "Mak": 6.80, "The Dragons": 6.29}  # Karnok 5.0 is the v2 fallback (hero average not verified on BazaarHub, 2026-12-10); shrunk averages for Karnok use it until a verified hero baseline is added.
ADJACENCY = [
    ({"Inertial Dampener", "Cruise Ship"}, 0.3),
    ({"Goggles", "Stellar Swallowtail"}, 0.3),
]

def load_builds():
    return json.loads((BASE / "data" / "builds.json").read_text())

def score_v2(comp, hero, owned, day, prestige, stash=()):
    # owned = items on the board. stash = items in the Stash (owned, but not
    # on the board yet). Stash items count for "missing" (you do not need to
    # buy them) and for economy, but their owned bonus is half: they still
    # need a board slot to be used. Board JSON may carry "stash": [...] or
    # null (not shown in the photo) — null means unknown, not empty.
    owned_l = {o.strip().lower() for o in owned}
    stash_l = {o.strip().lower() for o in (stash or []) if o}
    all_owned_l = owned_l | stash_l
    runs = comp.get("runs", 0)
    base = HERO_BASELINE.get(hero, 5.0)
    shrunk = (runs * comp["avg_wins"] + 10 * base) / (runs + 10)
    # timing
    online = comp.get("online_by_day")
    if online is None:
        timing = 0.0
    elif online <= day:
        timing = 0.2
    elif online == day + 1:
        timing = 0.3
    elif online == day + 3:
        timing = 0.1
    elif online > day + 3:
        timing = -0.5
    else:
        timing = 0.0
    # owned (weighted: named carry = first core item; stash counts half)
    owned_core = [c for c in comp["core"] if c["name"].lower() in all_owned_l]
    owned_w = sum(
        (0.6 if c is comp["core"][0] else 0.4) if c["name"].lower() in owned_l
        else (0.3 if c is comp["core"][0] else 0.2)
        for c in owned_core)
    # adjacency
    adj = 0.0
    for pair, bonus in ADJACENCY:
        if all(p.lower() in owned_l for p in pair):
            adj += bonus
    # missing (board or stash both count as owned)
    missing = [c["name"] for c in comp["core"] if c["name"].lower() not in all_owned_l]
    missing_pen = 0.15 * max(0, len(missing) - 1)
    # off-hero (tier-aware; tier unknown -> 1.2)
    def off_pen(item):
        if item["origin"] == hero or item["origin"] == "Common":
            return 0.0
        return {"Gold": 1.5, "Silver": 1.2, "Bronze": 0.8}.get(item.get("tier"), 1.2)
    off = sum(off_pen(c) for c in comp["core"]) + sum(0.6 for c in comp.get("flex", []) if c["origin"] != hero and c["origin"] != "Common")
    # urgency
    urgency = -0.5 if (prestige is not None and prestige <= 8 and online is not None and online > day + 1) else 0.0
    total = shrunk + timing + owned_w + adj - missing_pen - off + urgency
    return {
        "name": comp["name"], "score": round(total, 2), "shrunk_avg": round(shrunk, 2),
        "avg_wins": comp["avg_wins"], "ten_win_rate": comp.get("ten_win_rate"), "runs": runs,
        "timing": timing, "owned": [c["name"] for c in owned_core], "owned_w": owned_w,
        "adjacency": adj, "missing": missing, "missing_pen": round(missing_pen, 2),
        "off_hero_pen": round(off, 2), "urgency": urgency,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", default="")
    ap.add_argument("--day", type=int, default=5)
    ap.add_argument("--prestige", type=int, default=None)
    ap.add_argument("--board", default="")
    ap.add_argument("--stash", default="")
    ap.add_argument("--board-file")
    args = ap.parse_args()
    owned, hero, day, prestige = [], args.hero, args.day, args.prestige
    stash = [x.strip() for x in args.stash.split(",") if x.strip()]
    if args.board_file:
        data = json.loads(Path(args.board_file).read_text())
        owned = [i["name"] for i in data.get("board", [])]
        raw_stash = data.get("stash") or []
        stash = [i["name"] if isinstance(i, dict) else i for i in raw_stash]
        hero = data.get("hero", hero)
        day = data.get("day", day)
        if prestige is None and isinstance(data.get("prestige"), str):
            try:
                prestige = int(data["prestige"].split("/")[0])
            except Exception:
                prestige = None
    else:
        owned = [x.strip() for x in args.board.split(",") if x.strip()]
    builds = load_builds()
    ranked = sorted((score_v2(c, hero, owned, day, prestige, stash) for c in builds["comps"] if c["hero"] == hero), key=lambda r: r["score"], reverse=True)
    print(f"Hero: {hero} | Day {day} | Prestige {prestige} | Owned: {', '.join(owned) or '(none)'} | Stash: {', '.join(stash) or '(not shown)'} | v2, baseline {HERO_BASELINE.get(hero)}\n")
    for i, r in enumerate(ranked, 1):
        print(f"{i}. {r['name']} — {r['score']}  (shrunk {r['shrunk_avg']} from raw {r['avg_wins']}, 10-win {r['ten_win_rate']*100:.0f}%, {r['runs']} runs)")
        print(f"   timing {r['timing']:+.1f} | owned {r['owned'] or 'none'} (+{r['owned_w']}) | adjacency +{r['adjacency']} | missing {r['missing']} (-{r['missing_pen']}) | off-hero -{r['off_hero_pen']} | urgency {r['urgency']:+.1f}")
    print("\nTop pick (v2):", ranked[0]["name"] if ranked else "none")

if __name__ == "__main__":
    main()
