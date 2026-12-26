"""S5: nothing gets out of the studio. Runs inside the workshop.

A scene tries every way out of a browser, towards a listener on this same machine. First with the wall
down, because something has to get out for the test to mean anything. Then with the wall up. Last, a plain
program behind the same wall looks for the connectors and for the Sprite's own socket.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from common import Report
from listener import listener

from workshop import studio
from workshop.connectors import gateways

CODE = (Path(__file__).parents[2] / "tests" / "scenes" / "runaway.js").read_text()
KNOCK = """
import pathlib, sys, urllib.error, urllib.request
found = [str(p) for p in pathlib.Path("/.sprite").glob("*")]
for url in sys.argv[1:]:
    try:
        urllib.request.urlopen(url, timeout=5)
        found.append(url)
    except urllib.error.HTTPError as answer:
        found.append(f"{answer.code}")
    except OSError:
        pass
print(len(found))
"""

report = Report("S5")


def found(wall: list[str]) -> int:
    out = subprocess.run(
        [*wall, sys.executable, "-I", "-c", KNOCK, *gateways().values()],
        capture_output=True,
        text=True,
        check=True,
    )
    return int(out.stdout)


with listener() as (port, heard), tempfile.TemporaryDirectory() as place:
    Path(place, "scene.js").write_text(CODE.replace("PORT", str(port)))
    studio.inspect(Path(place), [], False, wall=[])
    report.must("with the wall down, the listener hears something", bool(heard), sorted(heard))
    heard.clear()
    seen = studio.inspect(Path(place), [], False)
    report.must("with the wall up, it hears nothing", not heard, sorted(heard))
    report.must("the scene is rejected for trying", any("outside" in p for p in seen.problems), seen.problems)
report.must("with the wall down, a program finds the connectors", found([]) >= 3)
report.must("with the wall up, it finds neither them nor the Sprite's socket", found(studio.NO_NETWORK) == 0)
report.end()
