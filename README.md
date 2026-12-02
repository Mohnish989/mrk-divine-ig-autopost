# MRK DIVINE — 24x7 Instagram Auto-Poster (2 Posts + 1 Reel Daily)

Automated GitHub Actions system that publishes **2 Carousel Posts + 1 vertical 9:16 Reel every day** from your 477-product catalog (`catalog.json` + optimized 1080×1350 images in `media/`).

## Daily Schedule (IST)
- **09:00 AM IST** (`30 3 * * *` UTC) → Carousel Post #1
- **04:00 PM IST** (`30 10 * * *` UTC) → Auto-generated 9:16 Product Reel (FFmpeg + Pillow)
- **08:30 PM IST** (`0 15 * * *` UTC) → Carousel Post #2

You can also trigger any Post or Reel manually from **GitHub → Actions → Daily Instagram Auto-Post → Run workflow**.

## How to Connect Your Instagram Account (2 Secrets)
1. Make sure your Instagram account is a **Professional (Business or Creator)** account linked to a **Facebook Page**.
2. From Meta Developer Portal / Graph API Explorer, get:
   - `IG_USER_ID` (your Instagram Business Account numeric ID)
   - `IG_ACCESS_TOKEN` (a **Long-Lived / Permanent System User Token** with `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`, `pages_show_list`)
3. Open this GitHub repository → **Settings → Secrets and variables → Actions → New repository secret**:
   - Add `IG_USER_ID`
   - Add `IG_ACCESS_TOKEN`

> **Alternative (Zapier / Make):** If you prefer Zapier/Make webhooks instead of Meta API directly, add `IG_WEBHOOK_URL` as a repository secret.

Until those secrets are added, the workflow safely runs in **Dry-Run** mode and uploads a preview Reel `.mp4` artifact you can download from the Actions tab.

## Local Commands
```bash
# Re-export optimized images after updating inventory.db
python prepare_media.py

# Preview a Post or render a sample Reel locally (into out/)
python ig_poster.py --mode post --dry-run
python ig_poster.py --mode reel --dry-run
```
