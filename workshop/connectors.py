"""The workshop's only ways out: three connectors. Each adds its own key, which this Sprite never sees."""

import json
import subprocess
import time
from collections.abc import Callable

import httpx

NEEDED = {"anthropic", "box", "deepgram"}
SPRITE_ENV = "/.sprite/bin/sprite-env"


def gateways() -> dict[str, str]:
    """The address of each connector this Sprite may use, by provider."""
    listed = subprocess.run(  # noqa: S603
        [SPRITE_ENV, "connectors", "list"],
        capture_output=True, text=True, check=True, timeout=30,
    )  # fmt: skip
    found = {
        c["provider"]: c["gateway_base_url"].rstrip("/") for c in json.loads(listed.stdout)["connections"]
    }
    if missing := NEEDED - found.keys():
        raise RuntimeError(f"no connector for {', '.join(sorted(missing))}")
    return found


def patient(ask: Callable[[], httpx.Response], waits: tuple[float, ...] = (5, 10, 20, 30)) -> httpx.Response:
    """Asks again while the other side is waking up. Box signs in again after an hour without use."""
    for wait in (*waits, None):
        try:
            answer = ask()
            if answer.status_code < 500 and answer.status_code != 429:
                return answer
        except httpx.TransportError:
            if wait is None:
                raise
        if wait is not None:
            time.sleep(wait)
    return answer
