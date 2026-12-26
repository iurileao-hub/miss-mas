"""One night: take the rounds that are ready and hang one ornament for each.

Every step leaves its result in runs/<round>/. A round that breaks does not stop the others: its
lease runs out, and the next night takes it again.
"""

import logging
from datetime import datetime
from pathlib import Path

from shared.contracts import Kind, Manifest, Role, now
from shared.glb import read_glb
from shared.pair import Pair
from workshop.photo_globe import photo_globe
from workshop.window_client import Window

log = logging.getLogger("workshop")


def night(window: Window, pair: Pair, runs: Path) -> int:
    """Returns how many rounds broke."""
    broken = 0
    rounds = window.lease()
    log.info("%d round(s) tonight", len(rounds))
    for manifest in rounds:
        try:
            make(window, pair, runs / str(manifest.round_id), manifest)
        except Exception:
            # The stories are private, and an error message can quote them: only the place is logged.
            broken += 1
            log.error("round %s broke", manifest.round_id, exc_info=log.isEnabledFor(logging.DEBUG))
    return broken


def make(window: Window, pair: Pair, folder: Path, manifest: Manifest) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(manifest.model_dump_json(indent=2), "utf-8")
    for role in manifest.files:
        (folder / role).write_bytes(window.file(manifest.round_id, role))

    # Until the elf exists, every ornament is the one that never fails.
    clue = folder / Role.CLUE
    scene, cover = photo_globe(clue.read_bytes() if clue.exists() else None)
    deliver(window, pair, folder, manifest, Kind.PHOTO, scene, cover, now())


def deliver(
    window: Window,
    pair: Pair,
    folder: Path,
    manifest: Manifest,
    kind: Kind,
    scene: bytes,
    cover: bytes,
    at: datetime,
) -> None:
    read_glb(scene)
    (folder / "scene.glb").write_bytes(scene)
    (folder / "cover.webp").write_bytes(cover)
    visible_from = pair.next_morning(at)
    window.deliver(manifest.round_id, kind, visible_from, scene, cover)
    log.info("round %s delivered as %s, visible from %s", manifest.round_id, kind, visible_from.isoformat())
