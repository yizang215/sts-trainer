# -*- coding: utf-8 -*-
"""Generate a custom spire/flame themed icon for STS Trainer."""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

OUT_ICO = Path(__file__).resolve().parent.parent / "assets" / "sts_trainer.ico"
OUT_PNG = Path(__file__).resolve().parent.parent / "assets" / "sts_trainer_preview.png"


def make_icon(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded dark obsidian background with subtle crimson-ember radial glow
    pad = int(size * 0.04)
    radius = int(size * 0.19)
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bg)
    bdraw.rounded_rectangle([pad, pad, size - pad, size - pad], radius=radius, fill=(17, 19, 26, 255))

    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = size // 2, int(size * 0.54)
    for r, col in [
        (int(size * 0.42), (165, 38, 28, 70)),
        (int(size * 0.30), (235, 92, 34, 95)),
        (int(size * 0.18), (255, 190, 72, 110)),
    ]:
        gdraw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    glow = glow.filter(ImageFilter.GaussianBlur(size * 0.07))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([pad, pad, size - pad, size - pad], radius=radius, fill=255)
    img.paste(bg, (0, 0), mask)
    img = Image.alpha_composite(img, Image.composite(glow, Image.new("RGBA", (size, size), (0, 0, 0, 0)), mask))

    d = ImageDraw.Draw(img)

    # Outer flame aura behind the spire
    flame_outer = [
        (size * 0.50, size * 0.13),
        (size * 0.62, size * 0.30),
        (size * 0.72, size * 0.44),
        (size * 0.70, size * 0.64),
        (size * 0.61, size * 0.78),
        (size * 0.50, size * 0.84),
        (size * 0.39, size * 0.78),
        (size * 0.30, size * 0.64),
        (size * 0.28, size * 0.44),
        (size * 0.38, size * 0.30),
    ]
    flame_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    fd = ImageDraw.Draw(flame_layer)
    fd.polygon(flame_outer, fill=(224, 68, 32, 210))
    flame_mid = [
        (size * 0.50, size * 0.22),
        (size * 0.60, size * 0.38),
        (size * 0.64, size * 0.57),
        (size * 0.57, size * 0.74),
        (size * 0.50, size * 0.79),
        (size * 0.43, size * 0.74),
        (size * 0.36, size * 0.57),
        (size * 0.40, size * 0.38),
    ]
    fd.polygon(flame_mid, fill=(255, 148, 38, 225))
    flame_layer = flame_layer.filter(ImageFilter.GaussianBlur(size * 0.012))
    img = Image.alpha_composite(img, flame_layer)
    d = ImageDraw.Draw(img)

    # Stylized gothic spire silhouette (obsidian + gold highlight edge)
    spire_dark = [
        (size * 0.50, size * 0.14),
        (size * 0.555, size * 0.38),
        (size * 0.59, size * 0.50),
        (size * 0.575, size * 0.56),
        (size * 0.625, size * 0.73),
        (size * 0.665, size * 0.85),
        (size * 0.335, size * 0.85),
        (size * 0.375, size * 0.73),
        (size * 0.425, size * 0.56),
        (size * 0.41, size * 0.50),
        (size * 0.445, size * 0.38),
    ]
    d.polygon(spire_dark, fill=(20, 22, 30, 255), outline=(255, 200, 96, 220))

    # Left lit facet for crisp 3D depth
    spire_left = [
        (size * 0.50, size * 0.14),
        (size * 0.445, size * 0.38),
        (size * 0.41, size * 0.50),
        (size * 0.425, size * 0.56),
        (size * 0.375, size * 0.73),
        (size * 0.335, size * 0.85),
        (size * 0.50, size * 0.85),
    ]
    d.polygon(spire_left, fill=(44, 48, 66, 255))

    # Glowing core heart / key windows on the spire
    for wy, wr, col in [
        (0.41, 0.026, (255, 232, 148, 255)),
        (0.56, 0.032, (255, 118, 52, 255)),
        (0.70, 0.036, (255, 210, 92, 255)),
    ]:
        y = size * wy
        r = size * wr
        d.polygon(
            [(cx, y - r * 1.35), (cx + r * 0.85, y), (cx, y + r * 1.35), (cx - r * 0.85, y)],
            fill=col,
        )

    # Floating ember sparks
    sparks = [(0.24, 0.34, 0.014), (0.76, 0.28, 0.012), (0.73, 0.52, 0.010), (0.28, 0.58, 0.011), (0.63, 0.20, 0.009)]
    for sx, sy, sr in sparks:
        x, y, r = size * sx, size * sy, size * sr
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 224, 130, 240))

    # Subtle outer metallic frame ring
    d.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        outline=(235, 165, 72, 200),
        width=max(2, int(size * 0.014)),
    )

    return img


def main() -> None:
    OUT_ICO.parent.mkdir(parents=True, exist_ok=True)
    img = make_icon(512)
    img.save(OUT_PNG, format="PNG")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(OUT_ICO, format="ICO", sizes=sizes)
    print(f"Saved icon: {OUT_ICO} ({OUT_ICO.stat().st_size} bytes)")
    print(f"Saved preview: {OUT_PNG} ({OUT_PNG.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
