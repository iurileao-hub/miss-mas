"""The screens, in a real browser with a pretend microphone. Skipped where there is no Playwright.

With SHOTS=folder, each test also leaves a picture there.
"""

import io
import json
import os
import threading
import time
import wave
from datetime import timedelta
from pathlib import Path

import pytest

from shared.contracts import Kind, Spoken, now
from tests.conftest import ROOT, photo
from workshop.photo_globe import photo_globe

playwright = pytest.importorskip("playwright.sync_api")
import uvicorn  # noqa: E402

playwright.expect.set_options(timeout=30_000)  # There is no graphics card where this runs.

# What is left of an ordinary phone between the bars of its browser.
PHONE = {"width": 390, "height": 664}
FLAGS = [
    "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
    "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
]  # fmt: skip


@pytest.fixture(scope="module")
def chromium():
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(args=FLAGS)
        yield browser
        browser.close()


@pytest.fixture
def visit(world, chromium, request):
    server = uvicorn.Server(uvicorn.Config(world.public, port=0, log_level="error", access_log=False))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    base = f"http://localhost:{server.servers[0].sockets[0].getsockname()[1]}"
    problems, contexts = [], []

    def open_page(person=None, locale="pt-BR", viewport=PHONE, motion="reduce", flat=False, asked=None):
        context = chromium.new_context(
            viewport=viewport, locale=locale, device_scale_factor=1, reduced_motion=motion
        )
        if flat:
            context.add_init_script("HTMLCanvasElement.prototype.getContext = () => null")
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(30_000)
        # A 422 is the window saying what is wrong with what was typed, and ERR_FAILED is a test's own doing.
        fine = lambda m: "422" in m.text or "ERR_FAILED" in m.text  # noqa: E731
        wrong = lambda m: m.type == "error" and not flat and not fine(m)  # noqa: E731
        page.on("console", lambda m: problems.append(m.text) if wrong(m) else None)
        page.on("request", lambda r: asked.append(r.url) if asked is not None else None)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(base + (f"/t/{world.links[person]}" if person else "/"))
        playwright.expect(page.locator("#act-tell span" if person else "#note")).not_to_be_empty()
        page.wait_for_selector(".scene.no-3d" if flat else ".scene.deep")
        return page

    yield open_page
    if folder := os.environ.get("SHOTS"):
        for i, context in enumerate(contexts):
            context.pages[0].screenshot(path=Path(folder) / f"{request.node.name}-{i}.png")
    for context in contexts:
        context.close()
    server.should_exit = True
    assert problems == []


def picture(tmp_path) -> Path:
    path = tmp_path / "clue.jpg"
    path.write_bytes(photo((1200, 1500)))
    return path


def test_both_can_tell_and_guess_on_the_same_day(world, visit, tmp_path):
    world.open_round(question="O que tem dentro do piano?")
    teo = visit("teo")
    assert teo.locator("#act-guess").is_enabled() and teo.locator("#act-tell").is_enabled()

    # Teo tells his own story first. The clue Nara left is still there, in the same place.
    taps = 0
    teo.click("#act-tell")
    teo.set_input_files("#tell [name=photo]", picture(tmp_path))
    taps += 2
    teo.click("#tell .record")
    teo.wait_for_timeout(1300)
    teo.click("#tell [type=submit]")  # no need to stop the recording first
    taps += 1
    teo.wait_for_selector("#tell", state="hidden")
    assert taps <= 4
    assert "Nara já pode palpitar" in teo.inner_text("#status")
    assert teo.locator("#act-guess").is_enabled()

    teo.click("#act-guess")
    teo.click("#guess .write")
    teo.fill("#guess textarea", "Um ninho de passarinho")
    teo.click("#guess [type=submit]")
    teo.wait_for_selector("#guess", state="hidden")
    playwright.expect(teo.locator("#act-guess")).to_be_disabled()

    nara = visit("nara")
    assert nara.locator("#act-guess").is_enabled() and nara.locator("#act-tell").is_enabled()
    assert sorted(r["state"] for r in world.store.rounds()) == ["open", "ready"]
    [voice] = world.store.files.glob("*/story-*")
    assert voice.stat().st_size > 1000


def test_changing_the_language_or_closing_loses_nothing(world, visit, tmp_path):
    nara = visit("nara")
    nara.click("#act-tell")
    nara.set_input_files("#tell [name=photo]", picture(tmp_path))
    nara.fill("#tell [name=question]", "Adivinha?")
    nara.click("#tell .record")
    nara.wait_for_timeout(1200)
    nara.click("#tell .record")
    nara.wait_for_selector("#tell audio", state="visible")
    nara.click("#tell [data-close]")
    playwright.expect(nara.locator("#act-tell")).to_contain_text("Continue")
    nara.click("[data-lang=en]")
    assert "Pick up" in nara.inner_text("#act-tell")
    nara.click("#act-tell")
    assert nara.input_value("#tell [name=question]") == "Adivinha?"
    assert nara.is_visible("#tell audio") and nara.is_visible("#tell .photo img")
    assert "What Teo won't hear until January 6" in nara.inner_text("#tell")


def test_sending_for_the_other_person_makes_it_my_turn(world, visit, tmp_path):
    teo = visit("teo")
    teo.click("#act-tell")
    teo.click("#tell .check")
    assert not teo.is_visible("#tell .write")
    (tmp_path / "voice.ogg").write_bytes(b"OggS" + b"\0" * 500)
    teo.fill("#tell [name=question]", "O que é isto na foto?")
    teo.set_input_files("#tell .attach input", tmp_path / "voice.ogg")
    teo.click("#tell [type=submit]")
    teo.wait_for_selector("#tell", state="hidden")
    assert "sua vez de palpitar" in teo.inner_text("#status")
    playwright.expect(teo.locator("#act-guess")).to_be_enabled()


def test_a_guess_that_was_begun_waits_while_another_clue_is_looked_at(world, visit):
    world.open_round(question="O que tem dentro do piano?")
    world.open_round(question="Por que o sapato mora na varanda?")
    teo = visit("teo")
    teo.click("#hanging li:nth-child(2) button")
    teo.click("#guess .record")
    teo.wait_for_timeout(1300)
    teo.click("#guess [data-close]")  # Closing also means "that's it".
    playwright.expect(teo.locator("#act-guess")).to_contain_text("Continue o que você começou")
    teo.click("#hanging li:nth-child(1) button")
    assert not teo.is_visible("#guess audio")
    teo.click("#guess [data-close]")
    teo.click("#act-guess")
    assert "sapato" in teo.inner_text("#clue-question") and teo.is_visible("#guess audio")
    teo.click("#guess [type=submit]")
    teo.wait_for_selector("#guess", state="hidden")
    assert [r["state"] for r in world.store.rounds()] == ["open", "ready"]


def lose_the_answer(route):
    route.fetch()
    route.abort()


def test_a_story_whose_answer_got_lost_is_not_told_twice(world, visit):
    nara = visit("nara")
    nara.route("**/api/rounds", lose_the_answer, times=1)
    nara.click("#act-tell")
    nara.fill("#tell [name=question]", "Adivinha?")
    nara.click("#tell .write")
    nara.fill("#tell textarea", "Era a gata.")
    nara.click("#tell [type=submit]")
    playwright.expect(nara.locator("#tell .error")).to_contain_text("nada se perdeu")
    nara.click("#tell [type=submit]")
    nara.wait_for_selector("#tell", state="hidden")
    assert len(world.store.rounds()) == 1
    nara.click("#act-tell")  # And the next one is another story.
    nara.fill("#tell [name=question]", "E agora?")
    nara.click("#tell .write")
    nara.fill("#tell textarea", "Era o gato.")
    nara.click("#tell [type=submit]")
    nara.wait_for_selector("#tell", state="hidden")
    assert len(world.store.rounds()) == 2


def test_send_waits_for_a_photo_that_is_still_opening(world, visit, tmp_path):
    nara = visit("nara")
    nara.evaluate("""() => {
      const real = window.createImageBitmap;
      const later = () => new Promise((go) => setTimeout(go, 900));
      window.createImageBitmap = async (...all) => (await later(), real(...all));
    }""")
    nara.click("#act-tell")
    nara.click("#tell .write")
    nara.fill("#tell textarea", "Era a gata.")
    nara.set_input_files("#tell [name=photo]", picture(tmp_path))
    nara.click("#tell [type=submit]")
    nara.wait_for_selector("#tell", state="hidden")
    [told] = world.store.rounds()
    assert told["has_photo"] and told["question"] == ""


def test_a_story_sent_for_someone_is_asked_again_to_whoever_sent_it(world, visit, tmp_path):
    form = {"data": {"question": "Why?", "on_behalf": "true"}, "files": {"recording": b"OggS" + b"\0" * 500}}
    rid = world.browser("teo").post("/api/rounds", **form).json()["id"]
    world.browser("teo").post(f"/api/rounds/{rid}/guess", data={"text": "A guess"})
    [manifest] = world.window.lease()
    world.window.ask_again(manifest.round_id, Spoken.STORY)
    teo = visit("teo")
    assert teo.evaluate(BELOW) == 0
    teo.click("#act-again")
    assert "Outro áudio de Nara" in teo.inner_text("#guess") and not teo.is_visible("#guess .write")
    (tmp_path / "voice.ogg").write_bytes(b"OggS" + b"\0" * 900)
    teo.set_input_files("#guess .attach input", tmp_path / "voice.ogg")
    teo.click("#guess [type=submit]")
    teo.wait_for_selector("#guess", state="hidden")
    assert [r["state"] for r in world.store.rounds()] == ["ready"]


def test_the_page_says_when_the_tree_does_not_open_and_tries_again(world, visit):
    nara = visit("nara")
    nara.route("**/api/tree", lambda route: route.abort())
    nara.reload()
    playwright.expect(nara.locator("#status")).to_contain_text("A árvore não abriu")
    assert nara.locator("#act-tell").is_disabled() and nara.locator("#house-left").is_disabled()
    nara.unroute("**/api/tree")
    nara.evaluate("dispatchEvent(new Event('online'))")
    playwright.expect(nara.locator("#act-tell")).to_be_enabled()
    playwright.expect(nara.locator("#status")).to_be_empty()


def test_what_arrives_meanwhile_shows_up_without_a_reload(world, visit):
    world.open_round(question="A primeira")
    teo = visit("teo")
    teo.click("#act-tell")
    world.open_round(question="A segunda")
    teo.click("#tell [data-close]")
    playwright.expect(teo.locator("#act-guess")).to_contain_text("2 pistas")
    teo.locator("#hanging li:nth-child(2) button").focus()
    world.open_round(question="A terceira")
    teo.evaluate("dispatchEvent(new Event('online'))")
    playwright.expect(teo.locator("#act-guess")).to_contain_text("3 pistas")
    assert "A segunda" in teo.evaluate("document.activeElement.ariaLabel"), "the keyboard stays where it was"


def test_a_link_that_was_replaced_says_so(world, visit):
    nara = visit("nara")
    world.store.new_link("nara")
    nara.reload()
    playwright.expect(nara.locator("#note")).to_contain_text("Este link não vale mais")


def test_what_is_missing_is_said_before_anything_is_sent(world, visit):
    nara = visit("nara")
    nara.click("#act-tell")
    nara.click("#tell [type=submit]")
    assert "Falta a pista" in nara.inner_text("#tell .error")
    nara.fill("#tell [name=question]", "Adivinha?")
    nara.click("#tell [type=submit]")
    assert "Falta gravar" in nara.inner_text("#tell .error")
    assert world.store.rounds() == []


@pytest.fixture
def hung(world):
    """Hangs one ornament that Nara told and Teo guessed."""

    def hang(kind, **clue):
        rid = world.open_round(**{"question": "Por que tem um guarda-chuva na geladeira?"} | clue)
        world.browser("teo").post(f"/api/rounds/{rid}/guess", data={"text": "Para gelar a chuva"})
        [manifest] = world.window.lease()
        world.window.deliver(manifest.round_id, kind, now() - timedelta(minutes=1), *photo_globe(photo()))
        return rid

    return hang


def test_a_new_ornament_stands_out_until_it_is_opened(visit, hung):
    rid = hung(Kind.PHOTO)
    nara = visit("nara", asked=(asked := []), motion="no-preference")
    nara.click("#hanging .new button", force=True)  # The tree sways, so it is never still.
    assert sum("cover" in url for url in asked) <= 2  # Once for the tree and once up close.
    assert nara.inner_text("#call") == "Ligar para Teo"
    nara.wait_for_selector(f'#globe[data-ready="{rid}"]')
    nara.click("#ornament [data-close]")
    playwright.expect(nara.locator("#hanging .new")).to_have_count(0)
    assert nara.locator("#hanging .is-photo").count() == 1


def test_a_candle_opens_too(visit, hung):
    rid = hung(Kind.CANDLE)
    nara = visit("nara")
    nara.click("#hanging .is-candle button")
    nara.wait_for_selector(f'#globe[data-ready="{rid}"]')


def test_an_ornament_taken_down_can_be_put_back_later(visit, hung):
    hung(Kind.PHOTO, question="", files={"photo": photo()})
    nara = visit("nara")
    nara.click("#hanging .is-photo button")
    assert nara.inner_text("#ornament-question") == "A pista foi uma foto"
    assert "Esta bola só conta a história em 6 de janeiro" in nara.inner_text("#ornament")
    nara.route("**/visibility", lambda route: route.abort(), times=1)
    nara.click("#take-down")
    playwright.expect(nara.locator("#ornament .error")).to_be_visible()
    nara.click("#take-down")
    playwright.expect(nara.locator("#take-down")).to_have_text("Pendurar de novo")
    nara.click("#ornament [data-close]")
    playwright.expect(nara.locator("#hanging li")).to_have_count(0)
    nara.reload()
    assert nara.evaluate(MEASURE) == {"small": [], "tiny": [], "wide": 0}
    nara.click("#fallen button")
    nara.click("#take-down")
    playwright.expect(nara.locator("#take-down")).to_have_text("Tirar da árvore")
    nara.click("#ornament [data-close]")
    playwright.expect(nara.locator("#hanging .is-photo")).to_have_count(1)
    playwright.expect(nara.locator("#fallen")).to_be_hidden()


def test_opening_early_is_there_for_whoever_looks_for_it_and_takes_two(world, visit, hung):
    nara = visit("nara")
    nara.click("#house-left")
    assert not nara.is_visible("#ask-early"), "there is nothing to open yet"
    hung(Kind.PHOTO)
    world.open_round(question="O que tem dentro do piano?")
    nara = visit("nara")
    assert nara.locator("button:visible", has_text="antes").count() == 0
    nara.click("#hanging .is-photo button")
    assert "só conta a história em 6 de janeiro, Dia de Reis" in nara.inner_text("#opens")
    assert nara.locator("button:visible", has_text="antes").count() == 0, "nor does the ornament"
    nara.click("#ornament [data-close]")

    nara.click("#house-left")
    nara.click("#ask-early")
    assert "Um presente ainda está sem palpite" in nara.inner_text("#early")
    assert nara.evaluate(MEASURE) == {"small": [], "tiny": [], "wide": 0}
    nara.click("#early [type=submit]")
    nara.wait_for_selector("#early", state="hidden")
    assert nara.inner_text("#ask-early") == "Falta o sim de Teo"
    nara.click("#welcome-back")
    assert "Falta o sim de Teo" in nara.inner_text("#status")

    # The other one reads it below the tree. It is not one of the things that wait for him in red.
    teo = visit("teo")
    assert teo.inner_text("#early-note") == "Nara quer abrir a árvore antes"
    assert teo.locator(".act.waits").count() == 1 and teo.evaluate(BELOW) == 0
    teo.click("#early-note")
    teo.click("#early [data-close]")
    assert set(world.store.early()) == {"nara"}, "closing is not an answer"
    teo.click("#early-note")
    teo.click("#early [type=submit]")
    teo.wait_for_selector("#early", state="hidden")
    assert "Combinado" in teo.inner_text("#status")
    teo.click("#act-tell")
    assert "com a bola pronta" in teo.inner_text("#story-legend")
    teo.click("#tell [data-close]")

    # Until the elves begin, either one can change their mind.
    teo.click("#early-note")
    teo.click("#early [type=submit]")
    teo.wait_for_selector("#early", state="hidden")
    assert set(world.store.early()) == {"nara"}
    teo.click("#early-note")
    teo.click("#early [type=submit]")
    teo.wait_for_selector("#early", state="hidden")

    chosen = world.window.opening_day()
    nara = visit("nara")
    assert not nara.is_visible("#early-note")
    nara.click("#hanging .is-photo button")
    assert f"em {chosen.day} de" in nara.inner_text("#opens")


def test_the_picture_stays_when_the_ornament_does_not_load(visit, hung):
    hung(Kind.PHOTO)
    nara = visit("nara")
    nara.route("**/scene.glb", lambda route: route.abort())
    nara.click("#hanging .is-photo button")
    nara.wait_for_selector("#globe[data-drawn]")
    nara.wait_for_timeout(300)
    playwright.expect(nara.locator("#ornament-cover")).to_be_visible()


def test_a_phone_that_takes_3d_away_gets_the_flat_tree(visit, hung):
    hung(Kind.PHOTO)
    nara = visit("nara")
    lose = "document.getElementById('stage').getContext('webgl2').getExtension('WEBGL_lose_context')"
    nara.evaluate(f"{lose}.loseContext()")
    nara.wait_for_selector(".scene.no-3d")
    playwright.expect(nara.locator("#hanging img")).to_be_visible()
    nara.click("#hanging .is-photo button")
    playwright.expect(nara.locator("#ornament-cover")).to_be_visible()


def tone(seconds: float) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setparams((1, 1, 8000, 0, "NONE", None))
        sound.writeframes(bytes(128 + 40 * (i // 20 % 2) for i in range(int(8000 * seconds))))
    return out.getvalue()


def speak(world, rid, guess=None, story=None):
    """Each voice is a caption and a sound, or a caption alone."""
    since = now() - timedelta(minutes=1)
    for role, said in {"guess": guess, "story": story}.items():
        if said:
            world.window.give_voice(rid, Spoken(role), since, *said)


STORY_WORDS = [["Eu", 0.1], ["pus", 0.4], ["um", 0.7], ["guarda-chuva.", 0.9], ["A", 1.5], ["gata", 1.7], ["subiu", 2.0], ["na", 2.3], ["cortina.", 2.5]]  # noqa: E501  # fmt: skip


def test_the_guess_is_heard_first_then_the_best_line_then_everything(world, visit, hung):
    rid = hung(Kind.MISS)
    guess = {"words": [["Para", 0.0], ["gelar", 0.3], ["a", 0.5], ["chuva.", 0.6]], "end": 1.0}
    story = {
        "words": STORY_WORDS,
        "end": 3.0,
        "best": [1.42, 3.0],
        "cues": [[1.7, "picture"], [2.5, "nothing"]],
    }
    speak(world, rid, (guess, tone(1)), (story, tone(3)))
    nara = visit("nara")
    playwright.expect(nara.locator("#status")).to_have_text("A árvore já fala. Toque numa bola para ouvir.")
    nara.click("#hanging .is-miss button")
    nara.wait_for_selector(f'#globe[data-ready="{rid}"]')
    said, listen = nara.locator("#said"), nara.locator("#listen")
    playwright.expect(listen).to_have_text("Ouvir")
    # Only the ornament: the words that change are on the same canvas, further down.
    glass = nara.locator("#ornament .globe").bounding_box()
    before, at = nara.screenshot(clip=glass), listen.bounding_box()
    listen.click()
    playwright.expect(said).to_contain_text("O palpite de Teo")
    playwright.expect(said.locator(".said").last).to_have_text("chuva.")
    playwright.expect(listen).to_have_text("Parar")
    playwright.expect(said).to_contain_text("O que aconteceu, por Nara")
    playwright.expect(said).to_contain_text("A gata subiu na cortina.")
    playwright.expect(said).not_to_contain_text("guarda-chuva")
    assert listen.bounding_box()["y"] == at["y"], "the button stays under the finger"
    box = said.bounding_box()
    assert box["y"] + box["height"] <= PHONE["height"], "what is said is on the first screen"
    playwright.expect(said.locator(".said").last).to_have_text("gata")
    nara.wait_for_timeout(250)
    assert nara.screenshot(clip=glass) != before, "what is said lights up"
    playwright.expect(listen).to_have_text("Ouvir a história inteira")
    listen.click()
    playwright.expect(said).to_contain_text("Eu pus um guarda-chuva.")
    listen.click()
    playwright.expect(listen).to_have_text("Ouvir a história inteira")
    nara.click("#ornament [data-close]")
    nara.click("#hanging .is-miss button")
    playwright.expect(listen).to_have_text("Ouvir")
    playwright.expect(said).to_be_hidden()


def test_what_is_said_hops_and_comes_back_to_its_place(visit):
    heights = visit("nara", motion="no-preference").evaluate("""async () => {
      const { Globe } = await import("/tree/globe.js");
      const { Group } = await import("/vendor/three-0.188.0.js");
      const globe = new Globe(document.createElement("canvas"));
      const cat = Object.assign(new Group(), { name: "cat" });
      cat.position.y = 0.2;
      globe.inside = new Group().add(cat);
      globe.light("cat");
      return [100, 100, 100, 1400].map((step) => (globe.shine(step), cat.position.y));
    }""")
    assert max(heights) > 0.25 and heights[-1] == 0.2


def test_captions_that_do_not_load_can_be_asked_for_again(world, visit, hung):
    speak(world, hung(Kind.PHOTO), story=({"text": "A gata tinha medo."}, None))
    nara = visit("nara")
    nara.route("**/voices", lambda route: route.abort(), times=1)
    nara.click("#hanging .is-photo button")
    playwright.expect(nara.locator("#said")).to_contain_text("O som não abriu")
    nara.click("#listen")
    playwright.expect(nara.locator("#listen")).to_have_text("Ler o que aconteceu")


def test_the_example_puts_itself_together_as_it_is_told(world, visit):
    world.forget_the_yes("nara")
    seen = visit("nara").evaluate("""async () => {
      const { makeExample } = await import("/tree/example.js");
      const { Globe } = await import("/tree/globe.js");
      const globe = new Globe(document.createElement("canvas"));
      globe.inside = makeExample();
      const parts = [...new Set(globe.inside.userData.steps.flat())];
      return [0, 1, 2, 3, 4].map((step) => (globe.tell(step), parts.filter((part) => part.visible).length));
    }""")
    assert seen == [4, 3, 3, 4, 4]


def test_what_was_written_is_read(world, visit, hung):
    rid = hung(Kind.PHOTO)
    speak(world, rid, ({"text": "Para gelar"}, None), ({"text": "A gata tinha medo do guarda-chuva."}, None))
    teo = visit("teo")
    teo.click("#hanging .is-photo button")
    playwright.expect(teo.locator("#listen")).to_have_text("Ler o que aconteceu")
    teo.click("#listen")
    playwright.expect(teo.locator("#said")).to_contain_text("Para gelar")
    playwright.expect(teo.locator("#said")).to_contain_text("O que aconteceu, por Nara")
    playwright.expect(teo.locator("#said")).to_contain_text("A gata tinha medo")
    playwright.expect(teo.locator("#listen")).to_have_text("Ler o que aconteceu")


def test_a_recording_made_here_can_start_in_the_middle(world, visit, hung):
    """What a browser records has no index, and the best line starts in the middle of it."""
    rid = hung(Kind.MISS)
    nara = visit("nara")
    recorded = nara.evaluate(
        """async () => {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          const recorder = new MediaRecorder(stream), parts = [];
          recorder.ondataavailable = (event) => parts.push(event.data);
          const done = new Promise((resolve) => (recorder.onstop = resolve));
          recorder.start();
          await new Promise((resolve) => setTimeout(resolve, 3200));
          recorder.stop();
          await done;
          return [...new Uint8Array(await new Blob(parts).arrayBuffer())];
        }"""
    )
    story = {"words": STORY_WORDS, "end": 3.0, "best": [1.42, 3.0], "cues": []}
    speak(world, rid, ({"text": "Gelo"}, None), (story, bytes(recorded)))
    nara.reload()
    nara.click("#hanging .is-miss button")
    nara.click("#listen")
    said = nara.locator("#said")
    playwright.expect(said).to_contain_text("A gata subiu na cortina.")
    started = time.monotonic()
    playwright.expect(nara.locator("#listen")).to_have_text("Ouvir a história inteira")
    assert time.monotonic() - started < 2.5, "it started from the beginning"


def test_a_candle_still_asks_for_a_call_first(world, visit, hung):
    rid = hung(Kind.CANDLE)
    world.window.give_voice(rid, Spoken.STORY, now(), {"text": "Senti sua falta."}, None)
    nara = visit("nara")
    nara.click("#hanging .is-candle button")
    playwright.expect(nara.locator("#listen")).to_have_class("soft")
    playwright.expect(nara.locator("#call")).to_have_class("main")
    nara.click("#listen")
    playwright.expect(nara.locator("#said")).to_contain_text("Senti sua falta.")


def test_turning_the_tree_over_an_ornament_does_not_open_it(visit, hung):
    hung(Kind.HIT)
    nara = visit("nara")
    nara.wait_for_timeout(300)
    box = nara.locator("#hanging .is-hit button").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    nara.mouse.move(x, y)
    nara.mouse.down()
    nara.mouse.move(x + 40, y, steps=4)
    nara.mouse.up()
    nara.wait_for_timeout(300)
    assert not nara.locator("#ornament").is_visible()
    assert abs(nara.locator("#hanging .is-hit button").bounding_box()["x"] - box["x"]) > 10


def test_what_can_be_seen_can_be_tapped(visit, hung):
    hung(Kind.HIT)
    nara = visit("nara")
    ornament = nara.locator("#hanging .is-hit")

    def turn(distance):
        nara.mouse.move(20, 330)
        nara.mouse.down()
        nara.mouse.move(20 + distance, 330, steps=5)
        nara.mouse.up()
        nara.wait_for_timeout(400)

    turn(210)  # Behind the tree, but sticking out at the side.
    playwright.expect(ornament).to_have_css("opacity", "1")
    turn(140)  # Right behind it.
    playwright.expect(ornament).to_have_css("opacity", "0")
    nara.keyboard.press("Tab")
    ornament.locator("button").focus()  # The keyboard brings it back to the front.
    playwright.expect(ornament).to_have_css("opacity", "1")
    ornament.locator("button").click()
    assert nara.locator("#ornament").is_visible()


def test_a_phone_without_3d_can_do_everything(visit, hung):
    hung(Kind.PHOTO)
    nara = visit("nara", flat=True)
    assert nara.is_visible(".flat") and nara.is_visible("#hanging img")
    nara.click("#hanging .is-photo button")
    assert nara.is_visible("#ornament-cover")


BELOW = """() => [...document.querySelectorAll('.act:not([hidden])')]
  .filter((e) => e.getBoundingClientRect().bottom > innerHeight).length"""


def test_both_actions_fit_on_the_first_screen_in_every_state(world, visit):
    nara = visit("nara")
    assert nara.evaluate(BELOW) == 0
    rid = world.open_round()
    world.open_round()
    for who in ("nara", "teo"):
        assert visit(who).evaluate(BELOW) == 0, who
    world.browser("teo").post(f"/api/rounds/{rid}/guess", data={"text": "A guess"})
    assert visit("teo").evaluate(BELOW) == 0


MEASURE = """() => {
  const seen = (e) => e.checkVisibility() && e.getBoundingClientRect().width > 1;
  const small = [...document.querySelectorAll('button, a, .photo, .attach, .check, input[type=text], input[type=tel], textarea')]
    .filter((e) => seen(e) && !e.closest('#hanging') && e.getBoundingClientRect().height < 47.5).map((e) => e.outerHTML.slice(0, 90));
  const tiny = [...document.querySelectorAll('body *')]
    .filter((e) => seen(e) && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && parseFloat(getComputedStyle(e).fontSize) < 18)
    .map((e) => e.outerHTML.slice(0, 90));
  return { small, tiny, wide: document.documentElement.scrollWidth - innerWidth };
}"""  # noqa: E501


@pytest.mark.parametrize("width", [320, 390, 1280])
def test_text_and_targets_are_big_enough_everywhere(world, visit, width):
    world.open_round(question="O que tem dentro do piano?")
    page = visit("teo", viewport={"width": width, "height": 800})
    for opened in (None, "#act-tell", "#act-guess"):
        if opened:
            page.click(opened)
        assert page.evaluate(MEASURE) == {"small": [], "tiny": [], "wide": 0}, opened
        if opened:
            page.click("dialog[open] [data-close]")


def test_the_invitation_explains_the_game_and_asks_for_a_yes(world, visit):
    world.forget_the_yes("nara")
    nara = visit("nara")
    assert "Teo convidou você" in nara.inner_text("#welcome-title")
    nara.wait_for_selector("#globe[data-ready=example]")
    nara.keyboard.press("Escape")
    assert nara.is_visible("#start") and not nara.is_visible("#welcome-back")
    # One example, one short screen at a time, with the button always under the same finger.
    told, places = [], set()
    for _ in range(5):
        told.append(nara.inner_text("#game"))
        places.add(nara.locator("#start").bounding_box()["y"])
        assert nara.evaluate(MEASURE) == {"small": [], "tiny": [], "wide": 0}
        nara.click("#start")
    assert len(places) == 1 and places.pop() + 52 <= PHONE["height"]
    for step, words in enumerate(["adivinhar", "Teo deixa uma pista", "palpite", "A gata", "6 de janeiro"]):
        assert words in told[step]
    nara.click("#welcome-back")
    assert nara.inner_text("#game") == told[4]
    nara.click("#start")
    assert nara.evaluate(MEASURE) == {"small": [], "tiny": [], "wide": 0}

    # What she typed survives a change of language, and a wrong number says so without losing the name.
    nara.fill("#join [name=name]", "Tia Nara")
    nara.fill("#join [name=phone]", "90000-0000")
    nara.click("#welcome [data-lang=en]")
    assert nara.inner_text("#join [type=submit]") == "I agree, let's play"
    nara.click("#welcome [data-lang=pt]")
    nara.click("#join [type=submit]")
    playwright.expect(nara.locator("#join .error")).to_contain_text("DDD")
    assert not world.store.person_by_link(world.links["nara"])["joined_at"]
    nara.fill("#join [name=phone]", "(11) 90000-0000")
    nara.click("#join [type=submit]")
    nara.wait_for_selector("#welcome", state="hidden")
    playwright.expect(nara.locator("#name-left")).to_have_text("Tia Nara")
    assert "Tia Nara" in nara.inner_text("#status")

    # The house is where she corrects it later.
    nara.click("#house-left")
    assert nara.input_value("#join [name=phone]") == "(11) 90000-0000"
    nara.fill("#join [name=name]", "Nara")
    nara.click("#join [type=submit]")
    nara.wait_for_selector("#welcome", state="hidden")
    playwright.expect(nara.locator("#name-left")).to_have_text("Nara")

    # A longer name gets the room it needs.
    nara.click("#house-left")
    nara.fill("#join [name=name]", "Nara Regina")
    nara.click("#join [type=submit]")
    nara.wait_for_selector("#welcome", state="hidden")
    playwright.expect(nara.locator("#name-left")).to_have_text("Nara Regina")
    nara.wait_for_timeout(300)
    mine, theirs = (nara.locator(name).bounding_box()["height"] for name in ("#name-left", "#name-right"))
    assert mine < 1.5 * theirs, "still one line"


def test_nobody_sends_the_voice_of_someone_who_has_not_said_yes(world, visit):
    world.forget_the_yes("nara")
    teo = visit("teo")
    assert "Nara ainda não abriu o convite" in teo.inner_text("#act-guess span")
    teo.click("#act-tell")
    assert not teo.is_visible("#behalf")


def test_the_button_to_guess_is_there_without_scrolling(world, visit):
    world.open_round(files={"photo": ("clue.jpg", photo((1200, 1500)), "image/jpeg")})
    teo = visit("teo")
    teo.click("#act-guess")
    teo.wait_for_function("() => document.querySelector('#clue-photo').naturalWidth > 0")
    button = teo.locator("#guess .record").bounding_box()
    assert button["y"] + button["height"] <= PHONE["height"]


def test_a_stranger_sees_the_sample_tree_and_cannot_act(world, visit):
    world.open_round(question="Private question")
    page = visit(None, locale="en-US")
    assert "made up" in page.inner_text("#note")
    assert not page.locator(".act:visible").count()
    assert "Private question" not in page.content()

    # Whoever arrives here has never heard of the game, and nobody asks them for anything.
    page.wait_for_selector(".scene.deep")
    page.click("#sample-rules")
    for _ in range(5):
        page.click("#start")
    page.wait_for_selector("#welcome", state="hidden")
    assert not page.is_visible("#join")

    # Every ornament of the sample opens, and says who is speaking.
    tree = json.loads((ROOT / "sample/tree.json").read_text("utf-8"))
    assert page.locator("#hanging li").count() == len(tree["ornaments"]) > 0
    page.evaluate("document.querySelector('#hanging button').click()")
    page.wait_for_selector("#globe[data-ready]")
    page.click("#listen")
    assert tree["other"]["name"] in page.inner_text("#said") or tree["me"]["name"] in page.inner_text("#said")
