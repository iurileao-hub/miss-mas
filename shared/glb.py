"""Reads the outside of a glTF binary file, enough to refuse one that is not just an object.

Both sides use it: the workshop before delivering, the window before accepting.
"""

import json
import struct

from shared.contracts import MAX_SCENE

EXTENSIONS = {"KHR_materials_emissive_strength", "KHR_materials_unlit"}
JSON_CHUNK, BINARY_CHUNK = 0x4E4F534A, 0x004E4942


class BadScene(ValueError):
    pass


def read_glb(data: bytes) -> dict:
    """The JSON part of a scene that fits our limits and points to nothing outside itself."""
    if len(data) > MAX_SCENE:
        raise BadScene(f"{len(data)} bytes, the limit is {MAX_SCENE}")
    if len(data) < 20:
        raise BadScene("too short")
    magic, version, length = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2 or length != len(data):
        raise BadScene("not a glTF 2 binary file")

    chunks, at = [], 12
    while at < length:
        if at + 8 > length:
            raise BadScene("broken chunk")
        size, kind = struct.unpack_from("<II", data, at)
        if at + 8 + size > length:
            raise BadScene("broken chunk")
        chunks.append((kind, data[at + 8 : at + 8 + size]))
        at += 8 + size
    if [kind for kind, _ in chunks] not in ([JSON_CHUNK], [JSON_CHUNK, BINARY_CHUNK]):
        raise BadScene("unexpected chunks")

    try:
        scene = json.loads(chunks[0][1])
    except ValueError as error:
        raise BadScene("the JSON part does not parse") from error
    if not isinstance(scene, dict) or not isinstance(scene.get("asset"), dict):
        raise BadScene("the JSON part is not a glTF scene")
    for item in [*scene.get("buffers", []), *scene.get("images", [])]:
        if "uri" in item:
            raise BadScene("points to something outside the file")
    if unknown := set(scene.get("extensionsUsed", [])) - EXTENSIONS:
        raise BadScene(f"extension not on our list: {', '.join(sorted(unknown))}")
    return scene
