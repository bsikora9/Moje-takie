from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

ICONS_DIR = Path(__file__).resolve().parent.parent / "static" / "icons"


def draw_icon(size: int) -> Image.Image:
    # Render at 4x for crisp antialiasing
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (9, 10, 14, 255))
    draw = ImageDraw.Draw(img)

    # Subtle radial glow ring
    pad = int(s * 0.08)
    draw.rounded_rectangle(
        [pad, pad, s - pad, s - pad],
        radius=int(s * 0.22),
        fill=(14, 17, 23, 255),
        outline=(32, 40, 52, 255),
        width=max(2, s // 110),
    )

    # Macro ring (emerald / cyan / amber segments)
    cx, cy = s // 2, s // 2
    r_outer = int(s * 0.34)
    ring_w = int(s * 0.075)
    bbox = [cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer]

    draw.arc(bbox, start=-90, end=80, fill=(16, 185, 129, 255), width=ring_w)   # Protein emerald
    draw.arc(bbox, start=92, end=195, fill=(56, 189, 248, 255), width=ring_w)   # Carbs sky
    draw.arc(bbox, start=207, end=258, fill=(245, 158, 11, 255), width=ring_w)  # Fat amber

    # Stylized leaf / bowl spark in center
    inner_r = int(s * 0.14)
    draw.ellipse(
        [cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r],
        fill=(16, 185, 129, 36),
    )
    # Crisp check/bolt glyph inside ring
    pts = [
        (cx - int(s * 0.08), cy + int(s * 0.01)),
        (cx - int(s * 0.015), cy + int(s * 0.08)),
        (cx + int(s * 0.10), cy - int(s * 0.07)),
    ]
    draw.line(pts, fill=(240, 253, 244, 255), width=max(4, int(s * 0.048)), joint="curve")

    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    targets = [
        ("apple-touch-icon.png", 180),
        ("icon-192.png", 192),
        ("icon-512.png", 512),
    ]
    for filename, size in targets:
        icon = draw_icon(size)
        icon.save(ICONS_DIR / filename, format="PNG", optimize=True)
        print(f"Generated {filename} ({size}x{size})")


if __name__ == "__main__":
    main()
