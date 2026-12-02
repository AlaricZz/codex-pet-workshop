"""Read a portable project file. Asset paths are relative to that file."""

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

from .layout import ROWS

ROLES = {"head", "arm_l", "arm_r", "forearm_l", "forearm_r", "leg_l", "leg_r", "shin_l", "shin_r"}
FRONTS = {"-Y", "+Y", "-X", "+X"}
MODEL_TYPES = {".glb", ".gltf", ".blend"}


def default_pet_id(stem):
    name = unicodedata.normalize("NFKC", stem).casefold()
    folded = "".join(
        char for char in unicodedata.normalize("NFKD", name) if not unicodedata.combining(char)
    )
    slug = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")
    if slug and folded.isascii() and len(slug) <= 64:
        return slug
    # Keep IDs portable across filesystems and distinct when transliteration loses a name.
    suffix = hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]
    return f"{(slug[:51].rstrip('-') or 'pet')}-{suffix}"


def new_project(model, output, slug=None, name=None, front="-Y"):
    model = model.resolve()
    if not model.is_file() or model.suffix.lower() not in MODEL_TYPES:
        raise ValueError(f"Choose an existing .glb, .gltf or .blend model: {model}")
    if front not in FRONTS:
        raise ValueError("front must be -Y, +Y, -X or +X in Blender coordinates.")
    output = (output or model.with_name("project.json")).absolute()
    if output.suffix.lower() != ".json":
        raise ValueError("Choose a .json project path.")
    title = re.sub(r"[_-]+", " ", model.stem).strip()
    try:
        model_path = Path(os.path.relpath(model, output.parent)).as_posix()
    except ValueError:  # Windows drives may not share a relative path.
        model_path = model.as_posix()
    project = {
        "id": slug if slug is not None else default_pet_id(model.stem),
        "displayName": name if name is not None else title or "My Pet",
        "model": model_path,
        "front": front,
    }
    check_metadata(project)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        stream = output.open("x", encoding="utf-8")
    except FileExistsError:
        raise ValueError(
            f"{output} already exists. Use it as-is or choose another path with -o."
        ) from None
    try:
        with stream:
            json.dump(project, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except OSError:
        output.unlink(missing_ok=True)
        raise
    return output


def check_metadata(data):
    if not isinstance(data, dict):
        raise ValueError("Pet metadata must be a JSON object.")
    slug = data.get("id")
    if (
        not isinstance(slug, str)
        or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
        or len(slug) > 64
    ):
        raise ValueError("id must be a lowercase slug of up to 64 letters, digits and hyphens.")
    if not isinstance(data.get("displayName"), str) or not data["displayName"].strip():
        raise ValueError("displayName must be a non-empty string.")
    if not isinstance(data.get("description", ""), str):
        raise ValueError("description must be a string.")


def read_project(path):
    path = Path(path).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    check_metadata(data)
    known = {"id", "displayName", "description", "model", "front", "joints", "timeline", "credits"}
    extra = set(data) - known
    if extra:
        raise ValueError(f"Unknown project fields: {', '.join(sorted(extra))}")
    for key in ("model", "credits"):
        if key in data:
            value = data[key]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} must be a file path.")
            data[key] = str((path.parent / value).resolve())
    if "credits" in data and not Path(data["credits"]).is_file():
        raise ValueError(f"Credits file not found: {data['credits']}")
    front = data.get("front", "-Y")
    if not isinstance(front, str) or front not in FRONTS:
        raise ValueError("front must be -Y, +Y, -X or +X in Blender coordinates.")
    joints = data.get("joints", {})
    if (
        not isinstance(joints, dict)
        or set(joints) - ROLES
        or not all(isinstance(v, str) and v for v in joints.values())
    ):
        raise ValueError(
            f"joints must map supported roles to object names: {', '.join(sorted(ROLES))}"
        )
    if len(set(joints.values())) != len(joints):
        raise ValueError("Each joint role needs a different pivot object.")
    if "timeline" in data:
        tl = data["timeline"]
        if joints or not isinstance(tl, dict) or set(tl) != {key for key, _ in ROWS}:
            raise ValueError(
                "timeline must supply every atlas row and cannot be combined with joints."
            )
        for key, count in ROWS:
            values = tl[key]
            if (
                not isinstance(values, list)
                or len(values) != count
                or not all(type(v) is int for v in values)
            ):
                raise ValueError(f"timeline.{key} requires {count} integer Blender frame numbers.")
    return data


def manifest(data):
    return {
        "id": data["id"],
        "displayName": data["displayName"],
        "description": data.get("description", ""),
        "spriteVersionNumber": 2,
        "spritesheetPath": "spritesheet.webp",
    }
