"""Turns the elf's scene.js into an object, and says what is wrong with it."""

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from shared.glb import BadScene, read_glb

TRIANGLES, PIECES, TEXTURES = 25_000, 60, 4
REACH, SMALL, BLANK = 0.82, 0.85, 0.03
SECONDS = 100

# The wall is the kernel: this process has no network but its own, and cannot see the Sprite's socket.
NO_NETWORK = [
    *("unshare", "--map-root-user", "--net", "--mount", "--pid", "--fork", "--kill-child", "sh", "-c"),
    'ip link set lo up; [ ! -d /.sprite ] || mount -t tmpfs none /.sprite || exit 97; exec "$@"',
    "sh",
]
# This list is only the alarm. A scene that names one of these is refused even if the wall stopped it.
WAYS_OUT = re.compile(
    r"\b(fetch|XMLHttpRequest|WebSocket|WebTransport|EventSource|RTCPeerConnection|sendBeacon|Worker|SharedWorker|"
    r"serviceWorker|eval|Function|iframe|import|setTimeout|setInterval|requestAnimationFrame)\b"
)


@dataclass
class Report:
    """What the inspector found. `problems` refuse the scene; `advice` is only for the retouch."""

    problems: list[str] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)
    numbers: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.problems


def inspect(folder: Path, cast: list[str], gold: bool, wall: list[str] | None = None) -> Report:
    """Leaves scene.glb, sheet.png and cover.webp in the folder, when the scene gets that far."""
    report = Report()
    source = folder / "scene.js"
    if not source.exists():
        report.problems.append("there is no scene.js")
        return report
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", source.read_text("utf-8", "replace"), flags=re.S)
    if words := sorted(set(WAYS_OUT.findall(code))):
        report.problems.append(f"not allowed in scene.js: {', '.join(words)}")

    for name in ("scene.glb", "sheet.png", "cover.webp"):
        (folder / name).unlink(missing_ok=True)
    room = [
        sys.executable,
        "-I",
        str(Path(__file__).with_name("room.py")),
        str(folder),
        *(["--gold"] if gold else []),
    ]
    keep = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "PLAYWRIGHT_BROWSERS_PATH")}
    try:
        done = subprocess.run(  # noqa: S603
            [*(NO_NETWORK if wall is None else wall), *room],
            env=keep,
            capture_output=True,
            text=True,
            timeout=SECONDS,
        )
        found = json.loads(done.stdout)
    except subprocess.TimeoutExpired:
        report.problems.append("it took too long to load")
        return report
    except ValueError:
        # Nothing about the scene was learned, so this is our failure and not the elf's.
        raise RuntimeError(
            f"the studio did not open (exit {done.returncode}): {done.stderr[-300:]}"
        ) from None

    if found["tried_to_leave"]:
        report.problems.append(f"it tried to reach the outside: {', '.join(found['tried_to_leave'][:3])}")
    if found["error"]:
        report.problems.append(f"it failed: {found['error']}")
        return report
    report.numbers = {k: found[k] for k in ("radius", "lowest", "tall", "covered")}
    _weigh(folder, cast, report)
    _look(report)
    return report


def _weigh(folder: Path, cast: list[str], report: Report) -> None:
    data = (folder / "scene.glb").read_bytes()
    try:
        scene = read_glb(data)
    except BadScene as error:
        report.problems.append(str(error))
        return
    nodes, meshes, accessors = (scene.get(k, []) for k in ("nodes", "meshes", "accessors"))
    pieces = [piece for node in nodes if "mesh" in node for piece in meshes[node["mesh"]]["primitives"]]
    corners = sum(accessors[p.get("indices", p["attributes"]["POSITION"])]["count"] for p in pieces)
    top = [nodes[i] for i in scene["scenes"][0].get("nodes", [])]
    if len(top) == 1 and "mesh" not in top[0]:
        top = [nodes[i] for i in top[0].get("children", [])]
    names = [node.get("name") for node in top]

    report.numbers |= {
        "kilobytes": len(data) // 1000,
        "triangles": corners // 3,
        "pieces": len(pieces),
        "textures": len(scene.get("images", [])),
    }
    for what, limit in (("triangles", TRIANGLES), ("pieces", PIECES), ("textures", TEXTURES)):
        if report.numbers[what] > limit:
            report.problems.append(f"{report.numbers[what]} {what}, the limit is {limit}")
    if scene.get("cameras") or scene.get("animations"):
        report.problems.append("it has a camera or an animation")
    if missing := [part for part in cast if names.count(part) != 1]:
        report.problems.append(
            f"each of these must be exactly one direct child of the group: {', '.join(missing)}"
        )


def _look(report: Report) -> None:
    seen = report.numbers
    if seen["covered"] < BLANK:
        report.problems.append("it looks empty from the front")
    if seen["radius"] > REACH:
        report.problems.append(f"it reaches {seen['radius']} from the center, the limit is 0.8")
    if seen["tall"] < SMALL:
        report.advice.append(
            f"Seen from the front, the bulk of the scene is only {seen['tall']} tall, and 0.95 is better. "
            "Make the main subject bigger inside the same sphere, and pull in or drop what floats away."
        )
