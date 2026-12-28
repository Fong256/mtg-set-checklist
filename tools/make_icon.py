"""Generate the application icon (app.ico + app.png) with Pillow."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "app" / "assets"
S = 1024  # supersampled canvas


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def rounded_mask(size: int, box, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle(box, radius=radius, fill=255)
    return mask


def radial_glow(size: int, center, radius: int, color, max_alpha: int) -> Image.Image:
    """Small glow rendered at 1/4 scale for speed."""
    small = size // 4
    cx, cy, rad = center[0] / 4, center[1] / 4, radius / 4
    glow = Image.new("RGBA", (small, small), (0, 0, 0, 0))
    px = glow.load()
    r2 = rad * rad
    for y in range(small):
        dy = y - cy
        for x in range(small):
            dist2 = (x - cx) ** 2 + dy * dy
            if dist2 < r2:
                t = 1.0 - dist2 / r2
                a = int(max_alpha * (t ** 2.2))
                px[x, y] = (color[0], color[1], color[2], a)
    return glow.resize((size, size), Image.Resampling.BICUBIC)


def star_points(cx, cy, outer, inner, points=4, rotation=-math.pi / 2):
    pts = []
    for i in range(points * 2):
        r = outer if i % 2 == 0 else inner
        ang = rotation + i * math.pi / points
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def build_icon() -> Image.Image:
    # Base rounded square with diagonal gradient
    c1, c2, c3 = (44, 39, 92), (26, 26, 60), (11, 13, 24)
    bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(bg)
    for y in range(S):
        t = y / (S - 1)
        col = lerp(c1, c2, min(1.0, t * 1.6)) if t < 0.62 else lerp(c2, c3, (t - 0.62) / 0.38)
        d.line([(0, y), (S, y)], fill=col + (255,))
    # horizontal tint for diagonal feel
    tint = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    td = ImageDraw.Draw(tint)
    for x in range(S):
        t = x / (S - 1)
        td.line([(x, 0), (x, S)], fill=(8, 8, 20, int(70 * t)))
    bg = Image.alpha_composite(bg, tint)

    # violet + gold glows inside the tile
    glow1 = radial_glow(S, (300, 210), 560, (124, 106, 246), 120)
    glow2 = radial_glow(S, (760, 800), 520, (240, 186, 92), 70)
    bg = Image.alpha_composite(bg, glow1)
    bg = Image.alpha_composite(bg, glow2)

    # Clip to rounded square
    radius = 228
    box = (40, 40, S - 40, S - 40)
    mask = rounded_mask(S, box, radius)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    canvas.paste(bg, (0, 0), mask)

    # Gold border (outer gradient approximated with two strokes + highlight)
    border = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border)
    bd.rounded_rectangle(box, radius=radius, outline=(238, 190, 106, 255), width=26)
    # warm highlight on the top half
    hl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.rounded_rectangle((58, 58, S - 58, S - 58), radius=radius - 18, outline=(255, 229, 170, 120), width=6)
    border = Image.alpha_composite(border, hl)
    canvas = Image.alpha_composite(canvas, border)

    # Soft inner shadow ring for depth
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.rounded_rectangle((84, 84, S - 84, S - 84), radius=radius - 44, outline=(255, 255, 255, 16), width=3)
    canvas = Image.alpha_composite(canvas, ring)

    # Check mark: soft shadow, body, highlight
    pts = [(296, 532), (452, 686), (742, 356)]
    w_main = 118

    def stroke(target, pts, width, fill, offset=(0, 0)):
        dd = ImageDraw.Draw(target)
        moved = [(x + offset[0], y + offset[1]) for x, y in pts]
        dd.line(moved, fill=fill, width=width, joint="curve")
        r = width // 2
        for (x, y) in (moved[0], moved[-1], moved[1]):
            dd.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    stroke(shadow, pts, w_main + 18, (5, 6, 12, 170), offset=(0, 22))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas = Image.alpha_composite(canvas, shadow)

    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    stroke(glow, pts, w_main + 34, (247, 198, 110, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    canvas = Image.alpha_composite(canvas, glow)

    check = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    stroke(check, pts, w_main, (243, 197, 112, 255))
    # highlight stroke offset up-left, clipped inside main stroke by drawing thinner
    stroke(check, [(x, y - 10) for x, y in pts], 34, (255, 233, 180, 150))
    canvas = Image.alpha_composite(canvas, check)

    # 4-point sparkle top-right
    spark = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spark)
    sp = star_points(792, 250, 92, 25)
    sd.polygon(sp, fill=(255, 224, 160, 255))
    sd.ellipse((772, 230, 812, 270), fill=(255, 249, 235, 255))
    spark_glow = spark.filter(ImageFilter.GaussianBlur(16))
    canvas = Image.alpha_composite(canvas, spark_glow)
    canvas = Image.alpha_composite(canvas, spark)

    # small secondary sparkle bottom-left
    spark2 = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    s2 = ImageDraw.Draw(spark2)
    s2.polygon(star_points(240, 760, 46, 13), fill=(130, 228, 190, 235))
    canvas = Image.alpha_composite(canvas, spark2)

    return canvas.resize((256, 256), Image.Resampling.LANCZOS)


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    icon = build_icon()
    png_path = ASSETS / "app.png"
    ico_path = ASSETS / "app.ico"
    icon.save(png_path)
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)]
    icon.save(ico_path, format="ICO", sizes=sizes)
    # preview sheet for QA
    preview = Image.new("RGBA", (560, 280), (245, 243, 238, 255))
    preview.paste(icon, (16, 12), icon)
    x = 296
    for sz in (64, 48, 32, 24, 16):
        small = icon.resize((sz, sz), Image.Resampling.LANCZOS)
        preview.paste(small, (x, 24), small)
        x += sz + 14
    preview.save(ASSETS / "icon_preview.png")
    print(f"Wrote {png_path} ({png_path.stat().st_size} B) and {ico_path} ({ico_path.stat().st_size} B)")


if __name__ == "__main__":
    main()
