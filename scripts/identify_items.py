#!/usr/bin/env python3
"""Identify Bazaar items from screenshots by image alone — no LLM.

Why this exists: on the shop screen goods are shown as 3D objects, and a
board card only shows its art + a number + a cooldown tag. Tapping every
card to read its name is slow, and asking the LLM to re-read art every time
is the fragile part of the workflow. This script matches the ART itself
against the local reference library, so identification is deterministic.

How it works
------------
* Reference art: cards/*.webp — pure 512x512 art, full-bleed (BazaarHub CDN).
* A board card shows the same art inside a gold frame, with a damage/shield
  pill at the top and a cooldown tag at the bottom. Both sides are reduced
  to the same INNER ART window (centre 70% x 50%) before comparing.
* Matcher: normalised cross-correlation (NCC) on 48x48 grayscale, against
  several centre-crop views of each reference (full, 0.85, 0.70, 0.55) so a
  zoomed-in board rendering still matches. Best view wins.
* A 64-bit DCT pHash + colour histogram are computed as secondary signals
  and reported, but they do NOT decide the verdict: on real board crops
  they score 0.65+ even for unrelated items (low-frequency structure is
  shared), while NCC separates true from false.

Calibration (measured 2026-12-10 on the Stelle Day 5 board, 10-card library):
* true match (Boosted Saucer on the board): NCC 0.566, 2nd-best 0.368
* best false match of a non-library item: NCC 0.428
* Verdict tiers: MATCH >= 0.50, WEAK 0.40-0.50 (name shown, but confirm
  with a tap close-up), UNKNOWN < 0.40. A WEAK call is never presented
  as a fact — it is a prompt to verify.

Coverage limit (honest): the library only holds what is in cards/ plus
data/card_library.json. An item with no reference art scores UNKNOWN even
when its art is perfectly legible — that is a coverage gap, not a bad photo.
Fix it by enrolling a tap close-up once (see --enroll); after that the
same item is identified from any later screenshot with no LLM at all.

Shop stalls: the two top stalls show goods as 3D objects, not cards, so
they cannot be matched to card art. Tap the object you are considering,
screenshot the popped-up card, and identify / enroll that close-up.

Dependencies: numpy + Pillow only. No cv2, no imagehash.

Usage:
  # identify the whole board row: slots are auto-detected from the frame edges
  python3 scripts/identify_items.py --board-row <board-row-crop.jpg>
  # identify manual crops from a screenshot (relative 0-1 boxes, left to right)
  python3 scripts/identify_items.py --shot <shot.jpg> \\
      --crop 0.405,0.285,0.475,0.505 --slot 1
  # identify already-cropped card images
  python3 scripts/identify_items.py --image /tmp/slot8.jpg --slot 8
  # calibrate: every library card against itself and the others
  python3 scripts/identify_items.py --self-test
  # enroll a tap close-up (full card art) under a name
  python3 scripts/identify_items.py --enroll "Executioner's Cleaver" \\
      --image /tmp/cleaver-closeup.jpg --origin Karnok \\
      --size Medium --tier Silver --buy 8
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parent.parent
CARDS_DIR = BASE / "cards"
BUILDS_JSON = BASE / "data" / "builds.json"
LIBRARY_JSON = BASE / "data" / "card_library.json"

# Inner-art window, relative to a card crop. Centre 70% x 50% avoids the
# gold frame, the top damage/shield pill and the bottom cooldown tag.
INNER = (0.15, 0.20, 0.85, 0.70)
# Reference centre-crop scales tried for each library card (board art is
# often zoomed in relative to the full reference).
VIEW_SCALES = (1.0, 0.85, 0.70, 0.55)
NCC_SIZE = 48

MATCH_AT = 0.50
WEAK_AT = 0.40


# ---------------------------------------------------------------- fingerprints
def _dct_matrix(n=32):
    x = np.arange(n, dtype=float)
    m = np.cos(np.pi * (2 * x[:, None] + 1) * np.arange(n)[None, :] / (2 * n))
    m[0, :] *= np.sqrt(1 / n)
    m[1:, :] *= np.sqrt(2 / n)
    return m


_DCT = _dct_matrix(32)


def inner_art(img, win=INNER):
    w, h = img.size
    x0, y0, x1, y1 = win
    return img.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))


def phash(img):
    """64-bit DCT perceptual hash of the inner art (diagnostic only)."""
    g = inner_art(img).convert("L").resize((32, 32), Image.LANCZOS)
    a = np.asarray(g, dtype=float)
    d = _DCT @ a @ _DCT.T
    low = d[1:9, 1:9].flatten()
    return (low > np.median(low)).astype(np.uint8)


def hist(img):
    """Normalised 4x4x4 RGB histogram of the inner art (diagnostic only)."""
    rgb = inner_art(img).convert("RGB").resize((64, 64), Image.LANCZOS)
    a = np.asarray(rgb)
    q = (a // 64).reshape(-1, 3)
    idx = q[:, 0] * 16 + q[:, 1] * 4 + q[:, 2]
    h = np.bincount(idx, minlength=64).astype(float)
    return h / h.sum()


def gray48(img):
    return np.asarray(
        inner_art(img).convert("L").resize((NCC_SIZE, NCC_SIZE), Image.LANCZOS),
        dtype=float,
    )


def ncc(a, b):
    a = a.astype(float).ravel()
    b = b.astype(float).ravel()
    a = a - a.mean()
    b = b - b.mean()
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    return float(a @ b / (na * nb)) if na and nb else 0.0


def ref_views(img):
    """Centre-crop views of a reference card's inner art, as 48x48 arrays.

    Base is the SAME inner-art window the query uses (see INNER), so a
    board card and its reference are compared in the same coordinate frame.
    Scales below 1.0 cover board renderings that are zoomed in.
    """
    base = inner_art(img)
    w, h = base.size
    out = []
    for s in VIEW_SCALES:
        cw, ch = int(w * s), int(h * s)
        x0, y0 = (w - cw) // 2, (h - ch) // 2
        view = base.crop((x0, y0, x0 + cw, y0 + ch))
        out.append(np.asarray(
            view.convert("L").resize((NCC_SIZE, NCC_SIZE), Image.LANCZOS),
            dtype=float,
        ))
    return out


# ---------------------------------------------------------------- library
def load_library():
    """Reference art from builds.json (local_img) + enrolled extras."""
    entries = {}
    try:
        builds = json.loads(BUILDS_JSON.read_text())
    except FileNotFoundError:
        builds = {"comps": []}
    for comp in builds.get("comps", []):
        for item in comp.get("core", []) + comp.get("flex", []):
            local = item.get("local_img")
            if not local:
                continue
            path = BASE / local
            if path.exists():
                entries.setdefault(item["name"], {
                    "name": item["name"], "path": str(path),
                    "origin": item.get("origin"), "size": item.get("size"),
                    "tier": item.get("tier"), "buy_low": item.get("buy_low"),
                    "source": "builds.json",
                })
    if LIBRARY_JSON.exists():
        for item in json.loads(LIBRARY_JSON.read_text()):
            path = BASE / item["file"]
            if path.exists():
                entries.setdefault(item["name"], {
                    "name": item["name"], "path": str(path),
                    "origin": item.get("origin"), "size": item.get("size"),
                    "tier": item.get("tier"), "buy_low": item.get("buy_low"),
                    "source": item.get("source", "enrolled"),
                })
    lib = []
    for e in entries.values():
        img = Image.open(e["path"]).convert("RGB")
        lib.append({
            **e,
            "views": ref_views(img),
            "phash": phash(img),
            "hist": hist(img),
        })
    return lib


def identify(img, lib, top_n=3):
    """Return ranked matches. Verdict comes from NCC only (see header)."""
    q = gray48(img)
    qph, qhi = phash(img), hist(img)
    ranked = []
    for ref in lib:
        s = max(ncc(q, v) for v in ref["views"])
        ham = int(np.count_nonzero(qph != ref["phash"]))
        inter = float(np.minimum(qhi, ref["hist"]).sum())
        ph_score = 0.7 * (1 - ham / 64.0) + 0.3 * inter
        ranked.append({
            "name": ref["name"], "score": round(s, 3),
            "phash_score": round(ph_score, 3),
            "origin": ref.get("origin"), "size": ref.get("size"),
            "tier": ref.get("tier"),
        })
    ranked.sort(key=lambda r: -r["score"])
    return ranked[:top_n]


def verdict_of(score):
    if score >= MATCH_AT:
        return "MATCH"
    if score >= WEAK_AT:
        return "WEAK"
    return "UNKNOWN"


# ---------------------------------------------------------------- slot detection
def detect_slots(img):
    """Find card boxes in a board-row crop from the gold frame edges.

    Sums the horizontal gradient over the middle band (y 30-70%, clear of
    the top number pill and bottom cooldown tag), takes local maxima above
    the 92nd percentile, groups maxima closer than 3% of the width (the
    two frames of neighbouring cards), and returns consecutive boundary
    pairs as relative boxes. Returns [] when nothing is found.
    """
    g = np.asarray(img.convert("L"), dtype=float)
    h, w = g.shape
    band = g[int(h * 0.30):int(h * 0.70), :]
    grad = np.abs(np.diff(band, axis=1)).sum(axis=0)
    sm = np.convolve(grad, np.ones(5) / 5, mode="same")
    thr = np.percentile(sm, 92)
    peaks = []
    for x in range(2, w - 2):
        if sm[x] > thr and sm[x] >= sm[x - 1] and sm[x] >= sm[x + 1]:
            if not peaks or x - peaks[-1] > 8:
                peaks.append(x)
            elif sm[x] > sm[peaks[-1]]:
                peaks[-1] = x
    groups = []
    for p in peaks:
        if groups and p - groups[-1][-1] <= 0.03 * w:
            groups[-1].append(p)
        else:
            groups.append([p])
    bounds = [sum(grp) / len(grp) / w for grp in groups]
    boxes = []
    for a, b in zip(bounds, bounds[1:]):
        if b - a >= 0.05:
            boxes.append((a, 0.05, b, 0.95))
    return boxes


# ---------------------------------------------------------------- cli
def parse_crop(text):
    parts = [float(p) for p in text.split(",")]
    if len(parts) != 4 or not all(0.0 <= p <= 1.0 for p in parts):
        raise ValueError(f"crop must be x0,y0,x1,y1 in 0-1: {text}")
    return tuple(parts)


def crop_rel(img, box):
    w, h = img.size
    x0, y0, x1, y1 = box
    return img.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))


def slug(name):
    return "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-")


def run_jobs(jobs, lib, threshold_note=""):
    results = []
    for slot, img in jobs:
        ranked = identify(img, lib)
        best = ranked[0]
        verdict = verdict_of(best["score"])
        results.append({
            "slot": slot, "verdict": verdict,
            "name": best["name"] if verdict in ("MATCH", "WEAK") else None,
            "top": ranked,
        })
        label = best["name"] if verdict in ("MATCH", "WEAK") else "UNKNOWN"
        second = ranked[1] if len(ranked) > 1 else {"name": "-", "score": 0}
        print(f"slot {slot}: {verdict} {label}  (best {best['name']} "
              f"{best['score']:.3f} | 2nd {second['name']} {second['score']:.3f})")
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--board-row", help="board-row crop; slots auto-detected")
    ap.add_argument("--shot", help="screenshot to crop slots from")
    ap.add_argument("--image", action="append",
                    help="already-cropped card image (repeatable)")
    ap.add_argument("--crop", action="append",
                    help="relative box x0,y0,x1,y1 on --shot (repeatable)")
    ap.add_argument("--slot", action="append", type=int,
                    help="slot number for each --crop/--image, left to right")
    ap.add_argument("--out", help="write result JSON here")
    ap.add_argument("--self-test", action="store_true",
                    help="calibration: each library card vs the library")
    ap.add_argument("--enroll", help="item name to enroll from --image")
    ap.add_argument("--origin", help="hero origin for --enroll")
    ap.add_argument("--size", help="Small/Medium/Large for --enroll")
    ap.add_argument("--tier", help="Bronze/Silver/Gold/Diamond for --enroll")
    ap.add_argument("--buy", type=int, help="lowest buy price for --enroll")
    args = ap.parse_args(argv)

    if args.self_test:
        lib = load_library()
        print(f"library: {len(lib)} cards")
        ok = 0
        for ref in lib:
            img = Image.open(ref["path"]).convert("RGB")
            ranked = identify(img, lib, top_n=3)
            best = ranked[0]
            good = best["name"] == ref["name"] and best["score"] >= MATCH_AT
            ok += good
            second = ranked[1] if len(ranked) > 1 else {"name": "-", "score": 0}
            print(f"{'OK ' if good else 'FAIL'} {ref['name']:20s} "
                  f"self={best['score']:.3f}  next={second['name']} {second['score']:.3f}")
        print(f"self-test: {ok}/{len(lib)} identified correctly")
        return 0 if ok == len(lib) else 1

    if args.enroll:
        if not args.image or len(args.image) != 1:
            ap.error("--enroll needs exactly one --image (tap close-up, full card art)")
        src = Path(args.image[0])
        dest = CARDS_DIR / f"{slug(args.enroll)}.webp"
        CARDS_DIR.mkdir(exist_ok=True)
        Image.open(src).convert("RGB").resize((512, 512), Image.LANCZOS).save(dest, "WEBP")
        records = json.loads(LIBRARY_JSON.read_text()) if LIBRARY_JSON.exists() else []
        records = [r for r in records if r["name"] != args.enroll]
        records.append({
            "name": args.enroll, "file": f"cards/{dest.name}",
            "origin": args.origin, "size": args.size, "tier": args.tier,
            "buy_low": args.buy, "source": "enrolled tap close-up",
        })
        LIBRARY_JSON.parent.mkdir(exist_ok=True)
        LIBRARY_JSON.write_text(json.dumps(records, indent=2, ensure_ascii=False))
        print(f"enrolled {args.enroll} -> {dest} (local only, cards/ is gitignored)")
        return 0

    lib = load_library()
    if not lib:
        print("library is empty: no cards/*.webp found", file=sys.stderr)
        return 1

    jobs = []
    if args.board_row:
        row = Image.open(args.board_row).convert("RGB")
        boxes = detect_slots(row)
        if not boxes:
            print("no card slots detected in board row", file=sys.stderr)
            return 1
        print(f"detected {len(boxes)} slots")
        for i, box in enumerate(boxes):
            jobs.append((i + 1, crop_rel(row, box)))
    if args.shot:
        shot = Image.open(args.shot).convert("RGB")
        if not args.crop:
            ap.error("--shot needs at least one --crop")
        for i, c in enumerate(args.crop):
            slot = args.slot[i] if args.slot and i < len(args.slot) else len(jobs) + 1
            jobs.append((slot, crop_rel(shot, parse_crop(c))))
    for i, path in enumerate(args.image or []):
        base = len(jobs)
        slot = args.slot[base + i] if args.slot and base + i < len(args.slot) else base + i + 1
        jobs.append((slot, Image.open(path).convert("RGB")))
    if not jobs:
        ap.error("nothing to identify: give --board-row, --shot + --crop, or --image")

    results = run_jobs(jobs, lib)
    out = {"library_size": len(lib), "match_at": MATCH_AT, "weak_at": WEAK_AT,
           "shot": args.shot or args.board_row, "results": results}
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False))
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
