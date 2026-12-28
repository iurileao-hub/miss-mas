import io
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from shared.contracts import now
from shared.pair import load_pair
from window import handoff, http
from window.store import Store
from workshop.photo_globe import photo_globe
from workshop.window_client import Window

ROOT = Path(__file__).parent.parent
# With the next January 6 that is not tomorrow: these tests must also pass after the one in the example.
PAIR = load_pair(ROOT / "ops" / "pair.example.toml").opening_on(
    date((now() + timedelta(days=361)).year, 1, 6)
)
STORY = "I hid the umbrella in the fridge because the cat was afraid of it"
GLOBE = photo_globe(None)
VOICE = b"OggS" + b"\0" * 200
PHONE = "+12025550123"  # Reserved for fiction, like every 555-01xx number.


def photo(size=(640, 480), **save) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 40, 40)).save(out, "JPEG", **save)
    return out.getvalue()


class Clock:
    """Moves the window's clock forward."""

    def __init__(self):
        self.ahead = timedelta()

    def now(self):
        return now() + self.ahead


class World:
    def __init__(self, home: Path, monkeypatch, pair=PAIR):
        self.clock, self.pair, self.home = Clock(), pair, home
        for module in ("window.store", "window.http", "window.handoff"):
            monkeypatch.setattr(f"{module}.now", self.clock.now)
        self.store = Store(home)
        self.store.set_pair(pair)
        self.links = {p.id: self.store.new_link(p.id) for p in pair.person}
        for p in pair.person:
            self.store.join(p.id, p.name, PHONE)
        self.public = http.create_app(self.store, pair, ROOT / "sample")
        self.handoff = TestClient(handoff.create_app(self.store, pair), base_url="http://handoff")

    def browser(self, person: str | None = None) -> httpx.Client:
        client = TestClient(
            self.public, base_url="https://tree.test", headers={"origin": "https://tree.test"}
        )
        if person:
            assert client.get(f"/t/{self.links[person]}", follow_redirects=False).status_code == 303
        return client

    def open_round(self, files=None, **more) -> str:
        fields = {"question": "What is in the fridge?", "text": STORY} | more
        answer = self.browser("nara").post("/api/rounds", data=fields, files=files)
        assert answer.status_code == 201, answer.text
        return answer.json()["id"]

    def forget_the_yes(self, *people: str) -> None:
        """Puts these people back to before they accepted the invitation."""
        with self.store.write() as db:
            for person in people:
                db.execute("UPDATE person SET joined_at = NULL, phone = NULL WHERE id = ?", (person,))

    @property
    def window(self) -> Window:
        return Window(self.handoff, pause=0)


@pytest.fixture
def world(tmp_path, monkeypatch):
    return World(tmp_path / "data", monkeypatch)
