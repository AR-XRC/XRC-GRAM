#!/usr/bin/env python3
"""Generate XRC GRAM launcher icons (navy/turquoise video style, no Telegram plane/logo)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SRC = Path(__file__).resolve().parent.parent / "upstream"
RES = SRC / "TMessagesProj/src/main/res"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NAVY1, NAVY2, SURFACE = (4, 9, 24), (7, 18, 46), (11, 30, 66)
TURQ, SKY, PURPLE, PINK, GOLD, TEXT = (45, 212, 191), (56, 189, 248), (139, 124, 246), (244, 114, 182), (245, 196, 81), (244, 247, 255)

def gradient(size):
    img = Image.new("RGB", (size, size))
    d = ImageDraw.Draw(img)
    for y in range(size):
        t = y / max(size - 1, 1)
        d.line([(0, y), (size, y)], fill=tuple(int(NAVY2[i] + (NAVY1[i] - NAVY2[i]) * t) for i in range(3)))
    return img.convert("RGBA")

def draw_mark(img, scale=1.0):
    """Colorful slide chips + XRC wordmark, centered. scale<1 leaves adaptive-icon safe zone."""
    s = img.size[0]
    d = ImageDraw.Draw(img)
    cx, cy = s / 2, s / 2
    w = s * 0.62 * scale
    # slide chips row above wordmark
    chip_w, chip_h, gap = w * 0.20, s * 0.045 * scale, w * 0.06
    total = chip_w * 4 + gap * 3
    x = cx - total / 2
    y = cy - s * 0.24 * scale
    for color in (TURQ, SKY, PURPLE, PINK):
        d.rounded_rectangle([x, y, x + chip_w, y + chip_h], radius=chip_h / 2, fill=color + (255,))
        x += chip_w + gap
    # XRC
    font = ImageFont.truetype(FONT, int(s * 0.30 * scale))
    d.text((cx, cy + s * 0.02 * scale), "XRC", font=font, fill=TEXT + (255,), anchor="mm")
    # turquoise underline with gold tip
    uw, uh = w * 0.72, s * 0.035 * scale
    uy = cy + s * 0.20 * scale
    d.rounded_rectangle([cx - uw / 2, uy, cx + uw / 2, uy + uh], radius=uh / 2, fill=TURQ + (255,))
    d.ellipse([cx + uw / 2 - uh, uy, cx + uw / 2, uy + uh], fill=GOLD + (255,))
    return img

def full_icon(size, round_mask=False):
    img = draw_mark(gradient(size), scale=0.92)
    if round_mask:
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(img, (0, 0), mask)
        return out
    return img

def foreground(size):
    return draw_mark(Image.new("RGBA", (size, size), (0, 0, 0, 0)), scale=0.78)

DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
for dens, px in DENSITIES.items():
    m = RES / f"mipmap-{dens}"
    full_icon(px).save(m / "ic_launcher.png")
    full_icon(px, round_mask=True).save(m / "ic_launcher_round.png")
    fg = int(px * 108 / 48)
    foreground(fg).save(m / "icon_foreground.png")
    foreground(fg).save(m / "icon_foreground_round.png")
    foreground(fg).save(m / "icon_foreground_sa.png")
    # blank the old plane-shaped background clips so no Telegram plane shows through
    for clip in ("icon_background_clip.png", "icon_background_clip_round.png"):
        p = m / clip
        if p.exists():
            Image.new("RGBA", Image.open(p).size, (0, 0, 0, 0)).save(p)
    dr = RES / f"drawable-{dens}" / "ic_launcher_dr.webp"
    if dr.exists():
        full_icon(px).save(dr, "WEBP", lossless=True)
    print(dens, px, "ok")

# preview master for documentation
full_icon(512).save(Path(__file__).resolve().parent / "xrc-gram-icon-preview.png")
print("preview saved")
