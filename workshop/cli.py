"""workshop: runs one night."""

import argparse
import logging
import os
import sys
from pathlib import Path

import httpx

from shared.pair import load_pair
from workshop.night import night
from workshop.window_client import Window


def main() -> None:
    argparse.ArgumentParser(prog="workshop", description=__doc__).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    os.umask(0o077)
    home = Path(os.environ.get("MISS_MAS_HOME", "data")).resolve()
    with httpx.Client(base_url=os.environ["MISS_MAS_HANDOFF"], timeout=60) as client:
        sys.exit(1 if night(Window(client), load_pair(home / "pair.toml"), home / "runs") else 0)


if __name__ == "__main__":
    main()
