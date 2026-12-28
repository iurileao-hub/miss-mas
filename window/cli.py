"""window http | window handoff | window init | window links rotate <person>"""

import argparse
import os
from pathlib import Path

from shared.pair import load_pair
from window.store import Store

SAMPLE = Path(__file__).parent.parent / "sample"


def main() -> None:
    parser = argparse.ArgumentParser(prog="window")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("http", help="serve the tree on 8080")
    commands.add_parser("handoff", help="serve the workshop on 9090")
    commands.add_parser("init", help="read pair.toml, and give a link to whoever has none")
    links = commands.add_parser("links").add_subparsers(dest="action", required=True)
    links.add_parser("rotate", help="replace a private link").add_argument("person")
    args = parser.parse_args()

    home = Path(os.environ.get("MISS_MAS_HOME", "data")).resolve()
    store = Store(home)
    match args.command:
        case "http" | "handoff":
            serve(args.command, store, home)
        case "init":
            pair = load_pair(home / "pair.toml")
            store.set_pair(pair)
            for person in pair.person:
                if not store.has_link(person.id):
                    print(f"{person.id} /t/{store.new_link(person.id)}")
        case "links":
            print(f"{args.person} /t/{store.new_link(args.person)}")


def serve(which: str, store: Store, home: Path) -> None:
    import uvicorn

    from window import handoff, http

    pair = load_pair(home / "pair.toml")
    if which == "http":
        app, port = http.create_app(store, pair, SAMPLE), 8080
    else:
        app, port = handoff.create_app(store, pair), 9090
    # No access log: a private link is part of the address, and would end up in it.
    uvicorn.run(app, host="0.0.0.0", port=port, access_log=False, server_header=False)  # noqa: S104


if __name__ == "__main__":
    main()
