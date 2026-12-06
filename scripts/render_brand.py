"""Render the integration icon into the integration's brand/ folder (used by HA 2026.3+).

Run with: python3 scripts/render_brand.py  (needs Pillow)
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).parent.parent / "custom_components" / "legacy_advantage_air" / "brand"
S = 2048  # drawn large and scaled down for smooth edges
WHITE = (255, 255, 255, 255)
TOP, BOTTOM = (13, 110, 186), (41, 171, 226)


def render() -> Image.Image:
    # Blue gradient rounded square.
    gradient = Image.new("RGBA", (S, S))
    draw = ImageDraw.Draw(gradient)
    for y in range(S):
        t = y / (S - 1)
        colour = tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM, strict=True))
        draw.line([(0, y), (S, y)], fill=(*colour, 255))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=S * 0.22, fill=255)
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(gradient, (0, 0), mask)
    draw = ImageDraw.Draw(icon)

    # Thermostat-style open ring with rounded ends.
    pad, width = S * 0.16, int(S * 0.07)
    draw.arc([pad, pad, S - pad, S - pad], start=135, end=405, fill=WHITE, width=width)
    ring_radius = (S - 2 * pad) / 2 - width / 2
    for angle in (135, 405):
        x = S / 2 + ring_radius * math.cos(math.radians(angle))
        y = S / 2 + ring_radius * math.sin(math.radians(angle))
        draw.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=WHITE)

    # Three zones, opened by different amounts.
    bar_width, base = S * 0.085, S * 0.66
    for i, height in enumerate((0.20, 0.30, 0.14)):
        x = S * (0.355 + i * 0.145)
        draw.rounded_rectangle(
            [x - bar_width / 2, base - S * height, x + bar_width / 2, base],
            radius=bar_width / 2,
            fill=WHITE,
        )
    return icon


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    icon = render()
    icon.resize((256, 256), Image.LANCZOS).save(OUT / "icon.png", optimize=True)
    icon.resize((512, 512), Image.LANCZOS).save(OUT / "icon@2x.png", optimize=True)
    print(f"Wrote {OUT / 'icon.png'} and {OUT / 'icon@2x.png'}")
