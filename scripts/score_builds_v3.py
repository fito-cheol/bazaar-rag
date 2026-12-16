#!/usr/bin/env python3
"""Score builds v3 — v2 + board space, gold economy, merchant, enchant.

v3 = v2 + space_fit + economy_fit + merchant_fit + enchant_fit

  space_fit: -0.2 per missing Large core item when the board already holds
    a Large item that must be sold to fit it (here: Boosted Saucer).
    Size unknown = 0 and is flagged as unknown, never assumed.
  economy_fit: -0.3 if the sum of KNOWN lowest-tier buy prices of missing
    core items > gold + income * (online_day - day). Unknown prices are
    excluded and listed, never invented. Day 5 board: gold 7, income +5.
    Cruise Ship: known missing cost is only Inertial Dampener 4g, so
    4 <= 7 + 5*1 = 12 -> no penalty. Swallowtail prices unknown -> 0,
    flagged as unknown.
  merchant_fit: from builds.json — Cruise Ship +0.3 (all 3 core items in
    Cobweb's 10-item Stelle Slow pool), Stellar Swallowtail +0.1
    (16 known merchants), else 0.
  enchant_fit: +0.2 if best enchant is known with >=10 runs
    (Cruise Ship Restorative, 12 runs, 8.33 avg wins), else 0.

v2 is imported, not duplicated: v3 reuses score_v2() and adds the four terms.
Ties break by shrunk_avg, then runs.

Usage:
  python3 scripts/score_builds_v3.py --board-file runs/2026-12-10-stelle-day5-board.json
  python3 scripts/score_builds_v3.py --hero Stelle --day 5 --prestige 14 --gold 7 --income 5 --board "Wrench,Ornithopter,Flycycle,Boosted Saucer"
"""
import argparse, json, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
from score_builds_v2 import score_v2, load_builds

def score_v3(comp, hero, owned, day, prestige, gold, income, stash=()):
    r = score_v2(comp, hero, owned, day, prestige, stash)
    owned_l = {o.strip().lower() for o in owned}
    stash_l = {o.strip().lower() for o in (stash or []) if o}
    missing = [c for c in comp["core"] if c["name"].lower() not in (owned_l | stash_l)]
    # space: board Large items that must be sold to fit missing Large core
    board_large = [o for o in owned if o in ("Boosted Saucer", "Cruise Ship", "Weather Machine", "Stellar Swallowtail")]
    missing_large = [c["name"] for c in missing if c.get("size") == "Large"]
    unknown_size = [c["name"] for c in missing if c.get("size") is None]
    space = -0.2 * len(missing_large) if board_large else 0.0
    # economy: known prices only
    known_cost = sum(c["buy_low"] for c in missing if c.get("buy_low") is not None)
    unknown_cost = [c["name"] for c in missing if c.get("buy_low") is None]
    online = comp.get("online_by_day")
    available = None
    economy = 0.0
    if gold is not None and income is not None and online is not None:
        available = gold + income * max(0, online - day)
        if known_cost > available:
            economy = -0.3
    merchant = comp.get("merchant_fit", 0.0)
    enchant = 0.2 if (comp.get("best_enchant") and (comp.get("enchant_runs") or 0) >= 10) else 0.0
    total = r["score"] + space + economy + merchant + enchant
    r.update({
        "score": round(total, 2), "v2_score": r["score"],
        "space": space, "missing_large": missing_large, "unknown_size": unknown_size,
        "economy": economy, "known_cost": known_cost, "unknown_cost": unknown_cost,
        "available_gold": available, "merchant": merchant, "enchant": enchant, "archetypes": comp.get("archetypes", []),
    })
    return r

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", default="")
    ap.add_argument("--day", type=int, default=5)
    ap.add_argument("--prestige", type=int, default=None)
    ap.add_argument("--gold", type=int, default=None)
    ap.add_argument("--income", type=int, default=None)
    ap.add_argument("--board", default="")
    ap.add_argument("--stash", default="")
    ap.add_argument("--board-file")
    args = ap.parse_args()
    owned, hero, day, prestige, gold, income = [], args.hero, args.day, args.prestige, args.gold, args.income
    stash = [x.strip() for x in args.stash.split(",") if x.strip()]
    if args.board_file:
        data = json.loads(Path(args.board_file).read_text())
        owned = [i["name"] for i in data.get("board", [])]
        raw_stash = data.get("stash") or []
        stash = [i["name"] if isinstance(i, dict) else i for i in raw_stash]
        hero = data.get("hero", hero)
        day = data.get("day", day)
        gold = data.get("gold", gold)
        income = data.get("income", income)
        if prestige is None and isinstance(data.get("prestige"), str):
            try:
                prestige = int(data["prestige"].split("/")[0])
            except Exception:
                prestige = None
    else:
        owned = [x.strip() for x in args.board.split(",") if x.strip()]
    builds = load_builds()
    ranked = sorted(
        (score_v3(c, hero, owned, day, prestige, gold, income, stash) for c in builds["comps"] if c["hero"] == hero),
        key=lambda r: (r["score"], r["shrunk_avg"], r["runs"]), reverse=True)
    print(f"Hero: {hero} | Day {day} | Prestige {prestige} | Gold {gold} (+{income}) | Owned: {', '.join(owned) or '(none)'} | Stash: {', '.join(stash) or '(not shown)'} | v3\n")
    for i, r in enumerate(ranked, 1):
        print(f"{i}. {r['name']} [{'/'.join(r.get('archetypes', []))}] — {r['score']}  (v2 {r['v2_score']}, shrunk {r['shrunk_avg']}, 10-win {r['ten_win_rate']*100:.0f}%, {r['runs']} runs)")
        print(f"   space {r['space']:+.1f} (missing Large {r['missing_large'] or 'none'}, size unknown {r['unknown_size'] or 'none'}) | economy {r['economy']:+.1f} (known cost {r['known_cost']}g vs available {r['available_gold']}g, price unknown {r['unknown_cost'] or 'none'}) | merchant +{r['merchant']} | enchant +{r['enchant']}")
    print("\nTop pick (v3):", ranked[0]["name"] if ranked else "none")

if __name__ == "__main__":
    main()
