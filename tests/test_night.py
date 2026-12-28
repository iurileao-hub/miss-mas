"""A whole night with a real window. Claude, Deepgram, Box, the elf and the studio are played by us."""

import asyncio
import json
import logging
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from claude_agent_sdk import ResultMessage

from shared.contracts import Kind, Role, now
from tests.conftest import PAIR, STORY, VOICE, photo
from workshop import elf, studio
from workshop.brief import MODEL, Brief, Look
from workshop.keep import keep
from workshop.listen import Unclear, listen
from workshop.night import Outside, night
from workshop.photo_globe import photo_globe
from workshop.voices import caption
from workshop.window_client import Window

GLOBE = photo_globe(None)
BRIEF = {
    "clue_object": "a fridge", "guess": "A cake.", "truth": "An umbrella.",
    "distance": "miss", "tone": "play",
    "scene": "An umbrella in a fridge.", "avoid": ["the cat's name"], "best_line": "the cat was afraid of it",
    "cast": [{"part": "umbrella", "said": ["umbrella", "it"]}],
}  # fmt: skip


class Cast:
    """Everyone outside our code, and what each one was asked."""

    def __init__(self, monkeypatch):
        self.brief, self.choice, self.problems = dict(BRIEF), "second", {"first": [], "second": []}
        self.confidence, self.stop, self.box_down = 0.95, "end_turn", False
        self.asked, self.heard, self.elves, self.boxed = [], [], [], {}
        monkeypatch.setattr(elf, "work", self._elf)
        monkeypatch.setattr(studio, "inspect", self._inspect)

    def _claude(self, **asked):
        self.asked.append(asked)
        shape = asked["output_format"]
        answer = Brief(**self.brief) if shape is Brief else Look(choice=self.choice, why="It reads better.")
        return SimpleNamespace(stop_reason=self.stop, parsed_output=answer)

    def _elf(self, folder: Path, told: str, gateway: str, dollars: float, seconds: float) -> float:
        self.elves.append((folder.name, told, dollars))
        (folder / "scene.js").write_text("export function buildScene() {}")
        return 0.6

    def _inspect(self, folder: Path, cast, gold, wall=None):
        for name, data in (("scene.glb", GLOBE[0]), ("cover.webp", GLOBE[1]), ("sheet.png", b"png")):
            (folder / name).write_bytes(data)
        return studio.Report(list(self.problems[folder.name]))

    def _deepgram(self, request: httpx.Request) -> httpx.Response:
        self.heard.append(request)
        words = [{"word": "um", "punctuated_word": "Um", "start": 0.4}, {"word": "bolo", "start": 0.81}]
        best = {"transcript": "Um bolo", "confidence": self.confidence, "words": words}
        found = {"channels": [{"alternatives": [best]}]}
        return httpx.Response(200, json={"results": found, "metadata": {"duration": 1.5}})

    def _box(self, request: httpx.Request) -> httpx.Response:
        if self.box_down:
            return httpx.Response(403)
        if request.url.path.endswith("/folders"):
            asked = json.loads(request.content)
            return httpx.Response(201, json={"id": f"{asked['parent']['id']}/{asked['name']}"})
        _, _, rest = request.content.partition(b'"name": "')
        name = rest.split(b'"')[0].decode()
        known = name in self.boxed
        self.boxed[name] = request.content
        return httpx.Response(409 if known else 201, json={})

    @property
    def outside(self) -> Outside:
        def client(answer):
            return httpx.Client(base_url="http://gateway.test/v1/key", transport=httpx.MockTransport(answer))

        claude = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=self._claude)))
        return Outside(claude, "http://gateway.test", client(self._deepgram), client(self._box))


@pytest.fixture
def others(monkeypatch):
    return Cast(monkeypatch)


def ready(world, voice=False, **more) -> str:
    rid = world.open_round(**more)
    guess = {"files": {"recording": VOICE}} if voice else {"data": {"text": "A cake"}}
    assert world.browser("teo").post(f"/api/rounds/{rid}/guess", **guess).status_code == 204
    return rid


def state(world) -> list[str]:
    return [r["state"] for r in world.store.rounds()]


def hung(folder: Path) -> str:
    return json.loads((folder / "hung.json").read_text())["kind"]


def test_a_night_from_a_voice_to_box(world, others, tmp_path):
    rid = ready(world, voice=True)
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["hung"] and hung(tmp_path / rid) == Kind.MISS

    asked = others.heard[0].url.params
    assert asked["model"] == "nova-3" and asked["mip_opt_out"] == "true" and "callback" not in asked
    assert asked.get_list("keyterm") == [*PAIR.names, "What", "fridge"]

    reader, last = others.asked
    assert reader["model"] == MODEL and "tools" not in reader and "tools" not in last
    material = json.loads(reader["messages"][0]["content"][-1]["text"])
    assert material["guess"] == "Um bolo" and "umbrella" in material["story"]

    (first, told, dollars), (second, again, left) = others.elves
    assert (first, second) == ("first", "second") and dollars == 4 and left == pytest.approx(3.4)
    assert material["story"] not in told + again, "the elf gets the brief, never the story"
    assert BRIEF["avoid"][0] in last["messages"][0]["content"][0]["text"]

    assert set(others.boxed) == {
        "question.txt", "story.txt", "guess.ogg", "guess.words.json", "scene.glb", "cover.webp"
    }  # fmt: skip


@pytest.mark.parametrize(
    ("changes", "kind", "elves"),
    [
        ({"distance": "hit"}, Kind.HIT, 2),
        ({"distance": "near"}, Kind.MISS, 2),
        ({"distance": "hit", "tone": "hurts"}, Kind.CANDLE, 0),
    ],
)
def test_code_decides_the_kind(world, others, tmp_path, changes, kind, elves):
    rid = ready(world)
    others.brief |= changes
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert hung(tmp_path / rid) == kind and len(others.elves) == elves


@pytest.mark.parametrize(
    ("problems", "choice", "kind", "sheets"),
    [
        ({"first": ["x"], "second": []}, "second", Kind.MISS, 1),
        ({"first": [], "second": ["x"]}, "first", Kind.MISS, 1),
        ({"first": [], "second": ["x"]}, "second", Kind.PHOTO, 1),
        ({"first": ["x"], "second": ["x"]}, "first", Kind.PHOTO, 0),
        ({"first": [], "second": []}, "neither", Kind.PHOTO, 2),
    ],
)
def test_only_a_good_version_hangs(world, others, tmp_path, problems, choice, kind, sheets):
    rid = ready(world, files={"photo": photo()}) if kind == Kind.PHOTO else ready(world)
    others.problems, others.choice = problems, choice
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert hung(tmp_path / rid) == kind
    sent = others.asked[0]["messages"][0]["content"]
    assert [c["type"] for c in sent] == (["image", "text"] if kind == Kind.PHOTO else ["text"])
    looks = [a for a in others.asked if a["output_format"] is Look]
    assert sum(c["type"] == "image" for a in looks for c in a["messages"][0]["content"]) == sheets


def test_a_refusal_makes_a_photo_globe(world, others, tmp_path):
    rid = ready(world)
    others.stop = "refusal"
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert hung(tmp_path / rid) == Kind.PHOTO and not others.elves


def test_an_unclear_voice_is_asked_for_again(world, others, tmp_path):
    rid = ready(world, voice=True)
    others.confidence = 0.4
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["resend"] and not others.asked and not (tmp_path / rid).exists()
    answer = world.browser("teo").post(f"/api/rounds/{rid}/resend", files={"recording": VOICE})
    assert answer.status_code == 204
    others.confidence = 0.9
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["hung"]


def test_a_broken_round_stops_nobody_and_goes_on_the_next_night(world, others, tmp_path, monkeypatch):
    first, second = ready(world, question="first"), ready(world, question="second")
    window, fetch = world.window, world.window.file

    def drop(round_id, role):
        if str(round_id) == first and role == Role.STORY:
            raise httpx.ReadError("the line dropped")
        return fetch(round_id, role)

    monkeypatch.setattr(window, "file", drop)
    assert night(window, PAIR, tmp_path, others.outside) == 1
    assert sorted(state(world)) == ["hung", "making"] and (tmp_path / second / "hung.json").exists()

    world.clock.ahead += timedelta(hours=23)
    monkeypatch.setattr(window, "file", fetch)
    assert night(window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["hung", "hung"] and hung(tmp_path / first) == Kind.MISS


def test_the_second_failure_makes_a_photo_globe_and_no_step_runs_twice(world, others, tmp_path, monkeypatch):
    rid = ready(world)
    monkeypatch.setattr(studio, "inspect", lambda *_: 1 / 0)
    assert night(world.window, PAIR, tmp_path, others.outside) == 1
    assert state(world) == ["making"]
    world.clock.ahead += timedelta(hours=23)
    assert night(world.window, PAIR, tmp_path, others.outside) == 1
    assert state(world) == ["hung"] and hung(tmp_path / rid) == Kind.PHOTO
    assert len(others.asked) == 1, "the brief of the first night was kept"
    assert len(others.elves) == 1, "and so was the scene"


class Lossy:
    """A line to the window that delivers what is asked and loses the answer, as many times as told."""

    def __init__(self, world, lost: str, times: int = 1):
        self.client, self.lost, self.times = world.handoff, lost, times

    def request(self, method, path, **more):
        answer = self.client.request(method, path, **more)
        if path.endswith(self.lost) and self.times:
            self.times -= 1
            raise httpx.ReadError("the answer was lost")
        return answer

    def post(self, path, **more):
        return self.request("POST", path, **more)


class Killed(BaseException):
    """Nothing in the night can catch this, as when the machine stops."""


def killed(*_):
    raise Killed


def files(world, rid) -> set[str]:
    with world.store.read() as db:
        return {row["role"] for row in db.execute("SELECT role FROM upload WHERE round_id = ?", (rid,))}


def test_nothing_hangs_before_the_workshop_holds_what_was_sent(world, others, tmp_path, monkeypatch):
    rid = ready(world, voice=True)
    window, fetch = world.window, world.window.file

    def drop(round_id, role):
        if role == Role.GUESS:
            raise httpx.ReadError("the line dropped")
        return fetch(round_id, role)

    monkeypatch.setattr(window, "file", drop)
    for _ in range(3):
        assert night(window, PAIR, tmp_path, others.outside) == 1
        world.clock.ahead += timedelta(hours=23)
    assert state(world) == ["making"] and files(world, rid) == {"story", "guess"}
    monkeypatch.setattr(window, "file", fetch)
    assert night(window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["hung"] and (tmp_path / rid / "guess").read_bytes() == VOICE


def test_the_new_recording_is_heard_even_if_the_request_got_lost(world, others, tmp_path):
    rid, better = ready(world, voice=True), VOICE + b"better"
    others.confidence = 0.4
    night(Window(Lossy(world, "/resend"), pause=0), PAIR, tmp_path, others.outside)
    assert state(world) == ["resend"]
    world.browser("teo").post(f"/api/rounds/{rid}/resend", files={"recording": better})
    others.confidence = 0.9
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["hung"] and others.heard[-1].content == better


def test_a_night_that_ends_right_after_delivering_is_finished_by_the_next(
    world, others, tmp_path, monkeypatch
):
    rid = ready(world, voice=True)
    window, deliver = world.window, world.window.deliver
    monkeypatch.setattr(window, "deliver", lambda *sent: (deliver(*sent), killed()))
    with pytest.raises(Killed):
        night(window, PAIR, tmp_path, others.outside)
    assert state(world) == ["hung"] and files(world, rid) == set()
    world.clock.ahead += timedelta(hours=23)
    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert set(spoken(world)) == {"guess", "story"} and "guess.ogg" in others.boxed


def test_a_lost_lease_is_a_night_that_failed_and_not_a_quiet_one(world, others, tmp_path):
    ready(world)
    with pytest.raises(httpx.ReadError):
        night(Window(Lossy(world, "/lease"), pause=0), PAIR, tmp_path, others.outside)


def test_a_round_that_kills_the_night_stops_only_itself(world, others, tmp_path, monkeypatch):
    rounds = ready(world, question="first"), ready(world, question="second")
    with monkeypatch.context() as cursed:
        cursed.setattr(elf, "work", killed)
        for _ in range(2):
            with pytest.raises(Killed):
                night(world.window, PAIR, tmp_path, others.outside)
            world.clock.ahead += timedelta(hours=23)
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert sorted(hung(tmp_path / rid) for rid in rounds) == [Kind.MISS, Kind.PHOTO]


def test_a_line_that_fails_says_nothing_about_the_scene(world, others, tmp_path, monkeypatch):
    rid = ready(world)

    def cut(*_):
        raise elf.CutOff

    with monkeypatch.context() as outage:
        outage.setattr(elf, "work", cut)
        assert night(world.window, PAIR, tmp_path, others.outside) == 1
    assert state(world) == ["making"]
    world.clock.ahead += timedelta(hours=23)
    # The elf works, and then the line fails during the retouch: the first version is good enough.
    monkeypatch.setattr(elf, "work", lambda *a: others._elf(*a) if a[0].name == "first" else cut())
    others.choice = "first"
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert hung(tmp_path / rid) == Kind.MISS


@pytest.mark.parametrize(("status", "error"), [(529, elf.CutOff), (None, elf.Stopped)])
def test_the_elf_tells_a_bad_line_from_a_refusal(tmp_path, monkeypatch, status, error):
    async def answer(**_):
        yield ResultMessage(
            subtype="success", duration_ms=1, duration_api_ms=1, is_error=True, num_turns=1,
            session_id="x", api_error_status=status,
        )  # fmt: skip

    monkeypatch.setattr(elf, "query", answer)
    with pytest.raises(error):
        elf.work(tmp_path, "Build", "http://gateway.test")


def test_an_elf_that_refuses_leaves_a_photo_globe(world, others, tmp_path, monkeypatch):
    def refuse(*_):
        raise elf.Stopped("refusal")

    monkeypatch.setattr(elf, "work", refuse)
    others.problems = {"first": ["there is no scene"], "second": ["there is no scene"]}
    rid = ready(world)
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert hung(tmp_path / rid) == Kind.PHOTO


def test_each_voice_is_heard_in_the_language_of_who_speaks(world, others, tmp_path):
    with world.store.write() as db:
        db.execute("UPDATE person SET spoken_lang = 'en-US' WHERE id = 'teo'")
    rid = world.open_round(files={"recording": VOICE}, text="")
    world.browser("teo").post(f"/api/rounds/{rid}/guess", files={"recording": VOICE})
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert [request.url.params["language"] for request in others.heard] == ["pt-BR", "en-US"]


def test_the_log_never_quotes_anybody(world, others, tmp_path, monkeypatch, caplog):
    def quote(*_):
        raise ValueError(STORY)

    ready(world)
    monkeypatch.setattr(elf, "work", quote)
    with caplog.at_level(logging.INFO):
        assert night(world.window, PAIR, tmp_path, others.outside) == 1
    assert "ValueError" in caplog.text and STORY not in caplog.text


def test_box_accepts_the_same_round_twice(others, tmp_path):
    (tmp_path / "question.txt").write_text("Why?")
    for _ in range(2):
        keep(others.outside.box, "a round", {"question.txt": tmp_path / "question.txt"})
    assert list(others.boxed) == ["question.txt"]


def test_box_can_wait_for_the_next_night(world, others, tmp_path):
    rid = ready(world)
    others.box_down = True
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert state(world) == ["hung"] and not (tmp_path / rid / "kept").exists()
    others.box_down = False
    assert night(world.window, PAIR, tmp_path, others.outside) == 0
    assert (tmp_path / rid / "kept").exists() and "scene.glb" in others.boxed


def test_a_silent_recording_is_not_a_story(others):
    others.confidence = 0.0
    with pytest.raises(Unclear):
        listen(others.outside.deepgram, VOICE, "audio/ogg", "pt-BR", (), "What?")


def guard(tool: str, folder: Path, **asked) -> bool:
    call = {"tool_name": tool, "tool_input": asked, "cwd": str(folder)}
    return asyncio.run(elf._guard(call, None, None)) == {}


def test_the_elf_only_reaches_its_two_files(tmp_path):
    folder, other = tmp_path / "mine", tmp_path / "other"
    folder.mkdir(), other.mkdir()
    (other / "story").write_text("a secret")
    (folder / "sheet.png").symlink_to(other / "story")
    assert guard("Write", folder, file_path=str(folder / "scene.js"))
    assert guard("Edit", folder, file_path="scene.js")
    for tool, path in (
        ("Read", other / "story"), ("Read", "../other/story"), ("Read", folder / "sheet.png"),
        ("Read", "/etc/passwd"), ("Write", folder / "sheet.png"), ("Write", folder / ".claude/settings.json"),
        ("Write", folder / "sub/scene.js"), ("Edit", other / "scene.js"),
    ):  # fmt: skip
        assert not guard(tool, folder, file_path=str(path)), (tool, path)
    assert not guard("Bash", folder, command="ls")
    assert not guard("Read", folder)


@pytest.mark.parametrize(
    "mistake",
    [
        {"tools": ["Read", "Write", "Edit", "Bash"]},
        {"tools": None},
        {"allowed_tools": ["Read", "Write", "Edit", "WebFetch"]},
        {"mcp_servers": {"x": {"command": "true"}}},
        {"hooks": {}},
        {"permission_mode": "bypassPermissions"},
        {"setting_sources": ["user"]},
        {"add_dirs": ["/"]},
        {"strict_mcp_config": False},
    ],
)
def test_s3_an_armed_elf_stops_the_night_before_it_starts(world, others, tmp_path, monkeypatch, mistake):
    ready(world)
    right = elf.options
    monkeypatch.setattr(elf, "options", lambda *args: replace(right(*args), **mistake))
    with pytest.raises(elf.Armed):
        night(world.window, PAIR, tmp_path, others.outside)
    assert state(world) == ["ready"], "nothing left the window"


HEARD = {
    "text": "Ah! The umbrella: the cat was afraid of it. Then - it snowed.",
    "words": [
        ["Ah!", 0.0], ["The", 0.5], ["umbrella:", 0.7], ["the", 1.4], ["cat", 1.6], ["was", 1.9],
        ["afraid", 2.1], ["of", 2.5], ["it.", 2.7], ["Then", 3.6], ["-", 3.8], ["it", 4.0], ["snowed.", 4.2],
    ],
    "end": 5.0,
}  # fmt: skip


def test_the_time_of_a_cue_comes_from_the_recording():
    cast = [{"part": "umbrella", "said": ["Umbrella", "it"]}, {"part": "dragon", "said": ["dragon", ""]}]
    found = caption(HEARD, Brief(**BRIEF | {"cast": cast}))
    assert found["cues"] == [[0.7, "umbrella"], [2.7, "umbrella"], [4.0, "umbrella"]]
    assert found["best"] == [1.32, 3.52]
    assert caption(HEARD, Brief(**BRIEF | {"best_line": "it snowed"}))["best"] == [3.92, 5.0]
    assert "best" not in caption(HEARD, Brief(**BRIEF | {"best_line": "the cat was a dragon"}))
    assert caption(HEARD) == {"words": HEARD["words"], "end": 5.0}, "a guess has no cues"
    assert caption({"text": "A cake"}) == {"text": "A cake"}


def eve(days: int = 0):
    """The pair, with an opening day on the next morning, or later."""
    return PAIR.model_copy(update={"opening_day": PAIR.next_morning(now()).date() + timedelta(days=days)})


def spoken(world) -> dict:
    with world.store.read() as db:
        return {row["role"]: json.loads(row["caption"]) for row in db.execute("SELECT * FROM voice")}


def test_the_voices_go_back_on_the_eve_and_only_then(world, others, tmp_path):
    rid = ready(world, voice=True)
    assert night(world.window, eve(days=1), tmp_path, others.outside) == 0
    assert spoken(world) == {} and not (tmp_path / rid / "spoken").exists()

    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert spoken(world) == {
        "guess": {"words": [["Um", 0.4], ["bolo", 0.81]], "end": 1.5},
        "story": {"text": STORY},
    }
    assert len(others.heard) == 1, "nothing is transcribed twice"

    teo = world.browser("teo")
    address = f"/api/ornaments/{rid}/voices"
    assert teo.get("/api/tree").json()["ornaments"] == [] and teo.get(address).status_code == 404
    world.clock.ahead = timedelta(days=1)
    [ornament] = teo.get("/api/tree").json()["ornaments"]
    assert ornament["voices"] == address and teo.get(f"{address}/guess").content == VOICE


def test_after_opening_day_the_voices_come_with_the_ornament_and_not_before_it(world, others, tmp_path):
    rid = ready(world, voice=True)
    assert night(world.window, eve(days=-3), tmp_path, others.outside) == 0
    teo, address = world.browser("teo"), f"/api/ornaments/{rid}/voices"
    assert teo.get(address).status_code == 404 and teo.get(f"{address}/guess").status_code == 404
    world.clock.ahead = timedelta(days=1)
    assert teo.get(f"{address}/guess").content == VOICE


def test_the_voices_go_back_early_when_both_asked(world, others, tmp_path):
    first, far = ready(world, voice=True), eve(days=9)
    world.store.wish_early("nara", True)
    assert night(world.window, far, tmp_path, others.outside) == 0
    assert spoken(world) == {}, "one yes opens nothing"

    world.store.wish_early("teo", True)
    second = ready(world, question="late", voice=True)
    assert night(world.window, far, tmp_path, others.outside) == 0
    teo = world.browser("teo")
    address = "/api/ornaments/{}/voices/guess"
    assert [teo.get(address.format(rid)).status_code for rid in (first, second)] == [404, 404]
    world.clock.ahead = timedelta(days=1)
    assert [teo.get(address.format(rid)).content for rid in (first, second)] == [VOICE, VOICE]


def test_a_guess_is_not_played_next_to_a_story_that_hurts(world, others, tmp_path):
    others.brief["tone"] = "hurts"
    ready(world)
    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert set(spoken(world)) == {"story"}


def test_a_photo_globe_speaks_too(world, others, tmp_path):
    others.problems = {"first": ["x"], "second": ["x"]}
    ready(world, voice=True)
    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert spoken(world)["guess"]["words"] and "text" in spoken(world)["story"]


def test_a_guess_is_not_played_next_to_a_story_that_nobody_read(world, others, tmp_path):
    others.stop = "refusal"
    ready(world, voice=True)
    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert set(spoken(world)) == {"story"}


def test_a_recording_without_captions_still_plays(world, others, tmp_path, monkeypatch):
    rid = ready(world, voice=True)
    with monkeypatch.context() as broken:
        broken.setattr(others, "_deepgram", lambda _: httpx.Response(400, json={}))
        deaf = others.outside
        for _ in range(2):
            assert night(world.window, PAIR, tmp_path, deaf) == 1
            world.clock.ahead += timedelta(hours=23)
        assert state(world) == ["hung"]
        (tmp_path / rid / "brief.json").write_text(json.dumps(BRIEF))
        assert night(world.window, eve(), tmp_path, deaf) == 1
    assert spoken(world)["guess"] == {"words": [], "end": 0}
    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert spoken(world)["guess"]["words"], "the words came on another night"


def test_the_voices_do_not_wait_for_the_new_ornaments(world, others, tmp_path, monkeypatch):
    ready(world, voice=True)
    assert night(world.window, eve(days=1), tmp_path, others.outside) == 0
    ready(world, question="late")
    monkeypatch.setattr(elf, "work", killed)
    with pytest.raises(Killed):
        night(world.window, eve(), tmp_path, others.outside)
    assert set(spoken(world)) == {"guess", "story"}


def test_a_voice_that_fails_goes_back_on_the_next_night(world, others, tmp_path, monkeypatch):
    rid = ready(world)
    with monkeypatch.context() as broken:
        broken.setattr("workshop.night.caption", lambda *_: 1 / 0)
        assert night(world.window, eve(), tmp_path, others.outside) == 1
    assert not (tmp_path / rid / "spoken").exists()
    assert night(world.window, eve(), tmp_path, others.outside) == 0
    assert set(spoken(world)) == {"guess", "story"}
