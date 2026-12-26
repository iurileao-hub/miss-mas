import io
import json
import struct
from datetime import UTC, datetime
from math import hypot

import httpx
import pytest
from PIL import Image

from shared.contracts import MAX_COVER, MAX_SCENE, Role
from shared.glb import BadScene, read_glb
from tests.conftest import PAIR, photo
from workshop.night import night
from workshop.photo_globe import photo_globe


def points(data: bytes) -> list[tuple[float, float, float]]:
    scene = read_glb(data)
    start = 20 + struct.unpack_from("<I", data, 12)[0] + 8
    found = []
    for mesh in scene["meshes"]:
        accessor = scene["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
        at = start + scene["bufferViews"][accessor["bufferView"]]["byteOffset"]
        flat = struct.unpack_from(f"<{accessor['count'] * 3}f", data, at)
        found += zip(flat[::3], flat[1::3], flat[2::3], strict=True)
    return found


@pytest.mark.parametrize("size", [None, (1600, 900), (900, 1600), (1000, 1000), (3000, 300)])
def test_the_photo_globe_keeps_the_contract(size):
    scene, cover = photo_globe(photo(size) if size else None)
    assert len(scene) < MAX_SCENE and len(cover) < MAX_COVER
    assert max(hypot(*p) for p in points(scene)) <= 0.8
    parsed = read_glb(scene)
    assert {parsed["nodes"][i]["name"] for i in parsed["scenes"][0]["nodes"]} == {"picture", "rest"}
    with Image.open(io.BytesIO(cover)) as picture:
        assert picture.format == "WEBP" and picture.mode == "RGBA"


def rebuilt(scene: dict) -> bytes:
    text = json.dumps(scene).encode()
    text += b" " * (-len(text) % 4)
    return struct.pack("<4sIIII", b"glTF", 2, 20 + len(text), len(text), 0x4E4F534A) + text


@pytest.mark.parametrize(
    "scene",
    [
        {"asset": {}, "buffers": [{"uri": "https://evil.test/a.bin"}]},
        {"asset": {}, "images": [{"uri": "data:image/png;base64,AAAA"}]},
        {"asset": {}, "extensionsUsed": ["EXT_something"]},
        ["not", "a", "scene"],
    ],
)
def test_a_scene_that_points_outside_is_refused(scene):
    with pytest.raises(BadScene):
        read_glb(rebuilt(scene))


def test_broken_files_are_refused():
    good, _ = photo_globe(None)
    for bad in (
        b"",
        b"glTF",
        good[:-1],
        good + b"\0",
        b"\0" * (MAX_SCENE + 1),
        good.replace(b"glTF", b"fake", 1),
    ):
        with pytest.raises(BadScene):
            read_glb(bad)


def test_mornings_follow_the_pairs_timezone():
    def morning(*moment):
        return PAIR.next_morning(datetime(*moment, tzinfo=UTC)).astimezone(UTC)

    assert morning(2026, 12, 27, 1) == datetime(2026, 12, 27, 10, tzinfo=UTC)  # 22:00 of the 26th
    assert morning(2026, 12, 27, 9, 59) == datetime(2026, 12, 27, 10, tzinfo=UTC)
    assert morning(2026, 12, 27, 10) == datetime(2026, 12, 28, 10, tzinfo=UTC)
    assert PAIR.opening().astimezone(UTC) == datetime(2027, 1, 6, 10, tzinfo=UTC)


def test_a_night_hangs_an_ornament_and_one_broken_round_does_not_stop_the_others(
    world, tmp_path, monkeypatch
):
    teo = world.browser("teo")
    for text in ("first", "second"):
        rid = world.open_round(question=text)
        assert teo.post(f"/api/rounds/{rid}/guess", data={"text": "A guess"}).status_code == 204
    window, fetch, broke = world.window, world.window.file, []

    def fetch_with_one_failure(round_id, role):
        if role == Role.STORY and not broke:
            broke.append(round_id)
            raise httpx.ReadError("the line dropped")
        return fetch(round_id, role)

    monkeypatch.setattr(window, "file", fetch_with_one_failure)
    assert night(window, PAIR, tmp_path / "runs") == 1
    states = [r["state"] for r in world.store.rounds()]
    assert sorted(states) == ["hung", "making"]
