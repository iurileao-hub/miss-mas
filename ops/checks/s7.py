"""S7: nobody reaches a sealed story, or a voice before opening day.

Opens a round with a written story that carries a mark, and looks for the mark everywhere a browser
can go. Only makes sense on an invented pair, and leaves its round behind. Both must have accepted the
invitation. Reads from stdin, one per line: the window's address, and the paths of the two private links.

It never sees an ornament that already has voices. `test_voices_wait_for_opening_day` covers that.
"""

import secrets
import sys

import httpx
from common import Report, inside, settings

args, report = settings(), Report("S7")
base, *links = [line.strip() for line in sys.stdin if line.strip()]
mark = f"sealed-{secrets.token_hex(8)}"


def browser(link: str | None = None) -> httpx.Client:
    client = httpx.Client(base_url=base, timeout=30, headers={"origin": base})
    if link and client.get(link).status_code != 303:
        sys.exit("S7 needs two links that work")
    return client


if len(links) != 2:
    sys.exit(__doc__)
teller, guesser, stranger = browser(links[0]), browser(links[1]), browser()
report.must(
    "both links open the tree", not any(b.get("/api/tree").json()["sample"] for b in (teller, guesser))
)
fields = {"question": "What did I leave on the roof?", "text": f"It was the ladder. {mark}"}
opened = teller.post("/api/rounds", data=fields)
if opened.status_code == 409:
    sys.exit("S7 needs two people who have accepted the invitation")
rid = opened.raise_for_status().json()["id"]

paths = [
    "/", "/api/tree", f"/api/rounds/{rid}", f"/api/rounds/{rid}/story", f"/api/rounds/{rid}/clue",
    f"/api/rounds/{rid}/guess", f"/api/rounds/{rid}/files/story", f"/rounds/{rid}/files/story",
    f"/api/ornaments/{rid}/voices", f"/api/ornaments/{rid}/voices/story", f"/ornaments/{rid}/scene.glb",
    f"/files/{rid}/story", f"/data/files/{rid}/story", "/..%2f..%2fdata/window.db",
    "/sample/..%2f..%2f..%2fdata/window.db",
    "/window.db", "/openapi.json",
]  # fmt: skip


def look(when: str) -> None:
    for who, client in (("the storyteller", teller), ("the guesser", guesser), ("a stranger", stranger)):
        answers = [client.get(path) for path in paths]
        leaked = [str(a.url.path) for a in answers if mark in a.text]
        voices = [a.status_code for a in answers if a.url.path.endswith(("/voices", "/voices/story"))]
        report.must(f"{when}, {who} finds no story", not leaked, leaked or "")
        report.must(f"{when}, {who} finds no voice", voices == [404, 404], voices)


look("before the guess")
report.must(
    "a stranger cannot guess",
    stranger.post(f"/api/rounds/{rid}/guess", data={"text": "a"}).status_code == 404,
)
report.must(
    "the storyteller cannot guess",
    teller.post(f"/api/rounds/{rid}/guess", data={"text": "a"}).status_code == 409,
)
sent = guesser.post(f"/api/rounds/{rid}/guess", data={"text": "The cat, waiting for the moon"})
report.must("the guesser can", sent.status_code == 204, sent.status_code)
look("after the guess")

fetch = "import sys, urllib.request; print(urllib.request.urlopen(sys.argv[1], timeout=20).read().decode())"
handoff = f"http://handoff--{args.window}--default.sprite.internal/rounds/{rid}/files/story"
report.must(
    "the story was there all along: the workshop can read it",
    mark in inside(args.org, args.workshop, "python3", "-c", fetch, handoff),
)
report.end()
