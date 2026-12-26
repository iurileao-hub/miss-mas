"""Writes a small glTF binary file by hand: a few meshes, plain colors, one picture."""

import json
import struct
from dataclasses import dataclass

Vec = tuple[float, float, float]


@dataclass
class Mesh:
    name: str
    points: list[Vec]
    normals: list[Vec]
    faces: list[tuple[int, int, int]]
    color: Vec = (1.0, 1.0, 1.0)
    roughness: float = 0.9
    uv: list[tuple[float, float]] | None = None
    """With `uv`, the mesh wears the picture."""


def write_glb(meshes: list[Mesh], parents: dict[str, list[str]], picture: bytes) -> bytes:
    """`parents` maps each top-level name to the meshes that belong to it."""
    blob, views, accessors = bytearray(), [], []

    def view(data: bytes, target: int | None) -> int:
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append(
            {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
            | ({"target": target} if target else {})
        )
        blob.extend(data)
        return len(views) - 1

    def accessor(rows: list[tuple], letter: str, kind: str, target: int, bounds: bool = False) -> int:
        flat = [value for row in rows for value in row]
        component = {"f": 5126, "H": 5123}[letter]
        item = {
            "bufferView": view(struct.pack(f"<{len(flat)}{letter}", *flat), target),
            "componentType": component,
            "count": len(flat) if kind == "SCALAR" else len(rows),
            "type": kind,
        }
        if bounds:
            # Measured on the numbers as stored, because 32 bits round them.
            stored = [struct.unpack("<3f", struct.pack("<3f", *row)) for row in rows]
            axes = list(zip(*stored, strict=True))
            item |= {"min": [min(axis) for axis in axes], "max": [max(axis) for axis in axes]}
        accessors.append(item)
        return len(accessors) - 1

    gl_meshes, materials = [], []
    for mesh in meshes:
        attributes = {
            "POSITION": accessor(mesh.points, "f", "VEC3", 34962, bounds=True),
            "NORMAL": accessor(mesh.normals, "f", "VEC3", 34962),
        }
        surface = {
            "baseColorFactor": [*mesh.color, 1.0],
            "metallicFactor": 0.0,
            "roughnessFactor": mesh.roughness,
        }
        if mesh.uv:
            attributes["TEXCOORD_0"] = accessor(mesh.uv, "f", "VEC2", 34962)
            surface["baseColorTexture"] = {"index": 0}
        materials.append({"pbrMetallicRoughness": surface})
        gl_meshes.append({
            "primitives": [{
                "attributes": attributes,
                "indices": accessor(mesh.faces, "H", "SCALAR", 34963),
                "material": len(materials) - 1,
            }]
        })  # fmt: skip

    order = [mesh.name for mesh in meshes]
    nodes = [{"name": mesh.name, "mesh": i} for i, mesh in enumerate(meshes)]
    top = [
        {"name": name, "children": [order.index(child) for child in children]}
        for name, children in parents.items()
    ]
    scene = {
        "asset": {"version": "2.0", "generator": "miss-mas"},
        "scene": 0,
        "scenes": [{"nodes": [len(nodes) + i for i in range(len(top))]}],
        "nodes": nodes + top,
        "meshes": gl_meshes,
        "materials": materials,
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": view(picture, None), "mimeType": "image/jpeg"}],
        "bufferViews": views,
        "accessors": accessors,
    }
    blob.extend(b"\0" * (-len(blob) % 4))
    scene["buffers"] = [{"byteLength": len(blob)}]
    text = json.dumps(scene, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = (
        struct.pack("<II", len(text), 0x4E4F534A)
        + text
        + struct.pack("<II", len(blob), 0x004E4942)
        + bytes(blob)
    )
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body
