"""What we ask of Claude, one text per role."""

from pathlib import Path


def prompt(name: str) -> str:
    return Path(__file__).with_name(name).read_text("utf-8")
