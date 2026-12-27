#!/usr/bin/env python3
"""Refuses to commit or push anything this repository must never hold.

Three checks: secrets (gitleaks), media outside sample/, and a private list of words kept outside
the repository. When something cannot be checked, the answer is no.

  check.py staged            what is about to be committed
  check.py message <file>    the commit message
  check.py push              every commit about to leave, read from git on stdin
"""

import subprocess
import sys
import unicodedata
from pathlib import Path

MEDIA = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".avif", ".svg",
    ".mp3", ".wav", ".ogg", ".oga", ".opus", ".m4a", ".mp4", ".webm", ".mov", ".glb",
}  # fmt: skip
FONTS = "window/web/vendor/"
# Where a photo says who took it, where and with what: EXIF in JPEG, WebP and PNG, and XMP.
HIDDEN = (b"Exif\0\0", b"EXIF", b"eXIf", b"ns.adobe.com/xap")
BOMS = {
    b"\xff\xfe\x00\x00": "utf-32",
    b"\x00\x00\xfe\xff": "utf-32",
    b"\xff\xfe": "utf-16",
    b"\xfe\xff": "utf-16",
}


def git(*args: str, stdin: bytes | None = None) -> bytes:
    done = subprocess.run(["git", *args], input=stdin, capture_output=True, check=False)
    if done.returncode:
        sys.exit(f"refused: git {args[0]} failed: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def plain(text: str) -> str:
    """No accents, no case, no invisible characters, one space between words."""
    letters = unicodedata.normalize("NFKD", text)
    seen = (c for c in letters if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return " ".join("".join(seen).casefold().split())


def tight(text: str) -> str:
    """Only letters and digits, as in a file name or an address."""
    return "".join(c for c in text if c.isalnum())


def decode(data: bytes) -> str:
    encoding = next((name for bom, name in BOMS.items() if data.startswith(bom)), "utf-8")
    return data.decode(encoding, "replace")


def private_words() -> list[str]:
    done = subprocess.run(["git", "config", "missmas.words"], capture_output=True, check=False)
    path = Path(done.stdout.decode().strip() or "/nowhere")
    lines = path.read_text("utf-8").splitlines() if path.is_file() else []
    words = [plain(line) for line in lines if line.strip() and not line.startswith("#")]
    if not words or not all(words):
        sys.exit(
            "refused: no private word list. Create one outside this repository, one word per line, and run\n"
            "  git config missmas.words /path/to/words.txt"
        )
    return words


def problems(name: str, data: bytes, words: list[str]) -> list[str]:
    found = []
    outside = not (name.startswith("sample/") or (name.startswith(FONTS) and name.endswith(".woff2")))
    if Path(name).suffix.lower() in MEDIA and outside:
        found.append(f"media outside sample/: {name}")
    elif b"\0" in data and outside and not any(data.startswith(bom) for bom in BOMS):
        found.append(f"binary file outside sample/: {name}")
    if name.startswith("sample/") and any(mark in data for mark in HIDDEN):
        found.append(f"a picture that carries more than the picture (place, author, camera): {name}")
    text = plain(name + "\n" + decode(data))
    close = tight(text)
    # The word itself is not printed: this output may end up in a log. Only a name with a space is also looked
    # for without it, because a short one would turn up inside ordinary sentences.
    hit = (i for i, word in enumerate(words, 1) if word in text or (" " in word and tight(word) in close))
    return found + [f"private word number {i} in {name}" for i in hit]


def names(output: bytes) -> list[str]:
    return [item.decode("utf-8", "replace") for item in output.split(b"\0") if item]


def finish(reasons: list[str], *gitleaks: str) -> None:
    if reasons:
        sys.exit("refused:\n" + "\n".join(f"  - {reason}" for reason in dict.fromkeys(reasons)))
    if (
        gitleaks
        and subprocess.run(["gitleaks", *gitleaks, "--redact", "--no-banner"], check=False).returncode
    ):
        sys.exit("refused: gitleaks failed or found something")


def staged() -> None:
    words, reasons = private_words(), []
    for name in names(git("diff", "--cached", "--name-only", "--diff-filter=d", "-z")):
        reasons += problems(name, git("show", f":0:{name}"), words)
    finish(reasons, "git", "--staged")


def message(path: str) -> None:
    finish(problems("the message", Path(path).read_bytes(), private_words()))


def push() -> None:
    """Looks at every file of every commit that leaves, not only at the last one."""
    words, reasons = private_words(), []
    for line in sys.stdin.read().splitlines():
        local_ref, new, remote_ref, old = line.split()
        reasons += problems(f"the name {remote_ref}", f"{local_ref}\n{remote_ref}".encode(), words)
        if set(new) == {"0"}:
            continue
        thing = new
        while git("cat-file", "-t", thing).strip() == b"tag":
            tag = git("cat-file", "tag", thing)
            reasons += problems(f"the tag {thing[:9]}", tag, words)
            thing = tag.split(maxsplit=2)[1].decode()
        # Only what this very destination already has is skipped. Other remotes may be private.
        known = (
            subprocess.run(["git", "cat-file", "-e", old], capture_output=True, check=False).returncode == 0
        )
        skip = [f"^{old}"] if known and set(old) != {"0"} else []
        for commit in git("rev-list", new, *skip).decode().split():
            about = git("log", "-1", "--format=%B%n%an%n%ae%n%cn%n%ce", commit)
            reasons += problems(f"the message of {commit[:9]}", about, words)
            listing = ("--root", "-r", "-m", "--no-commit-id", "--name-only", "--diff-filter=d", "-z")
            for name in names(git("diff-tree", *listing, commit)):
                reasons += problems(name, git("show", f"{commit}:{name}"), words)
    finish(reasons, "git")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["staged"]:
            staged()
        case ["message", path]:
            message(path)
        case ["push"]:
            push()
        case _:
            sys.exit(__doc__)
