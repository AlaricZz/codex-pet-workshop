"""Create the editable Bobbin kit and checksums beside the built wheel and pet."""

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pet_workshop.atlas import read_archive, write_member

MODEL_FILES = ("project.json", "bobbin.glb", "make_model.py", "CREDITS.txt", "LICENSE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    wheel = args.wheel.resolve()
    if not wheel.is_file() or wheel.suffix != ".whl":
        parser.error("Pass the built workshop wheel.")
    dest = wheel.parent
    pet = dest / "bobbin.zip"
    meta, _ = read_archive(pet)
    if meta["id"] != "bobbin":
        parser.error("Expected the original Bobbin pet in bobbin.zip.")
    kit = dest / "bobbin-model-kit.zip"
    source = ROOT / "examples" / "bobbin"
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        staged = Path(tmp) / kit.name
        with ZipFile(staged, "w") as archive:
            for name in MODEL_FILES:
                write_member(archive, "bobbin/" + name, (source / name).read_bytes())
        staged.replace(kit)
        sums = Path(tmp) / "SHA256SUMS.txt"
        sums.write_text("".join(
            hashlib.sha256(item.read_bytes()).hexdigest() + "  " + item.name + "\n"
            for item in sorted((pet, kit, wheel))
        ), encoding="ascii")
        sums.replace(dest / sums.name)


if __name__ == "__main__":
    main()
