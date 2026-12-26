"""Runs alone, in a process with no network. Turns scene.js into an object, then measures and draws it.

    python -I room.py FOLDER [--gold]

Two pages. The first runs the elf's code and hands back a file. The second never sees that code: it opens
the file with the same glass and light the phone uses, so what it measures is what people get.
Prints one line of JSON. Uses nothing but Playwright and the standard library.
"""

import base64
import json
import os
import sys
from pathlib import Path
from threading import Timer

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
WINDOW = HERE.parents[1] / "window" / "web"
HOME = "http://studio.invalid/"
FLAGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
EXPORT_SECONDS, DRAW_SECONDS = 20, 50
KINDS = {"js": "text/javascript", "glb": "model/gltf-binary"}


class Failed(Exception):
    """What the page itself said went wrong."""


def main(folder: Path, gold: bool) -> dict:
    report: dict = {"tried_to_leave": [], "error": None}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=FLAGS)
        try:
            files = {
                "make": b"<!doctype html><script type=module src=/make.js></script>",
                "make.js": (HERE / "make.js").read_bytes(),
                "all.js": next(HERE.glob("vendor/three-all-*.js")).read_bytes(),
                "scene.js": (folder / "scene.js").read_bytes(),
            }
            made = _run(browser, files, report["tried_to_leave"], "make", EXPORT_SECONDS)
            glb = base64.b64decode(made["glb"])
            (folder / "scene.glb").write_bytes(glb)

            files = {
                "draw": b"<!doctype html><script type=module src=/draw.js></script>",
                "draw.js": (HERE / "draw.js").read_bytes(),
                "scene.glb": glb,
            }
            for path in [*WINDOW.glob("vendor/*.js"), *WINDOW.glob("tree/*.js")]:
                files[f"window/{path.relative_to(WINDOW)}"] = path.read_bytes()
            drawn = _run(browser, files, [], "draw", DRAW_SECONDS, "?gold" if gold else "")
            (folder / "sheet.png").write_bytes(base64.b64decode(drawn.pop("sheet")))
            (folder / "cover.webp").write_bytes(base64.b64decode(drawn.pop("cover")))
            report |= drawn
        except Failed as error:
            report["error"] = str(error)[:300]
        finally:
            browser.close()
    return report


def _run(browser, files: dict[str, bytes], tried: list[str], name: str, limit: int, query: str = "") -> dict:
    """Opens a page that starts by itself, and waits outside it: a scene that never ends cannot hold us."""
    context = browser.new_context(service_workers="block", accept_downloads=False)

    def answer(route):
        path = route.request.url.removeprefix(HOME).split("?")[0]
        if path in files:
            kind = KINDS.get(path.rpartition(".")[2], "text/html")
            route.fulfill(body=files[path], content_type=kind)
        elif path != "favicon.ico":
            tried.append(route.request.url[:120])
            route.abort()
        else:
            route.abort()

    def socket(connection):
        tried.append(connection.url[:120])
        connection.close()

    context.route("**/*", answer)
    context.route_web_socket("**/*", socket)
    page = context.new_page()
    context.on("page", lambda other: tried.append("a new window") or other.close())
    # A scene that never ends leaves the browser deaf, and Playwright waits with it. So the clock is ours.
    clock = Timer(limit, _give_up, [tried])
    clock.start()
    page.goto(HOME + name + query, wait_until="commit")
    done = page.wait_for_function("() => globalThis.done", timeout=0).json_value()
    clock.cancel()
    if "error" in done:
        raise Failed(done["error"])
    context.close()
    return done


def _give_up(tried: list[str]) -> None:
    """Leaves at once. The browser goes too: this process is the first one in its own process namespace."""
    print(json.dumps({"tried_to_leave": tried, "error": "it took too long"}), flush=True)
    os._exit(0)


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]), "--gold" in sys.argv[2:])))
