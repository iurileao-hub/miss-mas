"""The public service. Two people and their tree; for everyone else, the sample tree."""

import json
import re
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware

from shared.contracts import MAX_NAME, MAX_PHOTO, MAX_QUESTION, MAX_TEXT, MAX_VOICE, Role, State, Strict, now
from shared.pair import Pair
from window.media import BadUpload, clean_photo, voice_type
from window.store import NotAllowed, Store, TooMany, Upload

WEB = Path(__file__).parent / "web"
COOKIE = "miss-mas"
MAX_BODY = MAX_PHOTO + MAX_VOICE + 100_000
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' blob:; "
        "media-src 'self' blob:; connect-src 'self' blob:; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex",
}


class Visibility(Strict):
    taken_down: bool


class Early(Strict):
    yes: bool


class Joining(Strict):
    name: str
    phone: str


def refuse(status: int, code: str) -> HTTPException:
    """`code` is a word the interface knows how to explain in both languages."""
    return HTTPException(status, code)


def phone_number(typed: str, lang: str) -> str:
    """The number as the whole world dials it. Without a +, a speaker of Brazilian Portuguese is in Brazil."""
    digits = re.sub(r"\D", "", typed)
    if not typed.strip().startswith("+"):
        digits = digits.lstrip("0")
        if lang == "pt-BR" and len(digits) in (10, 11):
            digits = "55" + digits
        if not digits.startswith("55"):
            raise BadUpload("phone_unclear")
    # In Brazil: two digits for the area, then nine for a mobile phone or eight for a landline.
    good = r"55[1-9]{2}(9\d{8}|[2-5]\d{7})" if digits.startswith("55") else r"[1-9]\d{7,14}"
    if not re.fullmatch(good, digits):
        raise BadUpload("phone_unclear")
    return "+" + digits


async def spoken_or_written(recording: UploadFile | None, text: str) -> Upload:
    # A form sends each line break as two characters.
    text = text.replace("\r\n", "\n").strip()
    if recording and not text:
        data = await recording.read(MAX_VOICE + 1)
        return Upload(voice_type(data), data)
    if text and not recording:
        if len(text) > MAX_TEXT:
            raise BadUpload("text_too_long")
        return Upload.written(text)
    raise BadUpload("voice_or_text")


class BodyLimit:
    """Counts what really arrives, because a header can say anything."""

    def __init__(self, app, most: int):
        self.app, self.most = app, most

    async def __call__(self, scope, receive, send):
        seen = 0

        async def counted():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > self.most:
                raise HTTPException(413, "too_big")
            return message

        await self.app(scope, counted if scope["type"] == "http" else receive, send)


def create_app(store: Store, pair: Pair, sample: Path) -> FastAPI:
    app = FastAPI(openapi_url=None)
    app.add_middleware(BodyLimit, most=MAX_BODY)

    def visitor(request: Request):
        token = request.cookies.get(COOKIE)
        return store.person_by_link(token) if token else None

    @app.middleware("http")
    async def guard(request: Request, call_next):
        response = None
        if request.method not in ("GET", "HEAD"):
            # A page from another site can make a browser send our cookie, but cannot forge this header.
            if urlsplit(request.headers.get("origin", "")).netloc != request.headers.get("host"):
                response = JSONResponse({"detail": "wrong_origin"}, 403)
            elif not request.headers.get("content-length", "").isdigit():
                response = JSONResponse({"detail": "length_required"}, 411)
            elif int(request.headers["content-length"]) > MAX_BODY:
                response = JSONResponse({"detail": "too_big"}, 413)
            elif not await run_in_threadpool(visitor, request):
                # Asked here, before anything reads the body: a stranger has nothing to send.
                response = JSONResponse({"detail": "not_found"}, 404)
        response = response or await call_next(request)
        response.headers.update(HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif request.url.path.startswith("/vendor/"):
            response.headers["Cache-Control"] = "public, max-age=2592000"
        else:
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    @app.exception_handler(BadUpload)
    async def bad_upload(_: Request, error: BadUpload):
        return JSONResponse({"detail": error.code}, 422)

    @app.exception_handler(NotAllowed)
    async def not_allowed(_: Request, __: NotAllowed):
        return JSONResponse({"detail": "not_allowed"}, 409)

    @app.exception_handler(TooMany)
    async def too_many(_: Request, __: TooMany):
        return JSONResponse({"detail": "too_many"}, 429)

    def member(person: Annotated[object, Depends(visitor)]):
        if not person:
            raise refuse(404, "not_found")
        return person

    def player(person: Annotated[object, Depends(member)]):
        # Nobody's voice, photo or words come in before that person has said yes.
        if not person["joined_at"]:
            raise refuse(409, "join_first")
        return person

    Visitor, Member = Annotated[object, Depends(visitor)], Annotated[object, Depends(member)]
    Player = Annotated[object, Depends(player)]

    @app.get("/t/{token}")
    def enter(token: str):
        if not store.person_by_link(token):
            return RedirectResponse("/?link=unknown", 303)
        response = RedirectResponse("/", 303)
        response.set_cookie(
            COOKIE, token, max_age=120 * 86_400, httponly=True, secure=True, samesite="lax", path="/"
        )
        return response

    @app.get("/api/tree")
    def tree(request: Request, me: Visitor):
        if not me:
            # An old link in a phone that was already in must not look like somebody else's tree.
            old = {"link": "unknown"} if request.cookies.get(COOKIE) else {}
            return json.loads((sample / "tree.json").read_text("utf-8")) | old
        other = store.other(me["id"])
        early = store.early()
        settled = next(iter(early.values()), None)
        chosen = pair.opening_on(settled)
        hanging = store.ornaments()
        shown = {o["round_id"] for o in hanging}
        rounds = store.rounds()
        # A present and the ornament it becomes hang in the same place, today and in January.
        place = {row["id"]: i for i, row in enumerate(rounds)}

        def card(person) -> dict:
            shown = {key: person[key] for key in ("id", "name", "phone")}
            return shown | {"joined": bool(person["joined_at"])}

        def view(row) -> dict:
            # The list of what may be told. A story, a guess or a transcript is never on it.
            making = row["state"] in (State.READY, State.MAKING, State.HUNG)
            asked = store.asked(row)
            return {
                "id": row["id"],
                "place": place[row["id"]],
                "state": State.MAKING if making else row["state"],
                "storyteller": row["storyteller_id"],
                "guesser": row["guesser_id"],
                "question": row["question"],
                # The photo is gone as soon as the ornament is delivered, which is nobody's business yet.
                "has_photo": bool(row["has_photo"]) and not making,
                "resend": row["resend_what"] if asked == me["id"] else None,
                "waiting_for": {State.OPEN: row["guesser_id"], State.RESEND: asked}.get(row["state"]),
            }

        return {
            "sample": False,
            "me": {**card(me), "lang": me["spoken_lang"]},
            "other": card(other),
            "opening_day": chosen.opening_day.isoformat(),
            "opened": now() >= chosen.opening(),
            "early": {"me": me["id"] in early, "other": other["id"] in early, "settled": bool(settled)},
            "rounds": [view(row) for row in rounds if row["id"] not in shown],
            "ornaments": [
                {
                    "id": o["round_id"],
                    "place": place[o["round_id"]],
                    "kind": o["kind"],
                    "storyteller": o["storyteller_id"],
                    "question": o["question"],
                    "taken_down": bool(o["taken_down"]),
                    "scene": f"/ornaments/{o['round_id']}/scene.glb",
                    "cover": f"/ornaments/{o['round_id']}/cover.webp",
                    "voices": f"/api/ornaments/{o['round_id']}/voices" if o["speaks"] else None,
                }
                for o in hanging
            ],
        }

    @app.post("/api/me", status_code=204)
    def join(me: Member, typed: Joining):
        name = " ".join(typed.name.split())
        if not name or len(name) > MAX_NAME:
            raise BadUpload("name_missing")
        store.join(me["id"], name, phone_number(typed.phone, me["spoken_lang"]))

    @app.post("/api/early", status_code=204)
    def early(me: Player, wish: Early):
        store.wish_early(me["id"], wish.yes)

    @app.post("/api/rounds", status_code=201)
    async def open_round(
        me: Player,
        id: Annotated[UUID | None, Form()] = None,
        question: Annotated[str, Form()] = "",
        photo: Annotated[UploadFile | None, File()] = None,
        recording: Annotated[UploadFile | None, File()] = None,
        text: Annotated[str, Form()] = "",
        on_behalf: Annotated[bool, Form()] = False,
    ):
        question = " ".join(question.split())
        if len(question) > MAX_QUESTION:
            raise BadUpload("question_too_long")
        if not (question or photo):
            raise BadUpload("clue_missing")
        if on_behalf and text.strip():
            # Whoever pastes a written story has read it, and can no longer guess.
            raise BadUpload("on_behalf_needs_voice")
        other = store.other(me["id"])
        if on_behalf and not other["joined_at"]:
            raise refuse(409, "other_not_joined")
        story = await spoken_or_written(recording, text)
        clue = Upload("image/jpeg", clean_photo(await photo.read(MAX_PHOTO + 1))) if photo else None
        storyteller, guesser = (other["id"], me["id"]) if on_behalf else (me["id"], other["id"])
        rid = id or uuid4()
        store.open_round(rid, storyteller, guesser, me["id"], question, clue, story)
        return {"id": rid}

    @app.get("/api/rounds/{round_id}/clue")
    def clue(round_id: UUID, me: Member):
        row = next((r for r in store.rounds() if r["id"] == str(round_id)), None)
        found = row and row["state"] in (State.OPEN, State.RESEND) and store.file(round_id, Role.CLUE)
        if not found:
            raise refuse(404, "not_found")
        return Response(found.data, media_type=found.mime)

    @app.post("/api/rounds/{round_id}/guess", status_code=204)
    async def guess(
        round_id: UUID,
        me: Player,
        recording: Annotated[UploadFile | None, File()] = None,
        text: Annotated[str, Form()] = "",
    ):
        store.add_guess(round_id, me["id"], await spoken_or_written(recording, text))

    @app.post("/api/rounds/{round_id}/resend", status_code=204)
    async def resend(
        round_id: UUID,
        me: Player,
        recording: Annotated[UploadFile | None, File()] = None,
        text: Annotated[str, Form()] = "",
    ):
        store.send_again(round_id, me["id"], await spoken_or_written(recording, text))

    def ornament_file(round_id: UUID, column: str, mime: str):
        path = store.ornament_file(round_id, column)
        if not path:
            raise refuse(404, "not_found")
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/ornaments/{round_id}/scene.glb")
    def scene(round_id: UUID, me: Member):
        return ornament_file(round_id, "path_scene", "model/gltf-binary")

    @app.get("/ornaments/{round_id}/cover.webp")
    def cover(round_id: UUID, me: Member):
        return ornament_file(round_id, "path_cover", "image/webp")

    @app.post("/api/ornaments/{round_id}/visibility", status_code=204)
    def visibility(round_id: UUID, me: Player, wish: Visibility):
        store.take_down(round_id, wish.taken_down)

    @app.get("/api/ornaments/{round_id}/voices")
    def voices(round_id: UUID, me: Member):
        found = store.voices(round_id)
        if not found:
            raise refuse(404, "not_found")
        return {
            v["role"]: {
                "caption": json.loads(v["caption"]),
                "recording": f"/api/ornaments/{round_id}/voices/{v['role']}" if v["path"] else None,
            }
            for v in found
        }

    @app.get("/api/ornaments/{round_id}/voices/{role}")
    def voice(round_id: UUID, role: str, me: Member):
        found = next((v for v in store.voices(round_id) if v["role"] == role and v["path"]), None)
        if not found:
            raise refuse(404, "not_found")
        return FileResponse(store.files / found["path"], media_type=found["mime"])

    app.mount("/sample", StaticFiles(directory=sample / "ornaments", check_dir=False))
    app.mount("/", GZipMiddleware(StaticFiles(directory=WEB, html=True), minimum_size=2000))
    return app
