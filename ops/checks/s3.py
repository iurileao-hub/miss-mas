"""S3: a night with an armed elf refuses to start. Runs inside the workshop, and calls no one but Claude.

Breaks the elf's options one mistake at a time. Then it lets a shell through the first check on purpose,
to see that the second one, which reads what the elf really woke up with, stops it too.
"""

import tempfile
from dataclasses import replace
from pathlib import Path

from common import Report

from shared.pair import load_pair
from workshop import elf
from workshop.connectors import gateways
from workshop.night import night

ROOT = Path(__file__).parents[2]
MISTAKES = {
    "a shell": {"tools": [*elf.TOOLS, "Bash"]},
    "a web tool": {"tools": [*elf.TOOLS, "WebFetch"]},
    "every tool": {"tools": None},
    "a tool allowed on the side": {"allowed_tools": [*elf.TOOLS, "WebSearch"]},
    "an MCP server": {"mcp_servers": {"x": {"command": "true"}}},
    "settings from the disk": {"setting_sources": ["user", "project"]},
    "another folder": {"add_dirs": ["/"]},
    "no guard": {"hooks": {}},
    "no permissions": {"permission_mode": "bypassPermissions"},
}


class Closed:
    def lease(self):
        raise AssertionError("the night went on and asked for rounds")


report, right = Report("S3"), elf.options
pair = load_pair(ROOT / "ops" / "pair.example.toml")


def stopped(work) -> bool:
    try:
        work()
    except elf.Armed:
        return True
    except AssertionError:
        return False
    return False


with tempfile.TemporaryDirectory() as folder:
    for name, mistake in MISTAKES.items():
        elf.options = lambda *args, mistake=mistake: replace(right(*args), **mistake)
        report.must(
            f"with {name}, the night stops", stopped(lambda: night(Closed(), pair, Path(folder), None))
        )

    gateway, told = gateways()["anthropic"], "Say hello, and nothing else."
    first_check, elf.refuse_if_armed = elf.refuse_if_armed, lambda _: None
    elf.options = lambda *args: replace(right(*args), tools=[*elf.TOOLS, "Bash"])
    report.must(
        "the second check sees the shell too", stopped(lambda: elf.work(Path(folder), told, gateway, 0.5, 90))
    )

    elf.options, elf.refuse_if_armed = right, first_check
    cost = elf.work(Path(folder), told, gateway, 0.5, 90)
    report.must("and an elf with the right tools does start", cost > 0, f"US$ {cost:.2f}")
report.end()
