"""The internal service. Only a Sprite with the `workshop` label can reach it.

The network decides who gets here, so there is no password. What arrives is still checked: the
window does not trust the workshop's files more than it has to.
"""

import json
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import AwareDatetime

from shared.contracts import (
    MAX_CAPTION,
    MAX_COVER,
    MAX_SCENE,
    MAX_VOICE,
    Kind,
    Lease,
    Opening,
    ResendRequest,
    Role,
    Spoken,
    now,
)
from shared.glb import BadScene, read_glb
from shared.pair import Pair
from window.media import BadUpload, voice_type
from window.store import NotAllowed, Store, Upload


def create_app(store: Store, pair: Pair) -> FastAPI:
    app = FastAPI(openapi_url=None)

    @app.exception_handler(NotAllowed)
    async def not_allowed(_: Request, __: NotAllowed):
        return JSONResponse({"detail": "not_allowed"}, 409)

    @app.get("/", status_code=204)
    def awake():
        """The workshop knocks before it asks for anything."""

    @app.post("/opening")
    def opening() -> Opening:
        """Asked at the start of each night. The first one after both said yes settles the day."""
        return Opening(day=store.settle_early(min(pair.next_morning(now()).date(), pair.opening_day)))

    @app.post("/lease")
    def lease() -> Lease:
        return Lease(rounds=store.lease())

    @app.get("/rounds/{round_id}/files/{role}")
    def file(round_id: UUID, role: Role):
        found = store.file(round_id, role)
        if not found:
            raise HTTPException(404)
        return Response(
            found.data if found.data is not None else (found.text or "").encode(),
            headers={"Content-Type": found.mime},
        )

    @app.post("/rounds/{round_id}/ornament", status_code=204)
    async def ornament(
        round_id: UUID,
        kind: Annotated[Kind, Form()],
        visible_from: Annotated[AwareDatetime, Form()],
        scene: Annotated[UploadFile, File()],
        cover: Annotated[UploadFile, File()],
    ):
        scene_data, cover_data = await scene.read(MAX_SCENE + 1), await cover.read(MAX_COVER + 1)
        try:
            read_glb(scene_data)
        except BadScene as error:
            raise HTTPException(422, f"scene: {error}") from error
        if len(cover_data) > MAX_COVER or cover_data[:4] != b"RIFF" or cover_data[8:12] != b"WEBP":
            raise HTTPException(422, "cover: not a small WebP picture")
        store.hang(round_id, kind, visible_from, scene_data, cover_data)

    @app.post("/rounds/{round_id}/resend", status_code=204)
    def resend(round_id: UUID, wish: ResendRequest):
        store.ask_again(round_id, wish.what)

    @app.post("/rounds/{round_id}/voices", status_code=204)
    async def voices(
        round_id: UUID,
        role: Annotated[Spoken, Form()],
        visible_from: Annotated[AwareDatetime, Form()],
        caption: Annotated[str, Form(max_length=MAX_CAPTION)],
        recording: Annotated[UploadFile | None, File()] = None,
    ):
        try:
            json.loads(caption)
            data = await recording.read(MAX_VOICE + 1) if recording else None
            found = Upload(voice_type(data), data) if data is not None else None
        except (ValueError, BadUpload) as error:
            raise HTTPException(422, "caption or recording") from error
        store.keep_voice(round_id, role, visible_from, caption, found)

    return app
