# Shri Gori Arts / MRK DIVINE — 24x7 Instagram + FB Auto-Poster

Automated GitHub Actions system with a built-in **Boss Watchdog** that runs **24x7 daily**:

## Daily Schedule (IST)
- **08:02 AM IST** (`32 2 * * *` UTC) → **Making Reel** (`reels_queue.json`, with devotional `ig_audio` music; auto-switches to Carousels once all 10 Reels finish)
- **07:02 PM IST** (`32 13 * * *` UTC) → **Same-Design Colour-Variation Carousel** (`carousels.json`, `bg wali` styled images only)
- **Boss Watchdog** (`19 3,5,7,9,11,14,16 * * *` UTC) → Checks `state.json` every ~2 hours in IST daytime/evening and automatically publishes any slot missed by GitHub cron (never double-posts).

## Caption Format
- Devotional Braj/Hindi hook + engagement & DM CTA
- Exact **5 hashtags** + **25 SEO keywords**
