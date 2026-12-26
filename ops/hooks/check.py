#!/usr/bin/env python3
"""Refuses a commit that carries something this repository must never hold.

Three checks: secrets (gitleaks), media outside sample/, and a private list of words kept
outside the repository. If the list is not configured, every commit is refused.
"""

import subprocess
import sys
import unicodedata
from pathlib import Path

MEDIA = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".avif", ".svg",
    ".mp3", ".wav", ".ogg", ".oga", ".opus", ".m4a", ".mp4", ".webm", ".mov", ".glb",
}


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, check=False)
    return done.stdout.decode("utf-8", "replace").strip()


def plain(text: str) -> str:
    letters = unicodedata.normalize("NFKD", text)
    return "".join(c for c in letters if not unicodedata.combining(c)).casefold()


def private_words() -> list[str]:
    path = git("config", "missmas.words")
    if not path or not Path(path).is_file():
        sys.exit(
            "commit refused: no private word list. Create one outside this repository and run\n"
            "  git config missmas.words /path/to/words.txt"
        )
    lines = (line.strip() for line in Path(path).read_text("utf-8").splitlines())
    return [plain(line) for line in lines if line and not line.startswith("#")]


def refuse(reasons: list[str]) -> None:
    if reasons:
        sys.exit("commit refused:\n" + "\n".join(f"  - {r}" for r in reasons))


def check_message(path: str) -> None:
    text = plain(Path(path).read_text("utf-8"))
    refuse([f"private word number {i} in the message"
            for i, word in enumerate(private_words(), 1) if word in text])


def check_staged() -> None:
    words = private_words()
    files = [f for f in git("diff", "--cached", "--name-only", "--diff-filter=d", "-z").split("\0") if f]
    reasons = []
    for name in files:
        if Path(name).suffix.lower() in MEDIA and not name.startswith("sample/"):
            reasons.append(f"media outside sample/: {name}")
        text = plain(name + "\n" + git("show", f":{name}"))
        # The word itself is not printed: this output may end up in a log.
        reasons += [f"private word number {i} in {name}" for i, word in enumerate(words, 1) if word in text]
    refuse(reasons)

    leaks = subprocess.run(["gitleaks", "git", "--staged", "--redact", "--no-banner", "-v"], check=False)
    if leaks.returncode:
        sys.exit("commit refused: gitleaks failed or found something")


if __name__ == "__main__":
    check_message(sys.argv[1]) if len(sys.argv) > 1 else check_staged()
