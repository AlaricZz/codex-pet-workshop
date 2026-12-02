"""Assemble a standalone Codex skill and optional compatibility downloads."""

import argparse
import hashlib
import os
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
SKILL = ROOT / ".agents/skills/model-to-codex-pet"
sys.path.insert(0, str(SKILL / "scripts"))

from pet_workshop.atlas import read_archive, write_member

# Only these public resources travel with the installable skill.
RUNTIME = (
    "__init__", "__main__", "articulation", "atlas", "audit", "biped", "cli", "config", "finishes",
    "gltf", "install", "layout", "motion", "profiles", "render_blender", "rig_geometry",
    "rig_names", "sampling",
)
EXAMPLE = ("bobbin.glb", "project.json", "CREDITS.txt", "LICENSE")
SKILL_FILES = (
    "SKILL.md", "LICENSE", "agents/openai.yaml", "scripts/pet.py", "scripts/make_bobbin.py",
    "scripts/requirements.txt", "references/setup.md", "references/models.md", "references/atlas.md",
    "references/acting.md", "assets/bobbin/author_motion.py",
    *("scripts/pet_workshop/" + name + ".py" for name in RUNTIME),
    *("assets/bobbin/" + name for name in EXAMPLE),
)


def project_info():
    with (ROOT / "pyproject.toml").open("rb") as stream:
        return tomllib.load(stream)["project"]


def release_tags(requested):
    tags = [requested] if requested else []
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        tags.append(os.environ.get("GITHUB_REF_NAME", ""))
    return tags


def check_tags(version, tags):
    for tag in tags:
        if tag != "v" + version:
            raise ValueError(f"Release tag {tag!r} conflicts with the project version (v{version}).")


def verify_wheel(wheel, tags):
    project = project_info()
    name, version = canonicalize_name(project["name"]), Version(project["version"])
    check_tags(project["version"], tags)
    dist, wheel_version, _, _ = parse_wheel_filename(wheel.name)
    if (dist, wheel_version) != (name, version):
        raise ValueError(f"Expected the {name} {version} wheel, got {wheel.name}.")
    with ZipFile(wheel) as archive:
        metadata = [item for item in archive.namelist()
                    if item.count("/") == 1 and item.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise ValueError("The wheel must contain one distribution METADATA file.")
        info = BytesParser().parsebytes(archive.read(metadata[0]), headersonly=True)
    names, versions = info.get_all("Name", []), info.get_all("Version", [])
    if (len(names) != 1 or canonicalize_name(names[0]) != name
            or len(versions) != 1 or Version(versions[0]) != version):
        raise ValueError(f"The wheel METADATA must identify {name} {version}.")


def write_skill(destination):
    with ZipFile(destination, "w") as archive:
        for name in SKILL_FILES:
            source = SKILL / name
            if source.resolve() != source:
                raise ValueError(f"Release resources must be regular files inside the skill: {name}")
            write_member(archive, f"{SKILL.name}/{name}", source.read_bytes())


def release(destination, *, wheel=None, bobbin=None):
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        stage = Path(tmp)
        skill = stage / (SKILL.name + ".zip")
        write_skill(skill)
        artifacts = [skill]
        if bobbin is not None:
            meta, sheet = read_archive(bobbin, strict=True)
            sheet.close()
            if meta["id"] != "bobbin":
                raise ValueError("Expected the original Bobbin example in bobbin.zip.")
            pet = stage / "bobbin.zip"
            pet.write_bytes(bobbin.read_bytes())
            artifacts.append(pet)
        if wheel is not None:
            # Existing release consumers can still download the wheel and editable example kit.
            legacy_kit = stage / "bobbin-model-kit.zip"
            with ZipFile(legacy_kit, "w") as archive:
                for name in EXAMPLE:
                    write_member(archive, "bobbin/" + name, (SKILL / "assets/bobbin" / name).read_bytes())
                write_member(archive, "bobbin/make_model.py", (SKILL / "scripts/make_bobbin.py").read_bytes())
            artifacts.extend((legacy_kit, wheel))
        sums = stage / "SHA256SUMS.txt"
        sums.write_text("".join(
            hashlib.sha256(item.read_bytes()).hexdigest() + "  " + item.name + "\n"
            for item in sorted(artifacts, key=lambda path: path.name)
        ), encoding="ascii")
        for item in artifacts:
            if item.parent == stage:
                item.replace(destination / item.name)
        sums.replace(destination / sums.name)
    return destination / skill.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path, nargs="?", help="Include a previously built compatibility wheel.")
    parser.add_argument("--out", type=Path, help="Destination directory (default: dist, or the wheel directory).")
    parser.add_argument("--bobbin", type=Path, help="Include this validated original Bobbin pet.")
    parser.add_argument("--tag", help="Intended release tag including the v prefix.")
    args = parser.parse_args()
    wheel = args.wheel.resolve() if args.wheel else None
    dest = (args.out or (wheel.parent if wheel else ROOT / "dist")).resolve()
    try:
        tags = release_tags(args.tag)
        check_tags(project_info()["version"], tags)
        if wheel:
            verify_wheel(wheel, tags)
            if wheel.parent != dest:
                raise ValueError("Put the compatibility wheel in the output directory.")
        bobbin = args.bobbin or (dest / "bobbin.zip" if wheel else None)
        print(release(dest, wheel=wheel, bobbin=bobbin))
    except (OSError, ValueError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
