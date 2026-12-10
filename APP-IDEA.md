# Phone app idea — one-tap screenshot → build guide

Goal (user, 2026-12-10): while playing The Bazaar on the phone, tap once,
send the board/shop screenshot, get back the ranked build + shopping list
with card images. No typing, no switching apps mid-game.

## Current flow (already works, no app needed)
1. Screenshot in game → share to the Muse Android app → this chat
2. LLM parses the photo into `runs/*-board.json` only
3. `score_builds_v3.py` ranks builds deterministically
4. Answer comes back with card images / links + shopping priority

That is the baseline. The app only has to make step 1 one tap.

## Phase 1 — one-tap share (no new app)
- Android share sheet shortcut to the Muse chat, or a home-screen shortcut
  that opens the camera / screenshot picker straight into this chat.
- Cheapest, works today. Limitation: still 2–3 taps, and the game pauses
  while switching apps.

## Decision (2026-12-10): overlay, not chat
- User chose **game overlay** as the answer surface. Phase 2 is the target.

## Phase 2 — floating button companion app (the real target)
- A small Android app with a floating overlay button / Quick Settings tile.
- Tap → captures the current screen via MediaProjection (user grants it
  once) → sends the image to the backend → shows the result as a floating
  card / notification, game stays in foreground.
- Backend options, in order of simplicity:
  1. **Muse chat via share intent** — the companion app just shares the
     image into the Muse app and the answer comes back in chat. No server.
  2. **VM webhook** — a small server on this VM receives the image, runs
     the parser + `score_builds_v3.py`, returns JSON. Needs hosting, auth,
     and a way for the phone to reach the VM (Tailscale / Home Link).
  3. **On-device scorer** — the app bundles `data/builds.json` + the
     scoring rules; only the photo parsing still needs an LLM call.
- Open questions before building: does the user want the answer inside
  Muse chat (simplest) or as an in-game overlay (nicer, more work)?
  MediaProjection needs a foreground service + persistent notification.

## Phase 3 — full app (later)
- Run history (board JSON + scores per day), merchant tracking, patch
  refresh of `data/builds.json`, offline card-image cache in `cards/`.

## Constraints
- No public Muse agent API to call from a custom app (as of 2026-12-10);
  Phase 2 option 1 (share intent) is the only no-server path.
- Screenshot permission is per-session on Android; the app must re-request
  or run a foreground service.
- Card art comes from BazaarHub CDN URLs in `data/builds.json`; cache them
  locally before shipping an app, or the images may fail to load in-app
  (same failure seen in the chat widget on 2026-12-10).
- Game data changes every patch; the app must refresh `builds.json`,
  not hard-code Season 20 numbers.
