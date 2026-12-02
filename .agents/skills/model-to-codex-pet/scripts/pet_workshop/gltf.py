"""Check external glTF resources before launching Blender."""

import json
import re
import shutil
import struct
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote, unquote


def read_document(model):
    if model.suffix.lower() == ".gltf":
        with model.open(encoding="utf-8-sig") as stream:
            return json.load(stream)
    with model.open("rb") as stream:
        header = stream.read(20)
        if len(header) == 20:
            magic, version, length, size, chunk = struct.unpack("<4sIII4s", header)
            if (magic == b"glTF" and version == 2 and chunk == b"JSON"
                    and length == model.stat().st_size and 0 < size <= length - 20):
                return json.loads(stream.read(size))
    raise ValueError(f"{model.name}: expected a glTF 2 binary with a JSON chunk.")


@contextmanager
def default_pose_model(model, clip=None):
    """Isolate the default transforms, or a single explicitly selected source clip."""
    doc = read_document(model)
    clips = doc.pop("animations", [])
    if clip is not None:
        doc["animations"] = [clips[clip]]
    if not clips or (clip == 0 and len(clips) == 1):
        yield model
        return
    # The temporary asset can live on another volume. Resolve resources against the
    # original document, including escaped names and external resources in a GLB.
    for item in (*doc.get("buffers", []), *doc.get("images", [])):
        uri = item.get("uri")
        if uri and not uri.startswith("data:"):
            original = model.parent / unquote(uri.replace("\\", "/"))
            item["uri"] = quote(original.resolve().as_posix(), safe="/:")
    data = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    with tempfile.TemporaryDirectory(prefix="pet-rest-") as tmp:
        target = Path(tmp) / model.name
        if model.suffix.lower() == ".gltf":
            target.write_bytes(data)
        else:
            with model.open("rb") as src, target.open("wb") as dst:
                _, _, total, old_size, _ = struct.unpack("<4sIII4s", src.read(20))
                src.seek(20 + old_size)
                data += b" " * (-len(data) % 4)
                dst.write(struct.pack("<4sIII4s", b"glTF", 2, total-old_size+len(data),
                                      len(data), b"JSON"))
                dst.write(data)
                shutil.copyfileobj(src, dst)
        yield target


def clip_names(model):
    if model.suffix.lower() == ".blend":
        return []
    return [anim.get("name") or f"#{i+1}" for i, anim in enumerate(read_document(model).get("animations", []))]


def travel_clip(names, requested=None):
    if requested:
        if re.fullmatch(r"#[1-9][0-9]*", requested) and int(requested[1:]) <= len(names):
            return int(requested[1:]) - 1
        if names.count(requested) == 1:
            return names.index(requested)
        raise ValueError(f"Choose one exact, unique glTF clip name. Available: {', '.join(names) or '(none)'}.")
    for word in ("run", "running", "walk", "walking", "gallop", "trot", "fly", "flight", "flap", "swim"):
        matches = [i for i, name in enumerate(names) if word in
                   re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", name).lower())]
        if len(matches) == 1:
            return matches[0]
    if len(names) == 1:
        return 0
    return None


def check_resources(model):
    document = read_document(model)
    if not isinstance(document, dict):
        raise ValueError(f"{model.name}: expected a glTF JSON object.")
    missing = []
    for group in ("images", "buffers"):
        entries = document.get(group, [])
        if not isinstance(entries, list):
            raise ValueError(f"{model.name}: expected an array of {group}.")
        for index, item in enumerate(entries):
            field = f"{group}[{index}]"
            if not isinstance(item, dict):
                raise ValueError(f"{model.name}: expected an object at {field}.")
            if "uri" not in item:
                continue  # A buffer view or the GLB binary chunk supplies the data.
            uri = item["uri"]
            if not isinstance(uri, str) or not uri:
                raise ValueError(f"{model.name}: {field}.uri must be a nonempty string.")
            if uri.startswith("data:"):
                continue
            # Match the glTF importer's handling of URL escapes and directory separators.
            path = Path(unquote(uri.replace("\\", "/")))
            if not (model.parent / path).is_file():
                missing.append(f"  {field}: {path}")
    if missing:
        raise ValueError(f"{model.name}: missing external glTF resources\n" + "\n".join(missing))
