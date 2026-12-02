"""Command-line interface for the model and pre-rendered frame workflows."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import BadZipFile

from .atlas import make_preview, package, read_archive, write_proof
from .config import FRONTS, MODEL_TYPES, new_project, read_project
from .gltf import check_resources
from .layout import frame_groups


def find_blender(explicit):
    configured = explicit or os.environ.get("BLENDER_BIN")
    if configured:
        exe = shutil.which(configured)
        if exe:
            return exe
        raise ValueError(f"Blender executable not found: {configured}")
    exe = shutil.which("blender")
    if exe:
        return exe
    candidates = [Path("/Applications/Blender.app/Contents/MacOS/Blender")]
    if os.name == "nt":
        folder = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
        candidates.extend(sorted(folder.glob("Blender */blender.exe"), reverse=True))
    for path in candidates:
        if path.is_file():
            return str(path)
    raise ValueError("Install Blender or pass --blender PATH (or set BLENDER_BIN).")


def render(data, args, target):
    if not data.get("model"):
        raise ValueError(f"{args.command} needs a model path in the project file.")
    model = Path(data["model"])
    if not model.is_file() or model.suffix.lower() not in MODEL_TYPES:
        raise ValueError(f"Expected a readable .glb, .gltf or .blend: {model}")
    if "timeline" in data and model.suffix.lower() != ".blend":
        raise ValueError("The timeline workflow requires a .blend scene.")
    if not 1 <= args.scale <= 4 or args.samples < 1 or args.threads < 1:
        raise ValueError("Choose scale 1–4 and positive sample and thread counts.")
    if model.suffix.lower() != ".blend":
        check_resources(model)
    renderer = Path(__file__).with_name("render_blender.py")
    with tempfile.TemporaryDirectory(prefix="pet-workshop-") as tmp:
        job = Path(tmp) / "job.json"
        directory = Path(tmp) / "frames"
        job.write_text(
            json.dumps(
                dict(
                    project=data,
                    frames=str(directory),
                    scale=args.scale,
                    samples=args.samples,
                    threads=args.threads,
                    proof=args.command == "proof",
                )
            ),
            encoding="utf-8",
        )
        command = [
            find_blender(args.blender),
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            "--python",
            str(renderer),
            "--",
            str(job),
        ]
        subprocess.run(command, check=True)
        groups = frame_groups(data.get("timeline"), proof=args.command == "proof")
        if args.command == "proof":
            write_proof(directory, target, groups=groups)
        else:
            package(data, directory, target, groups=groups)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pet-workshop", description="Build a v2 Codex desktop pet."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser("init", help="Create a project from your GLB, glTF or Blender model.")
    cmd.add_argument("model", type=Path)
    cmd.add_argument("-o", "--output", type=Path, help="Default: project.json beside your model.")
    cmd.add_argument("--id", help="Lowercase pet ID, e.g. cable-bot.")
    cmd.add_argument("--name", help="Display name (defaults to the model filename stem).")
    cmd.add_argument(
        "--front", default="-Y", choices=sorted(FRONTS),
        help="Facing direction after import into Blender, e.g. --front=-X.",
    )
    for name, help_text in (
        ("build", "Render a model and package a pet."),
        ("proof", "Render four labeled poses into a PNG before building the full pet."),
        ("pack", "Package pre-rendered RGBA PNG frames."),
    ):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("project", type=Path)
        output_help = (
            "PNG (default: dist/PET-ID-proof.png)" if name == "proof"
            else "ZIP (default: dist/PET-ID.zip)"
        )
        cmd.add_argument("-o", "--output", type=Path, help=output_help)
        if name in {"build", "proof"}:
            cmd.add_argument("--blender", help="Path to the Blender executable.")
            cmd.add_argument(
                "--scale",
                type=int,
                default=1 if name == "proof" else 2,
                help="Render resolution multiplier, 1–4 (default: %(default)s).",
            )
            cmd.add_argument(
                "--samples", type=int, default=4 if name == "proof" else 12,
                help="Cycles samples per pixel (default: %(default)s).",
            )
            cmd.add_argument(
                "--threads", type=int, default=4, help="CPU render threads (default: 4)."
            )
        else:
            cmd.add_argument("frames", type=Path)
    cmd = commands.add_parser(
        "validate", help="Check the manifest, dimensions and all 88 atlas cells."
    )
    cmd.add_argument("archive", type=Path)
    cmd = commands.add_parser("preview", help="Play every atlas row in a single looping GIF.")
    cmd.add_argument("archive", type=Path)
    cmd.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            target = new_project(args.model, args.output, args.id, args.name, args.front)
            print(target.resolve())
        elif args.command == "validate":
            warnings = []
            meta, _ = read_archive(args.archive, visibility_warnings=warnings)
            for warning in warnings:
                print(f"Visibility warning: {warning}", file=sys.stderr)
            print(f"OK: {meta['displayName']} — v2, all 73 required frames present.")
        elif args.command == "preview":
            if (
                args.output.suffix.lower() != ".gif"
                or args.archive.resolve() == args.output.resolve()
            ):
                raise ValueError("Choose a .gif output path different from the input archive.")
            make_preview(args.archive, args.output)
            print(args.output.resolve())
        else:
            project = read_project(args.project)
            proof = args.command == "proof"
            suffix = ".png" if proof else ".zip"
            filename = project["id"] + ("-proof.png" if proof else ".zip")
            target = args.output or Path("dist") / filename
            inputs = [
                args.project,
                *(Path(project[k]) for k in ("model", "credits") if k in project),
            ]
            if target.suffix.lower() != suffix or any(
                target.resolve() == p.resolve() for p in inputs
            ):
                raise ValueError(f"Choose a {suffix} output path different from all project inputs.")
            if args.command in {"build", "proof"}:
                render(project, args, target)
            else:
                package(project, args.frames, target)
            print(target.resolve())
        return 0
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as error:
        print(f"pet-workshop: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
