#!/usr/bin/env python3
"""Score builds for a parsed board — deterministic, no LLM in this step.

Usage:
  python3 scripts/score_builds.py --hero Stelle --board "Wrench,Ornithopter,Flycycle,Firecrackers,Boosted Saucer"
  python3 scripts/score_builds.py --hero Stelle --board-file runs/2026-12-10-stelle-day5-board.json

Rules (see data/builds.json > scoring):
  score = avg_wins + popularity_bonus + owned_bonus - off_hero_penalty
  - popularity: +0.5 if runs>=30, +0.3 if runs>=20
  - owned: +0.4 per core item already on board
  - off-hero: -1.2 per core item from another hero (not Common), -0.6 per flex off-hero
LLM's job is ONLY step 1: read the screenshot and write the board JSON.
This script is step 2: look up builds and rank them.
"""
import argparse, json, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

def load_builds():
    return json.loads((BASE / "data" / "builds.json").read_text())

def score(comp, hero, owned):
    owned_l = {o.strip().lower() for o in owned}
    s = comp["avg_wins"]
    runs = comp.get("runs", 0)
    pop = 0.5 if runs >= 30 else (0.3 if runs >= 20 else 0.0)
    s += pop
    owned_core = [c for c in comp["core"] if c["name"].lower() in owned_l]
    s += 0.4 * len(owned_core)
    off_core = [c for c in comp["core"] if c["origin"] != hero and c["origin"] != "Common"]
    off_flex = [c for c in comp.get("flex", []) if c["origin"] != hero and c["origin"] != "Common"]
    s -= 1.2 * len(off_core) + 0.6 * len(off_flex)
    missing = [c["name"] for c in comp["core"] if c["name"].lower() not in owned_l]
    return {
        "name": comp["name"],
        "score": round(s, 2),
        "avg_wins": comp["avg_wins"],
        "ten_win_rate": comp.get("ten_win_rate"),
        "runs": runs,
        "popularity_bonus": pop,
        "owned_core": [c["name"] for c in owned_core],
        "off_hero_core": [c["name"] for c in off_core],
        "off_hero_flex": [c["name"] for c in off_flex],
        "missing_core": missing,
        "core": comp["core"],
        "flex": comp.get("flex", []),
        "best_enchant": comp.get("best_enchant"),
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", default="")
    ap.add_argument("--board", default="")
    ap.add_argument("--board-file")
    args = ap.parse_args()
    owned = []
    if args.board_file:
        data = json.loads(Path(args.board_file).read_text())
        owned = [i["name"] for i in data.get("board", [])]
        hero = data.get("hero", args.hero)
    else:
        owned = [x.strip() for x in args.board.split(",") if x.strip()]
        hero = args.hero
    builds = load_builds()
    ranked = sorted(
        (score(c, hero, owned) for c in builds["comps"] if c["hero"] == hero),
        key=lambda r: r["score"], reverse=True,
    )
    print(f"Hero: {hero} | Owned: {', '.join(owned) if owned else '(none)'} | Patch: {builds['patch']}\n")
    for i, r in enumerate(ranked, 1):
        print(f"{i}. {r['name']} — score {r['score']} (avg wins {r['avg_wins']}, 10-win {r['ten_win_rate']*100:.0f}%, {r['runs']} runs, +pop {r['popularity_bonus']})")
        print(f"   owned core: {r['owned_core'] or 'none'} | missing core: {r['missing_core']}")
        if r["off_hero_core"] or r["off_hero_flex"]:
            print(f"   OFF-HERO penalty: core {r['off_hero_core']} flex {r['off_hero_flex']}")
        if r["best_enchant"]:
            print(f"   enchant: {r['best_enchant']}")
    print("\nTop pick:", ranked[0]["name"] if ranked else "none")

if __name__ == "__main__":
    main()
