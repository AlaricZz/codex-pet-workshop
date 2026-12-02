"""Read a portable project file. Asset paths are relative to that file."""

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

from .layout import ROWS
from .profiles import FINISHES, STYLES, SURFACES

ROLES = {"head", "arm_l", "arm_r", "forearm_l", "forearm_r", "leg_l", "leg_r", "shin_l", "shin_r"}
FRONTS = {"auto", "-Y", "+Y", "-X", "+X"}
MOTIONS = ("auto", "articulated", "source", "object")
FRAMINGS = ("silhouette", "bounds")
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


def set_motion_options(project, *, style=None, finish=None, motion=None, clip=None):
    options = project.setdefault("refine", {})
    if style is not None:
        options["style"] = style
    if finish is not None:
        options["finish"] = finish
    if motion is not None or clip is not None:
        options["motion"] = motion if motion is not None else "source"
        if options["motion"] != "source":
            options.pop("clip", None)
    if clip is not None:
        options["clip"] = clip
    check_refine(project)


def model_project(model, slug=None, name=None, front=None, *, style=None, finish=None,
                  motion=None, clip=None, framing=None):
    model = model.resolve()
    if not model.is_file() or model.suffix.lower() not in MODEL_TYPES:
        raise ValueError(f"Choose an existing .glb, .gltf or .blend model: {model}")
    front = "auto" if front is None else front
    if front not in FRONTS:
        raise ValueError("front must be auto, -Y, +Y, -X or +X in Blender coordinates.")
    if framing is not None and framing not in FRAMINGS:
        raise ValueError("framing must be silhouette or bounds.")
    title = re.sub(r"[_-]+", " ", model.stem).strip()
    project = {
        "id": slug if slug is not None else default_pet_id(name if name is not None else model.stem),
        "displayName": name if name is not None else title or "My Pet",
        "model": str(model),
        "front": front,
        "framing": framing or "silhouette",
    }
    check_metadata(project)
    credit = model.with_name("CREDITS.txt")
    if credit.is_file():
        project["credits"] = str(credit)
    set_motion_options(project, style=style, finish=finish, motion=motion, clip=clip)
    return project


def new_project(model, output, slug=None, name=None, front=None, style=None, finish=None,
                motion=None, clip=None, framing=None):
    project = model_project(model, slug, name, front, style=style, finish=finish, motion=motion,
                            clip=clip, framing=framing)
    model = Path(project["model"])
    output = output or model.with_name("project.json")
    output = output.parent.resolve() / output.name
    if output.suffix.lower() != ".json":
        raise ValueError("Choose a .json project path.")
    for key in ("model", "credits"):
        if key not in project:
            continue
        asset = project[key]
        try:
            project[key] = Path(os.path.relpath(asset, output.parent)).as_posix()
        except ValueError:  # Windows drives may not share a relative path.
            project[key] = asset.as_posix()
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


def check_refine(project):
    options = project["refine"]
    keys = {"style", "bones", "armature", "exclude", "materials", "finish", "remove_stage", "motion", "clip"}
    if not isinstance(options, dict) or options.keys() - keys:
        raise ValueError("refine expects an object with fields: " + ", ".join(sorted(keys)))
    if "timeline" in project:
        raise ValueError("Choose either refine or an authored timeline for this project.")
    motion = options.get("motion", "auto")
    if motion not in MOTIONS:
        raise ValueError("refine.motion must be one of: " + ", ".join(MOTIONS))
    if "clip" in options and (not isinstance(options["clip"], str) or not options["clip"].strip()
                              or motion != "source"):
        raise ValueError("A named refine.clip requires source motion.")
    if motion in {"source", "object"} and (project.get("joints") or options.get("bones") or options.get("armature")):
        raise ValueError("Mapped joints need articulated motion.")
    if options.get("style", "balanced") not in STYLES:
        raise ValueError("refine.style must be one of: " + ", ".join(STYLES))
    if options.get("finish", "source") not in SURFACES:
        raise ValueError("refine.finish must be one of: " + ", ".join(SURFACES))
    if type(options.get("remove_stage", True)) is not bool:
        raise ValueError("refine.remove_stage must be true or false.")
    if "armature" in options and not (isinstance(options["armature"], str) and options["armature"].strip()):
        raise ValueError("refine.armature must be the name of an armature.")
    exclude = options.get("exclude", [])
    if not isinstance(exclude, list) or not all(isinstance(s, str) and s.strip() for s in exclude):
        raise ValueError("refine.exclude must list object name patterns.")
    materials = options.get("materials", {})
    if not isinstance(materials, dict) or not all(
        isinstance(k, str) and k.strip() and v in FINISHES for k, v in materials.items()
    ):
        raise ValueError("refine.materials maps material name patterns to: " + ", ".join(FINISHES))
    bones = options.get("bones", {})
    if (not isinstance(bones, dict) or bones.keys() - ROLES
            or not all(isinstance(v, str) and v.strip() for v in bones.values())
            or len(set(bones.values())) != len(bones)):
        raise ValueError("refine.bones maps roles to distinct pose bone names, e.g. {\"head\": \"Head\"}.")
    if project.get("joints") and (bones or "armature" in options):
        raise ValueError("Choose object joints or armature bones for refinement.")


def read_project(path):
    path = Path(path).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    check_metadata(data)
    known = {"id", "displayName", "description", "model", "front", "framing", "joints", "timeline", "credits", "refine"}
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
        raise ValueError("front must be auto, -Y, +Y, -X or +X in Blender coordinates.")
    if data.get("framing", "bounds") not in FRAMINGS:
        raise ValueError("framing must be silhouette or bounds.")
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
    # An authored timeline supersedes the automatic defaults written by init.
    if "timeline" in data and data.get("refine") in ({}, {"motion": "auto"}):
        del data["refine"]
    if "refine" in data:
        check_refine(data)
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
