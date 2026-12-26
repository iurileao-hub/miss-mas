"""Keeps a copy of each finished round in the pair's Box folder, after the ornament was delivered."""

import json
import mimetypes
from pathlib import Path

import httpx

from workshop.connectors import patient

ROOT, NAME = "0", "Miss-mas"


def keep(client: httpx.Client, folder_name: str, files: dict[str, Path]) -> None:
    """Sending the same round twice changes nothing."""
    home = _folder(client, _folder(client, ROOT, NAME), folder_name)
    for name, path in files.items():
        attributes = json.dumps({"name": name, "parent": {"id": home}})
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        # Box wants the attributes before the file.
        parts = [
            ("attributes", (None, attributes, "application/json")),
            ("file", (name, path.read_bytes(), kind)),
        ]
        answer = patient(lambda parts=parts: client.post("/upload/files/content", files=parts))
        if answer.status_code != 409:  # It is already there.
            answer.raise_for_status()


def _folder(client: httpx.Client, parent: str, name: str) -> str:
    answer = patient(lambda: client.post("/2.0/folders", json={"name": name, "parent": {"id": parent}}))
    if answer.status_code == 409:
        found = answer.json()["context_info"]["conflicts"]
        return (found[0] if isinstance(found, list) else found)["id"]
    return answer.raise_for_status().json()["id"]
