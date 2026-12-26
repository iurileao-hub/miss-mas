"""One night: take the rounds that are ready and hang one ornament for each.

Every step leaves its result in runs/<round>/, and a step that already left one is not done again. A round
that breaks does not stop the others: its lease runs out, and the next night takes it from where it stopped.
"""

import json
import logging
import shutil
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

import anthropic
import httpx

from shared.contracts import Kind, Manifest, Role, Spoken, now
from shared.glb import read_glb
from shared.pair import Pair
from workshop import elf, studio
from workshop.brief import Brief, NoAnswer, last_look, read
from workshop.candle import candle
from workshop.keep import keep
from workshop.listen import Unclear, listen
from workshop.photo_globe import photo_globe
from workshop.window_client import Window

log = logging.getLogger("workshop")

LAST_TRY = 2
SOUNDS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "m4a",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
}


@dataclass(frozen=True)
class Outside:
    """The three connectors."""

    claude: anthropic.Anthropic
    claude_gateway: str
    deepgram: httpx.Client
    box: httpx.Client


def night(window: Window, pair: Pair, runs: Path, outside: Outside) -> int:
    """Returns how many rounds broke."""
    elf.check()
    broken = 0
    rounds = window.lease()
    log.info("%d round(s) tonight", len(rounds))
    for manifest in rounds:
        folder = runs / str(manifest.round_id)
        folder.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        try:
            kind = make(window, pair, folder, manifest, outside)
            log.info("round %s: %s, in %d s", manifest.round_id, kind, time.monotonic() - started)
        except elf.Armed:
            raise
        except Exception as error:
            # The stories are private, and a message can quote them: only the kind of error is logged.
            broken += 1
            log.error("round %s broke: %s", manifest.round_id, type(error).__name__)
            log.debug("", exc_info=True)
            if manifest.attempts >= LAST_TRY:
                try:
                    hang_photo(window, pair, folder, manifest)
                except Exception as second:
                    log.error(
                        "round %s has no photo globe either: %s", manifest.round_id, type(second).__name__
                    )
    for folder in sorted(p.parent for p in runs.glob("*/hung.json") if not (p.parent / "kept").exists()):
        try:
            put_away(folder, outside.box)
        except Exception as error:
            log.error("round %s is not in Box yet: %s", folder.name, type(error).__name__)
    return broken


def make(window: Window, pair: Pair, folder: Path, manifest: Manifest, outside: Outside) -> str:
    (folder / "manifest.json").write_text(manifest.model_dump_json(indent=2), "utf-8")
    for role in manifest.files:
        if not (folder / role).exists():
            (folder / role).write_bytes(window.file(manifest.round_id, role))

    said = {}
    for role, lang in ((Role.STORY, manifest.storyteller_lang), (Role.GUESS, manifest.guesser_lang)):
        try:
            said[role] = hear(folder, manifest, role, lang, pair.names, outside.deepgram)
        except Unclear:
            window.ask_again(manifest.round_id, Spoken(role))
            shutil.rmtree(folder)
            return f"asked for the {role} again"

    clue = folder / Role.CLUE
    photo = clue.read_bytes() if clue.exists() else None
    try:
        answer = once(
            folder / "brief.json",
            lambda: read(
                outside.claude, manifest.question, said[Role.STORY], said[Role.GUESS], photo
            ).model_dump(mode="json"),
        )
    except NoAnswer as error:
        log.info("round %s: no brief (%s)", manifest.round_id, error)
        return hang_photo(window, pair, folder, manifest)
    brief = Brief.model_validate(answer)
    if brief.kind is Kind.CANDLE:
        return hang(window, pair, folder, manifest, Kind.CANDLE, *candle())

    best = build(folder, brief, outside)
    if best is None:
        return hang_photo(window, pair, folder, manifest)
    scene, cover = (best / "scene.glb").read_bytes(), (best / "cover.webp").read_bytes()
    return hang(window, pair, folder, manifest, brief.kind, scene, cover)


def hear(
    folder: Path, manifest: Manifest, role: Role, lang: str, names: tuple[str, ...], deepgram: httpx.Client
) -> str:
    mime = manifest.files[role]
    data = (folder / role).read_bytes()
    if mime == "text/plain":
        return data.decode("utf-8")
    return once(
        folder / f"{role}.words.json",
        lambda: listen(deepgram, data, mime, lang, names, manifest.question).to_dict(),
    )["text"]


def build(folder: Path, brief: Brief, outside: Outside) -> Path | None:
    """The elf makes a scene, looks at it, and retouches it. Returns the folder of the version to hang."""
    first, second = folder / "first", folder / "second"
    started = time.monotonic()
    cast, gold = [part.part for part in brief.cast], brief.kind is Kind.HIT

    def work(place: Path, told: str, dollars: float) -> float:
        left = elf.SECONDS - (time.monotonic() - started)
        try:
            cost = elf.work(place, told, outside.claude_gateway, dollars, max(left, 60))
            log.info("the elf worked on the %s version for US$ %.2f", place.name, cost)
            return cost
        except elf.Stopped as error:
            log.info("the elf stopped at the %s version: %s", place.name, error)
            return dollars

    def one() -> dict:
        first.mkdir(exist_ok=True)
        cost = work(first, elf.task(brief), elf.DOLLARS)
        return {"cost": cost} | asdict(studio.inspect(first, cast, gold))

    def two() -> dict:
        second.mkdir(exist_ok=True)
        for name in ("scene.js", "sheet.png"):
            if (first / name).exists():
                shutil.copy(first / name, second / name)
        found = studio.Report(made["problems"], made["advice"], made["numbers"])
        cost = work(second, elf.task(brief, found), max(elf.DOLLARS - made["cost"], 0.5))
        return {"cost": cost} | asdict(studio.inspect(second, cast, gold))

    made = once(first / "report.json", one)
    retouched = once(second / "report.json", two) if (first / "scene.js").exists() else {"problems": ["none"]}
    good = {p.name: p for p, found in ((first, made), (second, retouched)) if not found["problems"]}
    log.info("%d version(s) passed the inspector", len(good))
    if not good:
        return None

    def look() -> str:
        sheets = {name: (place / "sheet.png").read_bytes() for name, place in good.items()}
        return last_look(outside.claude, sheets, brief.avoid)

    try:
        return good.get(once(folder / "choice.json", look))
    except NoAnswer:
        return None


def hang_photo(window: Window, pair: Pair, folder: Path, manifest: Manifest) -> str:
    """The ornament that never fails."""
    clue = folder / Role.CLUE
    globe = photo_globe(clue.read_bytes() if clue.exists() else None)
    return hang(window, pair, folder, manifest, Kind.PHOTO, *globe)


def hang(
    window: Window, pair: Pair, folder: Path, manifest: Manifest, kind: Kind, scene: bytes, cover: bytes
) -> str:
    read_glb(scene)
    (folder / "scene.glb").write_bytes(scene)
    (folder / "cover.webp").write_bytes(cover)
    visible_from = pair.next_morning(now())
    window.deliver(manifest.round_id, kind, visible_from, scene, cover)
    day = now().astimezone(ZoneInfo(pair.timezone)).date()
    done = {"kind": kind, "visible_from": visible_from.isoformat(), "day": day.isoformat()}
    (folder / "hung.json").write_text(json.dumps(done), "utf-8")
    return kind


def put_away(folder: Path, box: httpx.Client) -> None:
    manifest = Manifest.model_validate_json((folder / "manifest.json").read_text("utf-8"))
    (folder / "question.txt").write_text(manifest.question, "utf-8")
    files = {"question.txt": folder / "question.txt"}
    for role, mime in manifest.files.items():
        ending = {"image/jpeg": "jpg", "text/plain": "txt"}.get(mime) or SOUNDS[mime]
        files[f"{role}.{ending}"] = folder / role
    for name in ("story.words.json", "guess.words.json", "scene.glb", "cover.webp"):
        if (folder / name).exists():
            files[name] = folder / name
    day = json.loads((folder / "hung.json").read_text("utf-8"))["day"]
    keep(box, f"{day}-{manifest.round_id}", files)
    (folder / "kept").touch()
    log.info("round %s is in Box", manifest.round_id)


def once[Result](path: Path, work: Callable[[], Result]) -> Result:
    """The result left in `path` by an earlier try, or the result of doing the work now."""
    if path.exists():
        return json.loads(path.read_text("utf-8"))
    result = work()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    return result
