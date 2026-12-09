#!/usr/bin/env python3
"""Generate a 9:16 (1080x1920) vertical Instagram Reel MP4 from product images."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REEL_W = 1080
REEL_H = 1920
FPS = 30
SLIDE_SECONDS = 3.5


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Find a clean sans-serif font across Windows and Linux runners."""
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _render_reel_frame(
    img_path: Path,
    out_png: Path,
    product: dict[str, Any],
    slide_label: str,
) -> None:
    """Compose a 1080x1920 branded Reel frame around a 4:5 product image."""
    with Image.open(img_path) as raw:
        fg = raw.convert("RGB")

    # Blurred rich background scaled to 1080x1920
    bg_scale = max(REEL_W / fg.width, REEL_H / fg.height)
    bg_w = int(fg.width * bg_scale)
    bg_h = int(fg.height * bg_scale)
    bg = fg.resize((bg_w, bg_h), Image.Resampling.BILINEAR)
    left = (bg_w - REEL_W) // 2
    top = (bg_h - REEL_H) // 2
    bg = bg.crop((left, top, left + REEL_W, top + REEL_H))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=32))

    # Warm dark maroon tint overlay so text & product pop
    tint = Image.new("RGBA", (REEL_W, REEL_H), (45, 12, 24, 150))
    canvas = Image.alpha_composite(bg.convert("RGBA"), tint)
    draw = ImageDraw.Draw(canvas)

    # Center product card (960 x 1200 keeps exact 4:5 aspect ratio)
    card_w, card_h = 960, 1200
    card_x = (REEL_W - card_w) // 2
    card_y = 250

    # Gold outer border behind product card
    draw.rounded_rectangle(
        [card_x - 6, card_y - 6, card_x + card_w + 6, card_y + card_h + 6],
        radius=34,
        fill=(212, 168, 67, 255),
    )

    prod_resized = fg.resize((card_w, card_h), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w, card_h], radius=28, fill=255)
    canvas.paste(prod_resized, (card_x, card_y), mask)

    # Top brand pill
    font_brand = _load_font(34, bold=True)
    font_sub = _load_font(28, bold=False)
    font_title = _load_font(46, bold=True)
    font_meta = _load_font(34, bold=True)
    font_cta = _load_font(30, bold=False)

    draw.rounded_rectangle([140, 110, 940, 195], radius=42, fill=(122, 31, 61, 235), outline=(212, 168, 67, 255), width=3)
    draw.text((REEL_W // 2, 152), "MRK DIVINE  •  LADDU GOPAL POSHAK", font=font_brand, fill=(255, 244, 214, 255), anchor="mm")

    # Dynamic slide badge in top-right of product card
    if slide_label:
        lbl = slide_label.upper()[:30]
        badge_font = _load_font(24, bold=True)
        pill_w = max(220, min(620, len(lbl) * 16 + 46))
        draw.rounded_rectangle([card_x + card_w - pill_w - 22, card_y + 22, card_x + card_w - 22, card_y + 74], radius=22, fill=(30, 18, 22, 215))
        draw.text((card_x + card_w - 22 - pill_w // 2, card_y + 48), lbl, font=badge_font, fill=(255, 223, 145, 255), anchor="mm")

    # Bottom info card
    box_top = 1500
    draw.rounded_rectangle(
        [60, box_top, REEL_W - 60, 1805],
        radius=30,
        fill=(32, 12, 20, 225),
        outline=(212, 168, 67, 220),
        width=3,
    )

    title = str(product.get("title", "Designer Poshak")).strip()
    if len(title) > 32:
        title = title[:29] + "..."
    sku = str(product.get("sku", "")).strip()
    min_price = product.get("min_price", 490)
    sizes = product.get("sizes") or [1, 2, 3, 4, 5, 6]
    size_text = f"Sizes {min(sizes)}–{max(sizes)}" if len(sizes) > 1 else f"Size {sizes[0]}"

    draw.text((REEL_W // 2, box_top + 62), title, font=font_title, fill=(255, 255, 255, 255), anchor="mm")
    draw.text(
        (REEL_W // 2, box_top + 132),
        f"Starting ₹{min_price}   |   {size_text}   |   {sku}",
        font=font_meta,
        fill=(255, 215, 115, 255),
        anchor="mm",
    )
    draw.text(
        (REEL_W // 2, box_top + 205),
        "DM to Order or Check Link in Bio",
        font=font_cta,
        fill=(245, 232, 236, 255),
        anchor="mm",
    )
    draw.text(
        (REEL_W // 2, box_top + 258),
        "Handmade Devotional Wear • Pan-India Delivery",
        font=font_sub,
        fill=(210, 190, 198, 255),
        anchor="mm",
    )

    canvas.convert("RGB").save(out_png, format="PNG")


def build_reel(product: dict[str, Any], base_dir: Path, output_mp4: Path) -> Path:
    """Create a 9:16 H.264/AAC MP4 Reel for a product using Pillow + FFmpeg."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary not found in PATH")

    images = product.get("images", [])
    # Prefer up to 4 visual slides (avoid putting Size Guide first, keep up to 4 slides)
    reel_imgs = [im for im in images if im.get("label") != "Size Guide"][:4]
    if not reel_imgs:
        reel_imgs = images[:4]
    if not reel_imgs:
        raise ValueError(f"No images available for product {product.get('id')}")

    # Ensure at least 2 slides for smooth motion (~10.5s - 14s total)
    if len(reel_imgs) == 1:
        reel_imgs = [reel_imgs[0], reel_imgs[0]]

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_dur = len(reel_imgs) * SLIDE_SECONDS

    with tempfile.TemporaryDirectory(prefix="reel_build_") as tmp:
        tmp_dir = Path(tmp)
        frame_paths: list[Path] = []
        for idx, im in enumerate(reel_imgs):
            src = base_dir / im["path"]
            frame_png = tmp_dir / f"slide_{idx:02d}.png"
            _render_reel_frame(src, frame_png, product, im.get("label", ""))
            frame_paths.append(frame_png)

        # Build FFmpeg inputs: each slide looped, with subtle zoom-in + xfade transition
        cmd: list[str] = [ffmpeg_bin, "-y"]
        for fp in frame_paths:
            cmd.extend(["-loop", "1", "-t", f"{SLIDE_SECONDS:.2f}", "-i", str(fp)])

        # Pick a viral Krishna bhajan track from audio/*.m4a if available; fallback to silent AAC
        audio_dir = base_dir / "audio"
        audio_files = sorted(audio_dir.glob("*.m4a")) + sorted(audio_dir.glob("*.mp3")) if audio_dir.exists() else []
        chosen_audio: Path | None = None
        if audio_files:
            sku_num = sum(ord(ch) for ch in str(product.get("sku", product.get("id", "0"))))
            chosen_audio = audio_files[sku_num % len(audio_files)]
            cmd.extend(["-stream_loop", "-1", "-t", f"{total_dur:.2f}", "-i", str(chosen_audio)])
        else:
            cmd.extend(["-f", "lavfi", "-t", f"{total_dur:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])

        filter_parts: list[str] = []
        fade_d = 0.45
        frames_per_slide = int(SLIDE_SECONDS * FPS)
        for idx in range(len(frame_paths)):
            # Gentle zoom from 1.00 to 1.06 on each slide
            filter_parts.append(
                f"[{idx}:v]scale=1144:2034,zoompan=z='min(zoom+0.00055,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_per_slide}:s={REEL_W}x{REEL_H}:fps={FPS},setsar=1,format=yuv420p[v{idx}]"
            )

        if len(frame_paths) == 1:
            last_label = "v0"
        else:
            prev = "v0"
            for idx in range(1, len(frame_paths)):
                offset = idx * SLIDE_SECONDS - idx * fade_d
                out_lbl = f"xf{idx}"
                filter_parts.append(
                    f"[{prev}][v{idx}]xfade=transition=fade:duration={fade_d:.2f}:offset={offset:.2f}[{out_lbl}]"
                )
                prev = out_lbl
            last_label = prev

        audio_idx = len(frame_paths)
        cmd.extend(
            [
                "-filter_complex",
                ";".join(filter_parts),
                "-map",
                f"[{last_label}]",
                "-map",
                f"{audio_idx}:a",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(output_mp4),
            ]
        )

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg failed:\n{proc.stderr[-1500:]}")

    return output_mp4


def build_collection_highlight_reel(
    carousel: dict[str, Any],
    base_dir: Path,
    output_mp4: Path,
    catalog_by_sku: dict[str, Any] | None = None,
) -> Path:
    """Build a 9:16 Highlight Reel from a design's color variants + detail shots with viral Krishna bhajan audio."""
    slides = carousel.get("slides", [])
    highlight_imgs: list[dict[str, str]] = []
    seen_paths: set[str] = set()

    # Pass 1: Cover/front highlight shot for each color variant
    for sl in slides:
        img_rel = sl.get("image_path")
        if img_rel and img_rel not in seen_paths and (base_dir / img_rel).exists():
            color = str(sl.get("color") or "").strip()
            sku = str(sl.get("sku") or "").strip()
            label = f"{color} • {sku}" if color and sku else (color or sku or "Highlight")
            highlight_imgs.append({"path": img_rel, "label": label})
            seen_paths.add(img_rel)

    # Pass 2: Add close-up/handwork highlight shots (skip Size Guide) until 4-5 total slides (~13-16s)
    if catalog_by_sku and len(highlight_imgs) < 4:
        for sl in slides:
            prod = catalog_by_sku.get(sl.get("sku", ""), {})
            for im in prod.get("images", []):
                if im.get("label") == "Size Guide":
                    continue
                img_rel = im.get("path")
                if img_rel and img_rel not in seen_paths and (base_dir / img_rel).exists():
                    color = str(sl.get("color") or "").strip()
                    lbl = f"{color} • {im.get('label', 'Detail')}" if color else str(im.get("label", "Detail"))
                    highlight_imgs.append({"path": img_rel, "label": lbl})
                    seen_paths.add(img_rel)
                    if len(highlight_imgs) >= 4:
                        break
            if len(highlight_imgs) >= 4:
                break

    skus = [str(sl.get("sku", "")) for sl in slides if sl.get("sku")]
    if len(skus) >= 2:
        sku_label = f"{skus[0]}–{skus[-1].split('-')[-1]}"
    elif skus:
        sku_label = skus[0]
    else:
        sku_label = str(carousel.get("id", "Design"))
    synth_product = {
        "id": carousel.get("id", "Design"),
        "sku": sku_label,
        "title": carousel.get("theme", carousel.get("id", "Designer Poshak")),
        "min_price": carousel.get("min_price", 490),
        "sizes": carousel.get("sizes") or [1, 2, 3, 4, 5, 6, 7, 8],
        "images": highlight_imgs[:5],
    }
    return build_reel(synth_product, base_dir, output_mp4)
