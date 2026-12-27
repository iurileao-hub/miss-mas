import io
import json
from datetime import timedelta
from uuid import uuid4

import pytest
from PIL import Image

from shared.contracts import ROUNDS_PER_DAY, Kind, Role, Spoken, now
from tests.conftest import GLOBE, STORY, VOICE, photo
from window.http import phone_number
from window.media import BadUpload, clean_photo, voice_type
from window.store import NotAllowed

GUESS = "You were cooling it down after a fire"


def everything_a_browser_can_get(client, round_id) -> str:
    paths = [
        "/", "/api/tree", f"/api/rounds/{round_id}", f"/api/rounds/{round_id}/clue",
        f"/api/rounds/{round_id}/story", f"/api/rounds/{round_id}/guess", f"/rounds/{round_id}/files/story",
        f"/api/ornaments/{round_id}/voices", f"/api/ornaments/{round_id}/voices/story",
        f"/ornaments/{round_id}/scene.glb", f"/files/{round_id}/story",
        "/sample/..%2f..%2fdata/window.db", "/openapi.json", "/docs",
    ]  # fmt: skip
    return "\n".join(client.get(path).text for path in paths)


def test_a_story_stays_sealed_for_everyone_through_the_whole_round(world):
    rid = world.open_round()
    nara, teo, stranger = world.browser("nara"), world.browser("teo"), world.browser()

    def sealed():
        for client in (nara, teo, stranger):
            seen = everything_a_browser_can_get(client, rid)
            assert STORY not in seen and GUESS not in seen

    sealed()
    assert teo.post(f"/api/rounds/{rid}/guess", data={"text": GUESS}).status_code == 204
    sealed()
    # The material is really there: the workshop, and only the workshop, can read it.
    [manifest] = world.window.lease()
    assert world.window.file(manifest.round_id, Role.STORY).decode() == STORY
    sealed()
    world.window.deliver(manifest.round_id, Kind.PHOTO, now(), *GLOBE)
    sealed()
    assert world.handoff.get(f"/rounds/{rid}/files/story").status_code == 404
    assert not list(world.store.files.glob("*/story-*"))


def test_voices_wait_for_opening_day(world):
    rid = world.open_round()
    world.browser("teo").post(f"/api/rounds/{rid}/guess", files={"recording": VOICE})
    [manifest] = world.window.lease()
    world.window.deliver(manifest.round_id, Kind.PHOTO, now(), *GLOBE)
    later = now() + timedelta(days=9)
    fields = {
        "role": "story",
        "visible_from": later.isoformat(),
        "caption": json.dumps({"words": [["cat", 1]]}),
    }
    answer = world.handoff.post(f"/rounds/{rid}/voices", data=fields, files={"recording": VOICE})
    assert answer.status_code == 204, answer.text

    paths = [f"/api/ornaments/{rid}/voices", f"/api/ornaments/{rid}/voices/story"]
    for client in (world.browser("nara"), world.browser("teo"), world.browser()):
        assert [client.get(p).status_code for p in paths] == [404, 404]
    assert world.browser("teo").get("/api/tree").json()["ornaments"][0]["voices"] is None
    world.clock.ahead = timedelta(days=10)
    assert world.browser("teo").get(paths[0]).json()["story"]["caption"]["words"] == [["cat", 1]]
    assert world.browser("teo").get(paths[1]).content == VOICE
    assert [world.browser().get(p).status_code for p in paths] == [404, 404]


def test_an_ornament_does_not_exist_before_its_morning(world):
    rid = world.open_round()
    teo = world.browser("teo")
    teo.post(f"/api/rounds/{rid}/guess", data={"text": GUESS})
    [manifest] = world.window.lease()
    scene, cover = GLOBE
    world.window.deliver(manifest.round_id, Kind.PHOTO, now() + timedelta(hours=9), scene, cover)

    tree = teo.get("/api/tree").json()
    assert tree["ornaments"] == [] and tree["rounds"][0]["state"] == "making"
    assert teo.get(f"/ornaments/{rid}/scene.glb").status_code == 404
    assert teo.post(f"/api/ornaments/{rid}/visibility", json={"taken_down": True}).status_code == 409

    world.clock.ahead = timedelta(hours=10)
    tree = teo.get("/api/tree").json()
    assert tree["rounds"] == [] and tree["ornaments"][0]["kind"] == "photo"
    assert teo.get(tree["ornaments"][0]["scene"]).content == scene
    assert teo.get(tree["ornaments"][0]["cover"]).content == cover
    assert world.browser().get(f"/ornaments/{rid}/scene.glb").status_code == 404
    assert teo.post(f"/api/ornaments/{rid}/visibility", json={"taken_down": True}).status_code == 204
    assert teo.get("/api/tree").json()["ornaments"][0]["taken_down"] is True


def test_one_guess_only_and_only_from_the_guesser(world):
    rid = world.open_round()
    url = f"/api/rounds/{rid}/guess"
    assert world.browser("nara").post(url, data={"text": GUESS}).status_code == 409
    assert world.browser().post(url, data={"text": GUESS}).status_code == 404
    assert world.browser("teo").post(url, data={"text": GUESS}).status_code == 204
    assert world.browser("teo").post(url, data={"text": "Second try"}).status_code == 409


def test_an_unclear_recording_goes_back_to_who_sent_it(world):
    rid = world.open_round()
    nara, teo = world.browser("nara"), world.browser("teo")
    teo.post(f"/api/rounds/{rid}/guess", files={"recording": VOICE})
    world.window.lease()
    assert world.handoff.post(f"/rounds/{rid}/resend", json={"what": "clue"}).status_code == 422
    assert world.handoff.post(f"/rounds/{rid}/resend", json={"what": "guess"}).status_code == 204
    assert teo.get("/api/tree").json()["rounds"][0]["resend"] == "guess"
    assert nara.get("/api/tree").json()["rounds"][0]["resend"] is None
    assert nara.post(f"/api/rounds/{rid}/resend", data={"text": GUESS}).status_code == 409
    assert teo.post(f"/api/rounds/{rid}/resend", data={"text": GUESS}).status_code == 204
    assert len(world.window.lease()) == 1
    assert len(list(world.store.files.glob("*/guess-*"))) == 0


def test_on_behalf_swaps_the_roles_and_refuses_a_written_story(world):
    teo = world.browser("teo")
    fields = {"question": "Why the umbrella?", "on_behalf": "true"}
    assert teo.post("/api/rounds", data=fields | {"text": STORY}).json()["detail"] == "on_behalf_needs_voice"
    assert teo.post("/api/rounds", data=fields, files={"recording": VOICE}).status_code == 201
    [seen] = teo.get("/api/tree").json()["rounds"]
    assert (seen["storyteller"], seen["guesser"], seen["waiting_for"]) == ("nara", "teo", "teo")


@pytest.mark.parametrize(
    ("fields", "files", "code"),
    [
        ({"text": STORY}, None, "clue_missing"),
        ({"question": "?" * 141, "text": STORY}, None, "question_too_long"),
        ({"question": "Why?"}, None, "voice_or_text"),
        ({"question": "Why?", "text": "a" * 2001}, None, "text_too_long"),
        ({"question": "Why?"}, {"recording": b"MZ not a recording"}, "voice_unreadable"),
        ({"text": STORY}, {"photo": b"<svg onload=alert(1)>"}, "photo_unreadable"),
    ],
)
def test_bad_uploads_say_what_is_wrong(world, fields, files, code):
    answer = world.browser("nara").post("/api/rounds", data=fields, files=files)
    assert (answer.status_code, answer.json()["detail"]) == (422, code)
    assert world.store.rounds() == []


def test_limits_and_origin(world):
    nara = world.browser("nara")
    rid = world.open_round()
    evil = {"origin": "https://evil.test"}
    assert nara.post("/api/rounds", data={"question": "a", "text": "b"}, headers=evil).status_code == 403
    assert nara.post("/api/rounds", content=b"x", headers={"content-length": "99999999"}).status_code == 413
    form = "application/x-www-form-urlencoded"
    lying = {"content-length": "10", "transfer-encoding": "chunked", "content-type": form}
    big = nara.post("/api/rounds", content=(b"x" * 1_000_000 for _ in range(17)), headers=lying)
    assert big.status_code == 413
    assert world.browser().post("/api/rounds", content=b"x" * 1000).status_code == 404
    for _ in range(ROUNDS_PER_DAY - 1):
        world.open_round()
    assert nara.post("/api/rounds", data={"question": "a", "text": "b"}).status_code == 429
    world.clock.ahead = timedelta(days=1, minutes=1)
    assert nara.post("/api/rounds", data={"question": "a", "text": "b"}).status_code == 201
    assert world.browser().get(f"/api/rounds/{rid}/clue").status_code == 404


def test_links(world):
    old = world.browser("nara")
    assert old.get("/api/tree").json()["me"]["id"] == "nara"
    world.store.new_link("nara")
    assert old.get("/api/tree").json()["sample"] is True
    cookie = world.browser().get(f"/t/{world.links['teo']}", follow_redirects=False).headers["set-cookie"]
    assert all(word in cookie for word in ("HttpOnly", "Secure", "SameSite=lax"))
    assert world.browser().get("/t/nothing", follow_redirects=False).headers["location"] == "/?link=unknown"
    # The database never holds the link itself.
    assert world.links["teo"].encode() not in b"".join(p.read_bytes() for p in world.home.glob("window.db*"))


def test_nothing_comes_in_before_the_person_says_yes(world):
    rid = world.open_round()
    world.forget_the_yes("teo")
    teo = world.browser("teo")
    before = teo.get("/api/tree").json()
    assert before["me"]["joined"] is False and before["other"]["joined"] is True
    for path in ("/api/rounds", f"/api/rounds/{rid}/guess", f"/api/rounds/{rid}/resend"):
        answer = teo.post(path, data={"question": "?", "text": "Something"})
        assert (answer.status_code, answer.json()["detail"]) == (409, "join_first"), path

    # Nor can the other person send it in their place.
    form = {"data": {"question": "?", "on_behalf": "true"}, "files": {"recording": ("voice", VOICE)}}
    nara = world.browser("nara")
    assert nara.post("/api/rounds", **form).json()["detail"] == "other_not_joined"

    assert teo.post("/api/me", json={"name": "  Tio   Teo ", "phone": "(11) 90000-0000"}).status_code == 204
    assert nara.get("/api/tree").json()["other"] == {
        "id": "teo", "name": "Tio Teo", "phone": "+5511900000000", "joined": True,
    }  # fmt: skip
    assert teo.post(f"/api/rounds/{rid}/guess", data={"text": "Something"}).status_code == 204
    assert nara.post("/api/rounds", **form).status_code == 201

    # Reading the settings again does not bring the old name back.
    world.store.set_pair(world.pair)
    assert teo.get("/api/tree").json()["me"]["name"] == "Tio Teo"
    assert world.browser().post("/api/me", json={"name": "X", "phone": "+12025550123"}).status_code == 404


@pytest.mark.parametrize(
    ("typed", "lang", "number"),
    [
        ("(11) 90000-0000", "pt-BR", "+5511900000000"),
        ("011 3000 0000", "pt-BR", "+551130000000"),
        ("55 11 90000 0000", "pt-BR", "+5511900000000"),
        ("+1 202 555 0123", "pt-BR", "+12025550123"),
        ("90000-0000", "pt-BR", None),  # no area code
        ("11 9000-0000", "pt-BR", None),  # a mobile phone that lost a digit
        ("+55 11 9000-0000", "en-US", None),
        ("202 555 0123", "en-US", None),  # which country?
        ("call me", "pt-BR", None),
    ],
)
def test_a_phone_number_becomes_one_the_whole_world_can_dial(typed, lang, number):
    if number:
        assert phone_number(typed, lang) == number
    else:
        with pytest.raises(BadUpload, match="phone_unclear"):
            phone_number(typed, lang)


def test_every_page_carries_the_headers(world):
    for path in ("/", "/api/tree", "/nothing", "/t/nothing"):
        headers = world.browser().get(path, follow_redirects=False).headers
        assert "default-src 'none'" in headers["content-security-policy"]
        assert headers["referrer-policy"] == "no-referrer"


def test_a_lost_round_comes_back_and_a_second_delivery_changes_nothing(world):
    rid = world.open_round()
    world.browser("teo").post(f"/api/rounds/{rid}/guess", data={"text": GUESS})
    [first] = world.window.lease()
    assert world.window.lease() == []
    world.clock.ahead = timedelta(hours=2, minutes=1)
    [second] = world.window.lease()
    assert (first.attempts, second.attempts) == (1, 2)
    world.window.deliver(second.round_id, Kind.PHOTO, now(), *GLOBE)
    world.window.deliver(second.round_id, Kind.CANDLE, now(), *GLOBE)
    assert world.browser("teo").get("/api/tree").json()["ornaments"][0]["kind"] == "photo"
    with pytest.raises(NotAllowed):
        world.store.ask_again(second.round_id, Spoken.GUESS)
    assert world.handoff.get(f"/rounds/{uuid4()}/files/story").status_code == 404


def test_a_photo_loses_its_location_and_its_extra_pixels():
    exif = Image.Exif()
    exif[0x010E] = "secret place"
    exif.get_ifd(0x8825)[1] = "S"
    original = photo((3000, 2000), exif=exif, comment=b"secret comment")
    assert b"secret" in original
    clean = clean_photo(original)
    assert b"secret" not in clean
    with Image.open(io.BytesIO(clean)) as picture:
        assert picture.size == (1600, 1067) and not picture.getexif()


def test_voices_are_known_by_their_bytes():
    assert voice_type(b"\0\0\0\x1cftypM4A ") == "audio/mp4"
    assert voice_type(b"\x1a\x45\xdf\xa3....") == "audio/webm"
    for junk in (b"", b"<html>", b"\x89PNG"):
        with pytest.raises(BadUpload):
            voice_type(junk)


def test_an_ornament_keeps_the_place_of_its_present(world):
    first, second = world.open_round(), world.open_round()
    seen = lambda: {r["id"]: r["place"] for r in world.browser("nara").get("/api/tree").json()["rounds"]}  # noqa: E731
    assert seen() == {str(first): 0, str(second): 1}
    world.open_round()
    assert seen()[str(second)] == 1
