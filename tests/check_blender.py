"""End-to-end check. Run with the installed wheel's Python and Blender on PATH."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

from pet_workshop import __file__ as package_file
from pet_workshop.atlas import read_archive
from pet_workshop.layout import ROWS, TIMELINE_PROOF, cell_box, frames


def run(command, directory):
    result = subprocess.run(command, cwd=directory, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"{command} exited {result.returncode}\n{result.stdout}")
    return result.stdout


def main():
    blender = os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if not blender:
        raise SystemExit("Set BLENDER_BIN or install Blender on PATH.")
    cli = [sys.executable, "-I", "-m", "pet_workshop"]
    fixture = Path(__file__).with_name("make_blender_fixture.py").resolve()
    timeline = {key: [1 if i % 4 < 2 else 8 for i in range(n)] for key, n in ROWS}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        example = fixture.parents[1] / ".agents/skills/model-to-codex-pet/assets/bobbin/bobbin.glb"
        run([blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
             "-P", str(fixture), "--", str(root)], root)
        run([blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
             "-P", str(example.with_name("author_motion.py")), "--", str(root / "mechanic")], root)
        run([blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
             "-P", str(fixture.with_name("check_refined_scene.py")), "--", str(root),
             str(Path(package_file).resolve().parent.parent)], root)
        log = run([*cli, "proof", str(example), "--style", "balanced", "--blender", blender,
                   "--scale", "1", "--samples", "1", "-o", str(root / "refined.png")], root)
        assert "detected object pivots" in log and "6 source poses" in log
        with Image.open(root / "refined.png") as preview:
            assert preview.width == 1216
        sheets, packages = [], {}
        for name, title in (("direct", "线轴机甲"), ("instanced", "巡检机器人")):
            directory = root / name
            directory.mkdir()
            model = (root / f"{name}.blend").rename(directory / f"{title}.blend")
            run([*cli, "init", str(model)], root)
            cfg = directory / "project.json"
            project = json.loads(cfg.read_text(encoding="utf-8"))
            cfg.write_text(json.dumps(dict(project, timeline=timeline)), encoding="utf-8")
            settings = ["--blender", blender, "--scale", "1", "--samples", "1", "--threads", "2"]
            run([*cli, "proof", str(cfg), "-o", "proof.png", *settings], root)
            log = run([*cli, "build", str(cfg), *settings], root)
            if "Rendered 2 source poses for 73 atlas cells." not in log:
                raise AssertionError(log)
            archive = root / "dist" / (project["id"] + ".zip")
            run([*cli, "validate", str(archive)], root)
            meta, sheet = read_archive(archive)
            assert meta["displayName"] == title and archive not in packages
            packages[archive] = archive.read_bytes()
            hashes = {1: set(), 8: set()}
            for row, state, col, _ in frames():
                tile = sheet.crop(cell_box(row, col))
                hashes[timeline[state][col]].add(hashlib.sha256(tile.tobytes()).digest())
            assert len(hashes[1]) == len(hashes[8]) == 1 and hashes[1] != hashes[8]
            with Image.open(root / "proof.png") as proof:
                assert proof.size == (1416, 260)
                assert {"running-left", "running-right"} <= {state for state, _, _ in TIMELINE_PROOF}
                for i, (state, col, _) in enumerate(TIMELINE_PROOF):
                    frame = sheet.crop(cell_box(list(timeline).index(state), col))
                    expected = Image.new("RGB", frame.size, "#294846")
                    expected.paste(frame, mask=frame.getchannel("A"))
                    x = 12 + 200 * i
                    actual = proof.crop((x, 12, x + 192, 220))
                    assert actual.tobytes() == expected.tobytes()
            sheets.append(sheet.crop(cell_box(0, 0)).getchannel("A").point(lambda a: 255 if a > 96 else 0))
        a, b = sheets
        intersection = ImageChops.darker(a, b).histogram()[255]
        union = ImageChops.lighter(a, b).histogram()[255]
        assert union > 1000 and intersection / union > 0.98, "Instance framing differs from the mesh"
        assert all(path.read_bytes() == content for path, content in packages.items())
    print("Installed-wheel proof, build, atlas validation and instance framing passed.")


if __name__ == "__main__":
    main()
