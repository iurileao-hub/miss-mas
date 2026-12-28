"""What the two Sprites say to each other. docs/contracts.md is the source of truth."""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict

UtcTime = Annotated[AwareDatetime, AfterValidator(lambda moment: moment.astimezone(UTC))]

MAX_NAME = 40
MAX_QUESTION = 140
MAX_TEXT = 2_000
MAX_PHOTO = 5_000_000
MAX_VOICE = 10_000_000
MAX_SCENE = 1_000_000
MAX_COVER = 300_000
MAX_CAPTION = 100_000
ROUNDS_PER_DAY = 5
ROUNDS_PER_NIGHT = 3
LEASE_HOURS = 2


def now() -> datetime:
    return datetime.now(UTC)


class State(StrEnum):
    OPEN = "open"
    READY = "ready"
    MAKING = "making"
    RESEND = "resend"
    HUNG = "hung"


class Role(StrEnum):
    CLUE = "clue"
    STORY = "story"
    GUESS = "guess"


class Spoken(StrEnum):
    """The two roles that can be a recording."""

    STORY = "story"
    GUESS = "guess"


class Kind(StrEnum):
    MISS = "miss"
    HIT = "hit"
    CANDLE = "candle"
    PHOTO = "photo"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Manifest(Strict):
    """One round, as the window hands it to the workshop. The files are fetched one by one."""

    round_id: UUID
    attempts: int
    question: str
    storyteller_lang: str
    guesser_lang: str
    files: dict[Role, str]
    """Role to media type. A written story or guess is `text/plain`."""


class Lease(Strict):
    rounds: list[Manifest]


class Opening(Strict):
    day: date | None
    """The day the pair chose for the voices. None while they have not both said yes."""


class ResendRequest(Strict):
    what: Spoken
