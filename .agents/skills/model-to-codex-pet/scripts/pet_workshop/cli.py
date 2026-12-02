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

from .atlas import make_gaze_sheet, make_preview, package, read_archive, write_proof
from .audit import audit_archive
from .config import (
    FRAMINGS, FRONTS, MODEL_TYPES, MOTIONS, check_metadata, model_project, new_project, read_project,
    set_motion_options,
)
from .gltf import check_resources
from .install import install_pet
from .layout import frame_groups, proof_poses
from .profiles import STYLES, SURFACES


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
    proof = args.command == "proof"
    refined = "refine" in data
    default_scale, default_samples = (2, 6) if proof else (3, 16)
    if not refined:
        default_scale, default_samples = (1, 4) if proof else (2, 12)
    scale = default_scale if args.scale is None else args.scale
    samples = default_samples if args.samples is None else args.samples
    if not 1 <= scale <= 4 or samples < 1 or not 1 <= args.threads <= 1024:
        raise ValueError("Choose scale 1–4, a positive sample count and 1–1024 Blender threads.")
    if model.suffix.lower() != ".blend":
        check_resources(model)
    renderer = Path(__file__).with_name("render_blender.py")
    with tempfile.TemporaryDirectory(prefix="pet-workshop-") as tmp:
        job = Path(tmp) / "job.json"
        report_path = Path(tmp) / "motion.json"
        directory = Path(tmp) / "frames"
        job.write_text(
            json.dumps(
                dict(
                    project=data,
                    frames=str(directory),
                    scale=scale,
                    samples=samples,
                    threads=args.threads,
                    proof=proof,
                    inspect=args.command == "inspect",
                    report=str(report_path),
                )
            ),
            encoding="utf-8",
        )
        command = [
            find_blender(args.blender),
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--threads",
            str(args.threads),
            "--python-exit-code",
            "1",
            "--python",
            str(renderer),
            "--",
            str(job),
        ]
        if args.command == "inspect":
            proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                  encoding="utf-8", errors="replace")
            if proc.returncode:
                detail = next((line.partition("ValueError: ")[2] for line in reversed(proc.stdout.splitlines())
                               if "ValueError: " in line), proc.stdout[-1500:])
                raise ValueError(detail)
        else:
            subprocess.run(command, check=True)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if getattr(args, "json", False):
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print("Motion: " + report["mode"] + " | " + report.get("source", "project") + " | " + report["front"])
            for note in report["notes"]:
                print("Model note: " + note)
            if args.command == "inspect" and report.get("clips"):
                print("Available clips: " + ", ".join(report["clips"]))
        if args.command == "inspect":
            return
        poses = proof_poses(refined, report["mode"])
        groups = frame_groups(data.get("timeline"), proof=proof, poses=poses)
        if proof:
            write_proof(directory, target, groups=groups, poses=poses)
        else:
            package(data, directory, target, groups=groups)


def main(argv=None, *, prog="pet-workshop"):
    parser = argparse.ArgumentParser(
        prog=prog, description="Render, review and package a v2 Codex desktop pet."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser("init", help="Create a project from your GLB, glTF or Blender model.")
    cmd.add_argument("model", type=Path)
    cmd.add_argument("-o", "--output", type=Path, help="Default: project.json beside your model.")
    cmd.add_argument("--id", help="Lowercase pet ID, e.g. cable-bot.")
    cmd.add_argument("--name", help="Display name (defaults to the model filename stem).")
    cmd.add_argument("--style", choices=STYLES, help="Save an articulated motion profile.")
    cmd.add_argument("--finish", choices=SURFACES, help="Save the surface finish for this project.")
    cmd.add_argument(
        "--front", choices=sorted(FRONTS),
        help="Facing direction after import into Blender, e.g. --front=-X.",
    )
    cmd.add_argument("--motion", choices=MOTIONS, help="Save a motion strategy.")
    cmd.add_argument("--framing", choices=FRAMINGS, help="Save a camera fit (default: silhouette).")
    cmd.add_argument("--clip", help="Save an original glTF travel clip by name or #index.")
    for name, help_text in (
        ("build", "Render a model and package a pet."),
        ("proof", "Render a pose sheet before building the full pet."),
        ("inspect", "Check a model and print its motion, facing direction and clips without rendering."),
        ("pack", "Package pre-rendered RGBA PNG frames."),
    ):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("project", type=Path, help="Project JSON" if name == "pack" else "Project JSON or source model")
        output_help = (
            "PNG (default: dist/PET-ID-proof.png)" if name == "proof"
            else "ZIP (default: dist/PET-ID.zip)"
        )
        if name == "inspect":
            cmd.add_argument("--json", action="store_true", help="Write machine-readable results to stdout.")
        else:
            cmd.add_argument("-o", "--output", type=Path, help=output_help)
        if name in {"build", "proof", "inspect"}:
            cmd.add_argument("--name", help="Pet display name. Direct model inputs derive their ID from this name.")
            cmd.add_argument("--style", choices=STYLES, help="Articulate a character with this motion profile.")
            cmd.add_argument("--finish", choices=SURFACES,
                             help="Keep source materials, finish named metal parts, or soften highlights.")
            cmd.add_argument("--front", choices=sorted(FRONTS), help="Model facing direction after import.")
            cmd.add_argument("--framing", choices=FRAMINGS, help="Frame evaluated geometry or mesh boxes.")
            cmd.add_argument("--motion", choices=MOTIONS, help="Choose how to animate the model (default: auto).")
            cmd.add_argument("--clip", help="Use one original glTF animation for travel, by name or #index.")
            cmd.add_argument("--blender", help="Path to the Blender executable.")
            cmd.add_argument(
                "--scale",
                type=int,
                help="Render resolution multiplier, 1–4.",
            )
            cmd.add_argument(
                "--samples", type=int, help="Cycles samples per pixel.",
            )
            cmd.add_argument(
                "--threads", type=int, default=4, help="Blender worker threads, 1–1024 (default: 4)."
            )
        else:
            cmd.add_argument("frames", type=Path)
    cmd = commands.add_parser(
        "validate", help="Check the manifest, dimensions and all 88 atlas cells."
    )
    cmd.add_argument("archive", type=Path)
    cmd.add_argument("--strict", action="store_true", help="Require a complete v2 sheet for delivery.")
    cmd = commands.add_parser("audit", help="Measure native pixel use and compare poses from the finished ZIP.")
    cmd.add_argument("archive", type=Path)
    cmd.add_argument("--json", action="store_true", help="Print the measurements as JSON.")
    cmd.add_argument("--sheet", type=Path, help="Save a labeled PNG of native-size poses.")
    cmd = commands.add_parser("preview", help="Play every atlas row in a single looping GIF.")
    cmd.add_argument("archive", type=Path)
    cmd.add_argument("-o", "--output", type=Path, required=True)
    cmd.add_argument("--gaze", type=Path, help="Also save all 16 labeled look directions as a PNG.")
    cmd = commands.add_parser("install", help="Install a v2 ZIP into the desktop app's local pet directory.")
    cmd.add_argument("archive", type=Path)
    cmd.add_argument("--pets-dir", type=Path, help="Override the local pets directory.")
    cmd.add_argument("--as-id", help="Install under a separate local ID for side-by-side review.")
    cmd.add_argument("--display-name", help="Label for this local installation.")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            target = new_project(args.model, args.output, args.id, args.name, args.front, args.style, args.finish,
                                 args.motion, args.clip, args.framing)
            print(target.resolve())
        elif args.command == "install":
            print(install_pet(args.archive, args.pets_dir, as_id=args.as_id, display_name=args.display_name))
            print("In the desktop app, open Settings > Pets, refresh and select the pet.")
        elif args.command == "validate":
            warnings = []
            meta, _ = read_archive(args.archive, visibility_warnings=warnings, strict=args.strict)
            for warning in warnings:
                print(f"Visibility warning: {warning}", file=sys.stderr)
            coverage = "73 playback frames and neutral gaze" if args.strict else "73 playback frames"
            print(f"OK: {meta['displayName']} — v2, {coverage}.")
        elif args.command == "audit":
            report = audit_archive(args.archive, args.sheet)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                width, height = report["idle_size_px"]
                print(f"{report['id']} | idle silhouette: {width} x {height} px | "
                      f"smallest playback margin: {report['min_margin_px']} px")
                for state, row in report["rows"].items():
                    print(f"{state}: {row['distinct_frames']}/{row['frames']} distinct frames")
        elif args.command == "preview":
            if (
                args.output.suffix.lower() != ".gif"
                or args.archive.resolve() == args.output.resolve()
            ):
                raise ValueError("Choose a .gif output path different from the input archive.")
            if args.gaze and (args.gaze.suffix.lower() != ".png" or args.gaze.resolve() == args.archive.resolve()):
                raise ValueError("Choose a .png gaze path different from the input archive.")
            make_preview(args.archive, args.output)
            if args.gaze:
                make_gaze_sheet(args.archive, args.gaze)
                print(args.gaze.resolve())
            print(args.output.resolve())
        else:
            rendering = args.command in {"build", "proof", "inspect"}
            raw = rendering and args.project.suffix.lower() in MODEL_TYPES
            if raw:
                project = model_project(args.project, name=args.name, front=args.front, style=args.style,
                                        finish=args.finish, motion=args.motion, clip=args.clip,
                                        framing=args.framing)
            else:
                project = read_project(args.project)
            if rendering and not raw:
                if args.name is not None:
                    project["displayName"] = args.name
                    check_metadata(project)
                if args.front:
                    project["front"] = args.front
                if args.framing:
                    project["framing"] = args.framing
                if any(value is not None for value in (args.style, args.finish, args.motion, args.clip)):
                    set_motion_options(project, style=args.style, finish=args.finish,
                                       motion=args.motion, clip=args.clip)
            if args.command == "inspect":
                render(project, args, None)
                return 0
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
        print(f"{prog}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
