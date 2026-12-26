"""What the page needs to play a voice: its words, when each one is said, and what lights up then."""

import re
import unicodedata

from workshop.brief import Brief

LEAD = 0.08
"""Seconds. A sound starts a little before the word that Deepgram reports."""


def caption(heard: dict, brief: Brief | None = None) -> dict:
    """`heard` is what the night kept for a voice, or only a text. The brief goes with the story."""
    if "words" not in heard:
        return {"text": heard["text"]}
    words, end = heard["words"], heard["end"]
    found = {"words": words, "end": end}
    if brief is None:
        return found
    cues = {
        (words[at][1], part.part) for part in brief.cast for said in part.said for at in _where(words, said)
    }
    found["cues"] = [list(cue) for cue in sorted(cues)]
    best = _where(words, brief.best_line)
    if best:
        first, after = best[0], best[0] + len(_plain(brief.best_line.split()))
        start = max(0, words[first][1] - LEAD)
        stop = words[after][1] - LEAD if after < len(words) else end
        found["best"] = [round(start, 2), round(stop, 2)]
    return found


def _plain(words: list[str]) -> list[str]:
    bare = (re.sub(r"[^\w]", "", unicodedata.normalize("NFC", word).lower()) for word in words)
    return [word for word in bare if word]


def _where(words: list, quote: str) -> list[int]:
    """Every place where the quote was really said. An invented word is nowhere, so it gets no time."""
    # One entry per word heard, even when nothing is left of it, so that places in the list stay true.
    heard = [(_plain([word]) or [""])[0] for word, _ in words]
    wanted = _plain(quote.split())
    size = len(wanted)
    return [at for at in range(len(heard) - size + 1) if size and heard[at : at + size] == wanted]
