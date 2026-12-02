"""Read a portable project file. Asset paths are relative to that file."""

import json
import re
from pathlib import Path

from .layout import ROWS

ROLES = {"head", "arm_l", "arm_r", "forearm_l", "forearm_r", "leg_l", "leg_r", "shin_l", "shin_r"}
FRONTS = {"-Y", "+Y", "-X", "+X"}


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
