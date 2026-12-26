"""What Claude is asked in one question and one answer: reading a round, and the last look.

It has no tools here, so there is nothing for a story to take over.
"""

import base64
import json
from enum import StrEnum
from typing import Annotated, Literal

import anthropic
from pydantic import BaseModel, Field, ValidationError

from shared.contracts import Kind
from workshop.prompts import prompt

MODEL, EFFORT = "claude-opus-5-6", "medium"


class NoAnswer(Exception):
    """Claude declined, or never gave an answer in the shape we asked for."""


class Distance(StrEnum):
    HIT = "hit"
    NEAR = "near"
    MISS = "miss"


class Tone(StrEnum):
    PLAY = "play"
    TENDER = "tender"
    HURTS = "hurts"


class Part(BaseModel):
    part: Annotated[str, Field(pattern=r"^[a-z]+(_[a-z]+)?$", max_length=30)]
    said: list[str]


class Brief(BaseModel):
    clue_object: str
    guess: str
    truth: str
    distance: Distance
    tone: Tone
    scene: str
    avoid: list[str]
    cast: Annotated[list[Part], Field(max_length=6)]
    best_line: str

    @property
    def kind(self) -> Kind:
        if self.tone is Tone.HURTS:
            return Kind.CANDLE
        return Kind.HIT if self.distance is Distance.HIT else Kind.MISS


class Look(BaseModel):
    choice: Literal["first", "second", "neither"]
    why: str


READER = prompt("reader.md")

LAST_LOOK = prompt("last_look.md")


def read(client: anthropic.Anthropic, question: str, story: str, guess: str, photo: bytes | None) -> Brief:
    material = json.dumps({"question": question, "story": story, "guess": guess}, ensure_ascii=False)
    content: list = [_image(photo, "image/jpeg")] if photo else []
    return _ask(client, READER, [*content, {"type": "text", "text": material}], Brief)


def last_look(client: anthropic.Anthropic, sheets: dict[str, bytes], avoid: list[str]) -> str:
    """`sheets` maps "first" and "second" to their pictures. Returns one of those names, or "neither"."""
    content: list = [{"type": "text", "text": f"To avoid: {json.dumps(avoid, ensure_ascii=False)}"}]
    for name, sheet in sheets.items():
        content += [{"type": "text", "text": f"The {name} version:"}, _image(sheet, "image/png")]
    choice = _ask(client, LAST_LOOK, content, Look).choice
    return choice if choice in sheets else "neither"


def _image(data: bytes, kind: str) -> dict:
    source = {"type": "base64", "media_type": kind, "data": base64.standard_b64encode(data).decode()}
    return {"type": "image", "source": source}


def _ask[Shape: BaseModel](
    client: anthropic.Anthropic, system: str, content: list, shape: type[Shape]
) -> Shape:
    stopped = "no answer"
    for _ in range(2):
        try:
            answer = client.beta.messages.parse(
                model=MODEL,
                max_tokens=16_000,
                system=system,
                messages=[{"role": "user", "content": content}],
                output_config={"effort": EFFORT},
                output_format=shape,
                # If Claude declines by mistake, another model answers the same question in the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except ValidationError:
            stopped = "wrong shape"
            continue
        if answer.stop_reason == "end_turn" and answer.parsed_output is not None:
            return answer.parsed_output
        stopped = str(answer.stop_reason)
    raise NoAnswer(stopped)
