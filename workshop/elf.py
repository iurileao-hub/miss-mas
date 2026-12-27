"""The elf: a Claude agent that writes one file, looks at one picture, and can do nothing else.

Two locks, because one could be left open by mistake. The first is the list of tools: there is no shell and
no web to ask for. The second is a guard that looks at every call and refuses any path but those two.
"""

import asyncio
import json
import tempfile
from contextlib import aclosing
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, HookMatcher, ResultMessage, SystemMessage, query

from shared.contracts import Kind
from workshop.brief import Brief
from workshop.prompts import prompt
from workshop.studio import Report

MODEL, EFFORT = "claude-sonnet-5-6", "high"
TOOLS = ["Read", "Write", "Edit"]
MAY_TOUCH = {"Read": {"scene.js", "sheet.png"}, "Write": {"scene.js"}, "Edit": {"scene.js"}}
DOLLARS, SECONDS = 4.0, 20 * 60


class Armed(Exception):
    """The elf would start with something it must not have. Nothing runs that night."""


class Stopped(Exception):
    """The elf declined, or ran out of time or money. Whatever it left in the folder may still be good."""


class CutOff(Exception):
    """The line to Claude failed. It says nothing about the scene."""


RULES = prompt("elf.md")

RETOUCH = prompt("retouch.md")


async def _guard(call, _id, _context):
    """Runs before every tool call. Anything it does not recognize is refused."""
    try:
        folder = Path(call["cwd"]).resolve()
        asked = Path(call["tool_input"]["file_path"])
        path = (folder / asked).resolve()
        fine = path.parent == folder and path.name in MAY_TOUCH[call["tool_name"]]
    except Exception:
        fine = False
    if fine:
        return {}
    refusal = {
        "permissionDecision": "deny",
        "permissionDecisionReason": "The elf only has scene.js and sheet.png.",
    }
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse"} | refusal}


def options(folder: Path, gateway: str, home: str, dollars: float) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model=MODEL,
        effort=EFFORT,
        system_prompt=RULES,
        cwd=folder,
        tools=TOOLS,
        allowed_tools=TOOLS,
        permission_mode="dontAsk",
        hooks={"PreToolUse": [HookMatcher(hooks=[_guard])]},
        setting_sources=[],
        strict_mcp_config=True,
        max_budget_usd=dollars,
        env={
            "ANTHROPIC_BASE_URL": gateway,
            "ANTHROPIC_API_KEY": "the-connector-adds-it",
            "CLAUDE_CONFIG_DIR": home,
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        },
    )


def refuse_if_armed(chosen: ClaudeAgentOptions) -> None:
    """Called before a night starts, and again before each elf."""
    extras = [
        name
        for name in ("mcp_servers", "plugins", "skills", "agents", "add_dirs", "can_use_tool")
        if getattr(chosen, name)
    ]
    guards = [
        hook
        for matcher in (chosen.hooks or {}).get("PreToolUse", [])
        if matcher.matcher is None
        for hook in matcher.hooks
    ]
    if chosen.tools != ["Read", "Write", "Edit"] or chosen.allowed_tools != chosen.tools:
        raise Armed("the elf has a tool it must not have")
    if extras or chosen.setting_sources != [] or not chosen.strict_mcp_config:
        raise Armed(f"the elf would load something from outside: {', '.join(extras) or 'settings'}")
    if chosen.permission_mode != "dontAsk" or _guard not in guards:
        raise Armed("the elf has no guard")


def check() -> None:
    refuse_if_armed(options(Path("/nowhere"), "", "", 1))


def task(brief: Brief, report: Report | None = None) -> str:
    """What the elf is told. With a report, it is a retouch."""
    kind = (
        "hit: the guess was right, and the glass is golden" if brief.kind is Kind.HIT else "miss: clear glass"
    )
    told = brief.model_dump(mode="json", include={"clue_object", "guess", "truth", "tone", "scene", "avoid"})
    told |= {"kind": kind, "cast": [part.part for part in brief.cast]}
    text = json.dumps(told, ensure_ascii=False, indent=1)
    if report is None:
        return f"Build the scene and finish with one short sentence. The brief:\n{text}"
    found = {"must_fix": report.problems, "advice": report.advice, "measured": report.numbers}
    return f"{RETOUCH}\n\nThe inspector says:\n{json.dumps(found, indent=1)}\n\nThe brief was:\n{text}"


def work(folder: Path, told: str, gateway: str, dollars: float = DOLLARS, seconds: float = SECONDS) -> float:
    """Runs the elf in the folder. Returns what it cost, in dollars."""
    return asyncio.run(_work(folder, told, gateway, dollars, seconds))


async def _work(folder: Path, told: str, gateway: str, dollars: float, seconds: float) -> float:
    # Its own home, thrown away after: Claude Code keeps a diary there, and the diary would quote the story.
    with tempfile.TemporaryDirectory(prefix="elf-") as home:
        chosen = options(folder, gateway, home, dollars)
        refuse_if_armed(chosen)
        try:
            async with asyncio.timeout(seconds), aclosing(query(prompt=told, options=chosen)) as messages:
                async for message in messages:
                    if isinstance(message, SystemMessage) and message.subtype == "init":
                        has = message.data
                        if sorted(has.get("tools", ["?"])) != sorted(TOOLS) or has.get("mcp_servers"):
                            raise Armed(f"the elf woke up with {has.get('tools')}")
                    if isinstance(message, ResultMessage):
                        if message.api_error_status:
                            raise CutOff(f"the answer was {message.api_error_status}")
                        if message.is_error:
                            raise Stopped(message.stop_reason or message.subtype)
                        return message.total_cost_usd or 0.0
        except TimeoutError:
            raise Stopped("out of time") from None
    raise Stopped("no result")
