"""Original, deterministic botanical illustrations for offline pipeline checks."""

from math import cos, radians, sin
from random import Random

from .photo_pilot import pilot_grid


# Plant geometry stays fixed across lighting conditions. These are fictional plants.
# Number of lobes, centre-to-tip length, half-width and tilt in degrees.
FORMS = {
    "c1": (7, 77, 13, -10), "c2": (5, 78, 16, 8), "c3": (7, 69, 12, 5),
    "c4": (7, 76, 14, -5), "o1": (1, 65, 36, 12), "o2": (1, 74, 28, -14),
    "o3": (1, 70, 40, -18), "o4": (1, 58, 27, 8), "o5": (1, 72, 34, -9),
    "u1": (5, 74, 13, -8),
}


def render(plant, lighting):
    """Return an RGB illustration and its separate, known foreground mask."""
    from PIL import Image, ImageDraw, ImageFilter

    count, length, width, tilt = FORMS[plant]
    rng = Random(plant)
    scale = 3
    size = (240 * scale, 180 * scale)
    leaf = Image.new("RGBA", size)
    draw = ImageDraw.Draw(leaf)
    base = 99 if count > 1 else 152
    def xy(x, y):
        return round(x * scale), round(y * scale)

    # A curved stalk and asymmetric tapered blades around a shared junction.
    stem = [xy(120 + 16 * t * t, base + (171 - base) * t) for t in (i / 60 for i in range(61))]
    draw.line(stem, fill="#87572f", width=7)
    draw.line(stem, fill="#d4a865", width=3)
    for j in sorted(range(count), key=lambda k: -abs(k - count // 2)):
        offset = j - count // 2
        angle = radians(tilt + offset * (44 if count == 7 else 54) + rng.uniform(-3, 3))
        radius = length * (1 - 0.105 * abs(offset)) if count > 1 else length * 1.84
        bend = rng.uniform(-6, 6)
        def blade(t, side):
            w = width * (1 - 0.04 * abs(offset)) * max(0, sin(t * 3.141593)) ** (0.87 if count > 1 else 0.67)
            across = side * w * (1.15 - 0.35 * t) + bend * sin(t * 3.141593)
            return xy(120 + radius * t * sin(angle) + across * cos(angle),
                      base - radius * t * cos(angle) + across * sin(angle))

        for side in (-1, 1):
            for i in range(100):
                t, u = i / 100, (i + 1) / 100
                light = int(23 * t + 8 * sin(5 * t) + rng.uniform(-4, 4) - side * 8)
                draw.polygon([blade(t, 0), blade(t, side), blade(u, side), blade(u, 0)],
                             fill=(35 + light, 91 + light, 46 + light // 2))
            for i in range(1, 16):
                t = i / 18
                draw.line([blade(t + min(0.11, (1 - t) / 2) * k / 10, side * k / 11)
                           for k in range(11)], fill="#72974b", width=1 if count > 1 else 2)
        draw.line([blade(i / 50, 0) for i in range(50)], fill="#91ad58", width=2)
    alpha = leaf.getchannel("A")
    paper = Image.new("RGB", size, "#f3f0e4" if lighting == "sun" else "#d3d8da")
    shadow = Image.new("L", size)
    shadow.paste(alpha, (8, 12))
    paper.paste("#b8b9a5", (0, 0, *size), shadow.filter(ImageFilter.GaussianBlur(10)))
    rgb = leaf.convert("RGB")
    if lighting == "shade":
        rgb = rgb.point(lambda v: int(v * 0.66))
    paper.paste(rgb, mask=alpha)
    ref = alpha.resize(pilot_grid(size), Image.Resampling.BOX)
    bits = [int(v >= 128) for v in ref.tobytes()]
    return paper, [bits[i:i + ref.width] for i in range(0, len(bits), ref.width)]
