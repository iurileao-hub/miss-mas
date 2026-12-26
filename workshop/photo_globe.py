"""The ornament that never fails: the clue itself, printed, standing in the snow. No AI."""

import io
from math import cos, hypot, pi, sin

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from workshop.glb import Mesh, write_glb

GROUND = -0.45
REACH = 0.76
"""Everything stays this close to the center. The contract allows 0.8."""
SNOW, PAPER, WOOD = (0.93, 0.96, 1.0), (0.97, 0.96, 0.93), (0.42, 0.25, 0.16)
LEAN = 0.12


def photo_globe(photo: bytes | None) -> tuple[bytes, bytes]:
    """The scene and its cover. Without a photo, the print shows a question mark."""
    print_ = _print(photo)
    return _scene(print_), _cover(print_)


def _print(photo: bytes | None) -> Image.Image:
    """The picture as a paper print, with a white border that is wider at the bottom."""
    if photo:
        with Image.open(io.BytesIO(photo), formats=["JPEG"]) as original:
            picture = original.convert("RGB")
        picture.thumbnail((460, 460), Image.Resampling.LANCZOS)
    else:
        picture = Image.new("RGB", (400, 400), (142, 32, 44))
        ImageDraw.Draw(picture).text(
            (200, 200), "?", font=ImageFont.load_default(300), fill=(250, 246, 238), anchor="mm"
        )
    width, height = picture.size
    border, foot = 18, 34
    paper = Image.new("RGB", (width + 2 * border, height + border + foot), (248, 246, 240))
    paper.paste(picture, (border, border))
    return paper


def _size(paper: Image.Image) -> tuple[float, float]:
    """The largest print whose four corners still fit in the globe."""
    ratio, height, bottom = paper.width / paper.height, 1.2, GROUND + 0.02
    while hypot(ratio * height / 2, max(-bottom, bottom + height), 0.12) > REACH:
        height *= 0.98
    return ratio * height, height


def _scene(paper: Image.Image) -> bytes:
    width, height = _size(paper)
    bottom, half = GROUND + 0.02, width / 2

    def lean(x: float, y: float, z: float) -> tuple[float, float, float]:
        return x, bottom + y * cos(LEAN), z + 0.06 - y * sin(LEAN)

    front, back = 0.012, -0.012
    face = [
        lean(-half, 0, front),
        lean(half, 0, front),
        lean(half, height, front),
        lean(-half, height, front),
    ]
    rear = [lean(-half, 0, back), lean(half, 0, back), lean(half, height, back), lean(-half, height, back)]
    toward = (0.0, sin(LEAN), cos(LEAN))
    away = (0.0, -sin(LEAN), -cos(LEAN))
    picture = Mesh(
        "print", face, [toward] * 4, [(0, 1, 2), (0, 2, 3)], roughness=0.55,
        uv=[(0, 1), (1, 1), (1, 0), (0, 0)],
    )  # fmt: skip
    paper_back = Mesh("print_back", rear, [away] * 4, [(0, 2, 1), (0, 3, 2)], PAPER)
    leg = _leg(lean(0, height * 0.72, back), (0.0, GROUND, -0.3))

    jpeg = io.BytesIO()
    small = paper.copy()
    small.thumbnail((512, 512), Image.Resampling.LANCZOS)
    small.save(jpeg, "JPEG", quality=86)
    return write_glb(
        [picture, paper_back, leg, _snow()],
        {"picture": ["print", "print_back"], "rest": ["leg", "snow"]},
        jpeg.getvalue(),
    )


def _leg(top: tuple[float, float, float], foot: tuple[float, float, float]) -> Mesh:
    """The strut that holds the print from behind, seen when someone turns the globe."""
    wide, thick = 0.035, 0.012
    points = [
        (x, y + dy, z)
        for (_, y, z), dy in ((top, 0.0), (foot, 0.0))
        for x, dy in ((-wide, thick), (wide, thick), (wide, -thick), (-wide, -thick))
    ]
    faces, corners, normals = [], [], []
    for a, b, c, d in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        quad = [points[i] for i in (a, b, c, d)]
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = quad[0], quad[1], quad[2]
        u, v = (bx - ax, by - ay, bz - az), (cx - ax, cy - ay, cz - az)
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        size = hypot(*n) or 1.0
        middle = tuple(sum(p[i] for p in quad) / 4 for i in range(3))
        center = tuple(sum(p[i] for p in points) / 8 for i in range(3))
        out = 1 if sum(n[i] * (middle[i] - center[i]) for i in range(3)) >= 0 else -1
        at = len(corners)
        corners += quad
        normals += [tuple(out * value / size for value in n)] * 4
        faces += (
            [(at, at + 1, at + 2), (at, at + 2, at + 3)]
            if out > 0
            else [(at, at + 2, at + 1), (at, at + 3, at + 2)]
        )
    return Mesh("leg", corners, normals, faces, WOOD)


def _snow(rings: int = 8, sides: int = 40) -> Mesh:
    """A soft mound with a rounded edge, wide enough to touch the glass."""
    profile = [(0.60 * i / rings, GROUND + 0.035 * cos(pi * i / rings / 2)) for i in range(rings + 1)]
    profile += [(0.585, GROUND - 0.03), (0.53, GROUND - 0.07)]
    points, normals = [], []
    for i, (radius, y) in enumerate(profile):
        (r0, y0), (r1, y1) = profile[max(i - 1, 0)], profile[min(i + 1, len(profile) - 1)]
        slope = hypot(r1 - r0, y1 - y0)
        out, up = -(y1 - y0) / slope, (r1 - r0) / slope
        for side in range(sides):
            angle = 2 * pi * side / sides
            wave = 0.008 * sin(3 * angle) * sin(pi * min(i, rings) / rings)
            points.append((radius * cos(angle), y + wave, radius * sin(angle)))
            normals.append((out * cos(angle), up, out * sin(angle)))
    faces = []
    for ring in range(len(profile) - 1):
        for side in range(sides):
            a, b = ring * sides + side, ring * sides + (side + 1) % sides
            faces += [(a, b, b + sides), (a, b + sides, a + sides)]
    return Mesh("snow", points, normals, [f for f in faces if len({points[i] for i in f}) == 3], SNOW)


def _cover(paper: Image.Image, size: int = 480) -> bytes:
    """What the tree shows from afar. The glass around it belongs to the viewer."""
    big = size * 2
    canvas = Image.new("RGBA", (big, big))
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((big * 0.13, big * 0.68, big * 0.87, big * 0.90), fill=(206, 220, 238, 255))
    draw.ellipse((big * 0.13, big * 0.66, big * 0.87, big * 0.86), fill=(240, 246, 253, 255))

    width, height = _size(paper)
    card = paper.resize((int(width * big * 0.56), int(height * big * 0.56)), Image.Resampling.LANCZOS)
    card = card.convert("RGBA").rotate(3, Image.Resampling.BICUBIC, expand=True)
    x, y = (big - card.width) // 2, int(big * 0.79) - card.height
    shade = Image.new("RGBA", canvas.size)
    shade.paste((40, 60, 95, 110), (x + 14, y + 16), card.getchannel("A"))
    canvas.alpha_composite(shade.filter(ImageFilter.GaussianBlur(12)))
    canvas.alpha_composite(card, (x, y))
    drift = ImageDraw.Draw(canvas)
    drift.ellipse((big * 0.24, big * 0.765, big * 0.60, big * 0.84), fill=(247, 250, 255, 255))
    drift.ellipse((big * 0.46, big * 0.772, big * 0.78, big * 0.85), fill=(240, 246, 253, 255))

    out = io.BytesIO()
    canvas.resize((size, size), Image.Resampling.LANCZOS).save(out, "WEBP", quality=84)
    return out.getvalue()
