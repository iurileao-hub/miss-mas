"""The settings of one pair. The real file lives outside the repository."""

import tomllib
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, Field, StringConstraints

from shared.contracts import MAX_NAME, Strict


def _known_zone(name: str) -> str:
    ZoneInfo(name)
    return name


class Person(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,30}$")]
    name: Annotated[str, StringConstraints(min_length=1, max_length=MAX_NAME)]
    lang: Annotated[str, StringConstraints(pattern=r"^[a-z]{2}(-[A-Z]{2})?$")]


class Pair(Strict):
    timezone: Annotated[str, AfterValidator(_known_zone)]
    opening_day: date
    morning: time = time(7)
    names: Annotated[tuple[str, ...], Field(max_length=20)] = ()
    person: Annotated[list[Person], Field(min_length=2, max_length=2)]

    def _at_morning(self, day: date) -> datetime:
        return datetime.combine(day, self.morning, ZoneInfo(self.timezone))

    def next_morning(self, after: datetime) -> datetime:
        """When an ornament made at `after` appears on the tree."""
        today = after.astimezone(ZoneInfo(self.timezone)).date()
        first = self._at_morning(today)
        return first if first > after else self._at_morning(today + timedelta(days=1))

    def opening(self) -> datetime:
        """When the voices are released."""
        return self._at_morning(self.opening_day)

    def opening_on(self, day: date | None) -> "Pair":
        """The same pair, with the day they chose together, if they did."""
        return self.model_copy(update={"opening_day": day}) if day else self


def load_pair(path: Path) -> Pair:
    return Pair.model_validate(tomllib.loads(path.read_text("utf-8")))
