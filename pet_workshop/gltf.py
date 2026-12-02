"""Check external glTF resources before launching Blender."""

import json
import struct
from pathlib import Path
from urllib.parse import unquote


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
