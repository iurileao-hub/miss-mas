"""A plain candle, for a story that hurts.

The tree draws its own. This one is for Box, and its cover for phones without 3D.
"""

import io
from functools import cache
from math import cos, pi, sin

from PIL import Image, ImageDraw, ImageFilter

from workshop.glb import Mesh, write_glb

GROUND = -0.45


@cache
def candle() -> tuple[bytes, bytes]:
    """The scene and its cover."""
    meshes = [
        _drum("dish", 0.34, 0.31, GROUND, GROUND + 0.05, (0.79, 0.57, 0.23)),
        _drum("wax", 0.11, 0.1, GROUND + 0.05, 0.3, (0.97, 0.93, 0.83)),
        _drum("flame", 0.045, 0.004, 0.33, 0.5, (1.0, 0.8, 0.35)),
    ]
    pixel = io.BytesIO()
    Image.new("RGB", (1, 1), "white").save(pixel, "JPEG")
    return write_glb(meshes, {"candle": [m.name for m in meshes]}, pixel.getvalue()), _cover()


def _drum(name: str, below: float, above: float, low: float, high: float, color) -> Mesh:
    around = [(cos(2 * pi * i / 24), sin(2 * pi * i / 24)) for i in range(25)]
    points = [(x * below, low, z * below) for x, z in around] + [
        (x * above, high, z * above) for x, z in around
    ]
    normals = [(x, 0.0, z) for x, z in around] * 2
    faces = [face for i in range(24) for face in ((i, i + 25, i + 1), (i + 1, i + 25, i + 26))]
    top = len(points)
    points += [(0.0, high, 0.0), *((x * above, high, z * above) for x, z in around)]
    normals += [(0.0, 1.0, 0.0)] * 26
    faces += [(top, top + i + 2, top + i + 1) for i in range(24)]
    return Mesh(name, points, normals, faces, color)


def _cover() -> bytes:
    size = 960
    glow, picture = Image.new("RGBA", (size, size)), Image.new("RGBA", (size, size))
    ImageDraw.Draw(glow).ellipse((330, 60, 630, 360), fill=(255, 176, 70, 150))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((270, 700, 690, 800), fill=(201, 146, 58))
    draw.ellipse((300, 706, 660, 776), fill=(166, 112, 38))
    draw.rounded_rectangle((415, 330, 545, 756), 26, fill=(247, 236, 212))
    draw.line((480, 335, 480, 300), fill=(42, 26, 16), width=8)
    draw.polygon([(480, 130), (520, 240), (500, 306), (460, 306), (440, 240)], fill=(255, 233, 176))
    out = io.BytesIO()
    whole = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(48)), picture)
    whole.resize((480, 480), Image.Resampling.LANCZOS).save(out, "WEBP", quality=88)
    return out.getvalue()
