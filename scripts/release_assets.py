"""Create the editable Bobbin kit and checksums beside the built wheel and pet."""

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import BadZipFile, ZipFile

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10, installed by the release extra.
    import tomli as tomllib

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pet_workshop.atlas import read_archive, write_member

MODEL_FILES = ("project.json", "bobbin.glb", "make_model.py", "CREDITS.txt", "LICENSE")


def verify_wheel(wheel, tags):
    with (ROOT / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)["project"]
    name, version = canonicalize_name(project["name"]), Version(project["version"])
    expected_tag = "v" + project["version"]
    for tag in tags:
        if tag != expected_tag:
            raise ValueError(f"Release tag {tag!r} conflicts with the project version ({expected_tag}).")
    dist, wheel_version, _, _ = parse_wheel_filename(wheel.name)
    if (dist, wheel_version) != (name, version):
        raise ValueError(f"Expected the {name} {version} wheel, got {wheel.name}.")
    with ZipFile(wheel) as archive:
        metadata = [
            item for item in archive.namelist()
            if item.count("/") == 1 and item.endswith(".dist-info/METADATA")
        ]
        if len(metadata) != 1:
            raise ValueError("The wheel must contain one distribution METADATA file.")
        info = BytesParser().parsebytes(archive.read(metadata[0]), headersonly=True)
    names, versions = info.get_all("Name", []), info.get_all("Version", [])
    if (len(names) != 1 or canonicalize_name(names[0]) != name
            or len(versions) != 1 or Version(versions[0]) != version):
        raise ValueError(f"The wheel METADATA must identify {name} {version}.")


def release_tags(requested):
    tags = [requested] if requested else []
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        tags.append(os.environ.get("GITHUB_REF_NAME", ""))
    elif (ROOT / ".git").exists():
        result = subprocess.run(
            ["git", "tag", "--points-at", "HEAD", "--list", "v[0-9]*"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        tags.extend(result.stdout.splitlines())
    return tags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--tag", help="Intended release tag in vMAJOR.MINOR.PATCH format.")
    args = parser.parse_args()
    wheel = args.wheel.resolve()
    if not wheel.is_file() or wheel.suffix != ".whl":
        parser.error("Pass the built workshop wheel.")
    try:
        verify_wheel(wheel, release_tags(args.tag))
    except (ValueError, BadZipFile, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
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
