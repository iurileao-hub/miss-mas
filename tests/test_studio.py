"""The studio, with a real browser and the real wall. Skipped where either one is missing."""

import shutil
import subprocess
from pathlib import Path

import pytest
from listener import listener

from shared.glb import read_glb
from workshop import studio

pytest.importorskip("playwright.sync_api")
if (
    not shutil.which("unshare")
    or subprocess.run([*studio.NO_NETWORK, "true"], capture_output=True).returncode
):
    pytest.skip("this machine cannot take the network away from a process", allow_module_level=True)

SCENES = Path(__file__).with_name("scenes")
GOOD = (SCENES / "umbrella.js").read_text()


def look(folder: Path, code: str, cast=("fridge", "umbrella"), gold=False, wall=None) -> studio.Report:
    (folder / "scene.js").write_text(code)
    return studio.inspect(folder, list(cast), gold, wall)


@pytest.mark.parametrize("gold", [False, True])
def test_a_good_scene_becomes_an_object_and_its_pictures(tmp_path, gold):
    report = look(tmp_path, GOOD, gold=gold)
    assert report.problems == []
    assert report.numbers["pieces"] == 5 and 500 < report.numbers["triangles"] < 2000
    assert 0.6 < report.numbers["radius"] < 0.8 and 0.7 < report.numbers["tall"] < 1.1
    read_glb((tmp_path / "scene.glb").read_bytes())
    assert (tmp_path / "sheet.png").stat().st_size > 20_000
    assert (tmp_path / "cover.webp").read_bytes()[8:12] == b"WEBP"


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (("part(\"umbrella\")", "part(\"parasol\")"), "umbrella"),
        (("0.26, 24, 10,", "0.26, 170, 90,"), "triangles"),
        (("0.26, 0.2, 0.2)", "0.9, 0.2, 0.2)"), "from the center"),
        (("return group;", "return new THREE.Group();"), "empty"),
        (("return group;", "group.add(new THREE.PointLight()); return group;"), "extension"),
        (("return group;", "group.add(new THREE.PerspectiveCamera()); return group;"), "camera"),
        (("return group;", "throw new Error('oh no');"), "oh no"),
        (("return group;", "for (;;) {}"), "too long"),
        (("return group;", "eval('1'); return group;"), "eval"),
    ],
)  # fmt: skip
def test_what_is_wrong_is_said(tmp_path, change, said):
    assert change[0] in GOOD
    report = look(tmp_path, GOOD.replace(*change))
    assert not report.ok and said in " ".join(report.problems)


def test_a_small_scene_passes_with_advice(tmp_path):
    report = look(tmp_path, GOOD.replace("return group;", "group.scale.setScalar(0.7); return group;"))
    assert report.ok and "bigger" in report.advice[0]


def test_s5_nothing_gets_out_of_the_studio(tmp_path):
    with listener() as (port, heard):
        code = (SCENES / "runaway.js").read_text().replace("PORT", str(port))
        look(tmp_path, code, cast=(), wall=[])
        assert "webrtc" in heard, "with the wall down something must get out, or this test proves nothing"
        print("without the wall:", sorted(heard))
        heard.clear()
        report = look(tmp_path, code, cast=())
        assert heard == set()
        assert not report.ok
        assert "tried to reach the outside" in " ".join(report.problems)
