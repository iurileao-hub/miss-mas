"""Turns a recording into words, through Deepgram. The parameters are fixed here and nowhere else."""

import re
from dataclasses import asdict, dataclass

import httpx

from workshop.connectors import patient

CLEAR = 0.6


class Unclear(Exception):
    """There is a recording, but nobody could say what is in it."""


@dataclass(frozen=True)
class Heard:
    text: str
    words: list[tuple[str, float]]
    """Each word as written in the text, and when it starts, in seconds."""
    end: float

    def to_dict(self) -> dict:
        return asdict(self)


def listen(
    client: httpx.Client, sound: bytes, mime: str, lang: str, names: tuple[str, ...], question: str
) -> Heard:
    hints = dict.fromkeys([*names, *re.findall(r"[^\W\d_]{4,}", question)])
    params = [("model", "nova-3"), ("language", lang), ("smart_format", "true"), ("utterances", "true")]
    params += [("mip_opt_out", "true"), *(("keyterm", hint) for hint in hints)]
    answer = patient(
        lambda: client.post("/v1/listen", params=params, content=sound, headers={"Content-Type": mime})
    ).raise_for_status().json()  # fmt: skip
    best = answer["results"]["channels"][0]["alternatives"][0]
    if not best["transcript"].strip() or best["confidence"] < CLEAR:
        raise Unclear
    words = [(w.get("punctuated_word", w["word"]), round(w["start"], 2)) for w in best["words"]]
    return Heard(best["transcript"], words, round(answer["metadata"]["duration"], 2))
