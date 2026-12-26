"""workshop: runs one night."""

import argparse
import logging
import os
import sys
from pathlib import Path

import anthropic
import httpx

from shared.pair import load_pair
from workshop.connectors import gateways
from workshop.night import Outside, night
from workshop.window_client import Window


def outside() -> Outside:
    at = gateways()
    return Outside(
        claude=anthropic.Anthropic(base_url=at["anthropic"], api_key="the-connector-adds-it", max_retries=5),
        claude_gateway=at["anthropic"],
        deepgram=httpx.Client(base_url=at["deepgram"], timeout=180),
        box=httpx.Client(base_url=at["box"], timeout=120),
    )


def main() -> None:
    argparse.ArgumentParser(prog="workshop", description=__doc__).parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s", stream=sys.stdout)
    logging.getLogger("workshop").setLevel(logging.INFO)
    os.umask(0o077)
    home = Path(os.environ.get("MISS_MAS_HOME", "data")).resolve()
    with httpx.Client(base_url=os.environ["MISS_MAS_HANDOFF"], timeout=60) as client:
        broken = night(Window(client), load_pair(home / "pair.toml"), home / "runs", outside())
    sys.exit(1 if broken else 0)


if __name__ == "__main__":
    main()
