"""Exercise the distributed skill with the image dependencies and a real Blender installation."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from PIL import Image


def exercise(archive, output, *, quick=False):
    output.mkdir(parents=True, exist_ok=True)
    render_flags = ["--threads", "2"]
    if quick:
        render_flags.extend(["--scale", "1", "--samples", "2"])
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "user project 模型"
        skills = project / ".agents/skills"
        with ZipFile(archive) as bundle:
            bundle.extractall(skills)
        skill = skills / "model-to-codex-pet"
        actor = project / "input model"
        actor.mkdir()
        for name in ("bobbin.glb", "CREDITS.txt"):
            shutil.copyfile(skill / "assets/bobbin" / name, actor / name)
        model = actor / "bobbin.glb"
        config = project / "reviewed.json"

        def run(*args):
            command = [sys.executable, "-I", str(skill / "scripts/pet.py"), *map(str, args)]
            result = subprocess.run(command, cwd=project, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f"{command} failed\n{result.stdout}")
            return result.stdout

        direct = json.loads(run("inspect", model, "--json"))
        run("init", model, "-o", config)
        saved = json.loads(run("inspect", config, "--json"))
        assert direct == saved and saved["mode"] == "articulated" and saved["framing"] == "silhouette", (direct, saved)
        (output / "motion.json").write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
        raw_proof = project / "raw.png"
        proof = output / "proof.png"
        run("proof", model, "-o", raw_proof, *render_flags)
        run("proof", config, "-o", proof, *render_flags)
        with Image.open(raw_proof) as raw, Image.open(proof) as reviewed:
            assert raw.size == reviewed.size == (1216, 260)
            assert raw.tobytes() == reviewed.tobytes(), "Saved project changed the reviewed poses"
        pet = output / "bobbin.zip"
        run("build", config, "-o", pet, *render_flags)
        run("validate", pet, "--strict")
        audit = json.loads(run("audit", pet, "--json", "--sheet", output / "actions.png"))
        assert audit["playback_frames"] == 73 and audit["min_margin_px"] > 0, audit
        assert 80 <= audit["idle_size_px"][1] <= 208 and audit["rows"]["waving"]["frames"] == 4
        with Image.open(output / "actions.png") as actions:
            assert actions.size == (808, 716)
        (output / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
        run("preview", pet, "-o", output / "motion.gif", "--gaze", output / "gaze.png")
        install_dir = project / "isolated pets"
        run("install", pet, "--pets-dir", install_dir)
        run("install", pet, "--pets-dir", install_dir)
        with ZipFile(pet) as z:
            assert z.read("bobbin/CREDITS.txt") == (actor / "CREDITS.txt").read_bytes()
            assert z.read("bobbin/spritesheet.webp") == (install_dir / "bobbin/spritesheet.webp").read_bytes()
        with Image.open(output / "motion.gif") as gif, Image.open(output / "gaze.png") as gaze:
            assert gif.is_animated and gif.size == (192, 208)
            assert gaze.size == (808, 968)
    print("Extracted skill passed raw/project parity, full render, strict v2 checks and isolated installation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="Directory for the reviewed ZIP and previews.")
    parser.add_argument("--quick", action="store_true", help="Render every frame at lower sampling for pull requests.")
    args = parser.parse_args()
    exercise(args.archive.resolve(), args.out.resolve(), quick=args.quick)
