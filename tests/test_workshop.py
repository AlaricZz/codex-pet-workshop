import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw

from pet_workshop.atlas import package, read_archive, validate_image
from pet_workshop.cli import main
from pet_workshop.config import default_pet_id, new_project, read_project
from pet_workshop.layout import CELL, PROOF, ROWS, SIZE, cell_box, frame_name, frames
from pet_workshop.sampling import reduce_frame


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_external_frames_and_failed_rebuild(self):
        project = {"id": "test-scout", "displayName": "Test Scout",
                   "timeline": {name: [1] * count for name, count in ROWS}}
        credits = self.root / "art.txt"
        credits.write_bytes(b"Sample credit\r\nSecond line\n")
        project["credits"] = str(credits)
        folder = self.root / "renders"
        for row, state, col, _ in frames():
            file = folder / frame_name(state, col)
            file.parent.mkdir(parents=True, exist_ok=True)
            frame = Image.new("RGBA", CELL)
            frame.putpixel((31, 52), (row + 1, col + 1, 111, 255))
            frame.save(file)
        output = self.root / "test-scout.zip"
        package(project, folder, output)
        data, atlas = read_archive(output)
        self.assertEqual(data["displayName"], "Test Scout")
        self.assertEqual(atlas.size, SIZE)
        for row, state, col, _ in frames():
            x, y, _, _ = cell_box(row, col)
            self.assertEqual(atlas.getpixel((x + 31, y + 52)), (row + 1, col + 1, 111, 255))
        with ZipFile(output) as z:
            self.assertEqual(z.read("test-scout/CREDITS.txt"), credits.read_bytes())
        before = output.read_bytes()
        package(project, folder, output)
        self.assertEqual(output.read_bytes(), before)
        (folder / "look-b/07.png").unlink()
        with self.assertRaises(FileNotFoundError):
            package(project, folder, output)
        self.assertEqual(output.read_bytes(), before)

    def test_empty_and_unused_cells(self):
        image = Image.new("RGBA", SIZE)
        with self.assertRaisesRegex(ValueError, "empty required"):
            validate_image(image)
        for row, _, col, _ in frames():
            image.putpixel(cell_box(row, col)[:2], (33, 44, 55, 255))
        image.putpixel(cell_box(0, 6)[:2], (1, 2, 3, 255))
        validate_image(image)  # Some v2 sheets include the optional seventh idle cell.
        image.putpixel(cell_box(0, 7)[:2], (1, 2, 3, 255))
        with self.assertRaisesRegex(ValueError, "nonempty unused"):
            validate_image(image)

    def test_downsampling_does_not_dark_fringe(self):
        source = Image.new("RGBA", (384, 416), (0, 0, 0, 0))
        ImageDraw.Draw(source).polygon([(39, 42), (247, 91), (111, 352)], fill=(245, 162, 67, 255))
        frame = reduce_frame(source)
        rgba = np.asarray(frame)
        pixels = rgba[(rgba[:, :, 3] > 40) & (rgba[:, :, 3] < 200)]
        self.assertGreater(len(pixels), 50)
        self.assertTrue(np.all(pixels[:, 0] >= 240) and np.all(pixels[:, 1] >= 156))

    def test_project_paths_and_frame_mapping(self):
        file = self.root / "project.json"
        timeline = {name: [12] * count for name, count in ROWS}
        config = {
            "id": "my-bot",
            "displayName": "My Bot",
            "model": "actor.blend",
            "timeline": timeline,
        }
        file.write_text(json.dumps(config), encoding="utf-8")
        self.assertEqual(Path(read_project(file)["model"]), self.root / "actor.blend")
        timeline["look-b"].pop()
        file.write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "look-b"):
            read_project(file)
        config["id"] = "../wrong"
        file.write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "slug"):
            read_project(file)

    def test_archive_paths_are_relative(self):
        file = self.root / "bad.zip"
        with ZipFile(file, "w") as z:
            z.writestr(
                "pet/pet.json",
                json.dumps(
                    {
                        "id": "pet",
                        "displayName": "Pet",
                        "spriteVersionNumber": 2,
                        "spritesheetPath": "../outside.webp",
                    }
                ),
            )
        with self.assertRaisesRegex(ValueError, "Unsafe archive path"):
            read_archive(file)

    def test_init_relative_paths_and_existing_config(self):
        model = self.root / "Mécano 02.glb"
        model.touch()
        project = self.root / "config" / "my.json"
        new_project(model, project, front="+X")
        data = json.loads(project.read_text(encoding="utf-8"))
        self.assertEqual(data, {"id": "mecano-02", "displayName": "Mécano 02",
                                "model": "../Mécano 02.glb", "front": "+X"})
        self.assertEqual(read_project(project)["model"], str(model))
        before = project.read_bytes()
        with self.assertRaisesRegex(ValueError, "already exists"):
            new_project(model, project, name="Something else")
        self.assertEqual(project.read_bytes(), before)
        cn = self.root / "线轴机器人.glb"
        cn.touch()
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["init", str(cn), "--front=-X"]), 0)
        project = read_project(self.root / "project.json")
        self.assertRegex(project["id"], r"^pet-[0-9a-f]{12}$")
        self.assertEqual((project["displayName"], project["front"]), ("线轴机器人", "-X"))

    def test_new_ids_preserve_distinct_filenames_and_existing_projects(self):
        ids = []
        for name in ["线轴机器人", "巡检机器人", "机器人42", "巡检42"]:
            directory = self.root / name
            directory.mkdir()
            model = directory / (name + ".glb")
            model.touch()
            ids.append(read_project(new_project(model, None))["id"])
        self.assertEqual(len(set(ids)), 4)
        self.assertEqual(default_pet_id("é机甲"), default_pet_id("e\u0301机甲"))
        self.assertNotEqual(default_pet_id("a" * 64 + "b"), default_pet_id("a" * 64 + "c"))
        legacy = self.root / "legacy.json"
        legacy.write_text('{"id":"my-pet","displayName":"Old"}', encoding="utf-8")
        self.assertEqual(read_project(legacy)["id"], "my-pet")

    def test_visibility_advice_is_nonfatal_and_names_cells(self):
        image = Image.new("RGBA", SIZE)
        for row, _, col, _ in frames():
            x, y = cell_box(row, col)[:2]
            image.paste((35, 64, 82, 255), (x, y, x + 4, y + 4))
        for col, alpha in [(0, 1), (2, 255)]:
            box = cell_box(3, col)
            image.paste((0, 0, 0, 0), box)
            image.putpixel(box[:2], (31, 72, 99, alpha))
        warnings = []
        validate_image(image, visibility_warnings=warnings)
        self.assertEqual(len(warnings), 2)
        self.assertIn("waving [00]: nearly transparent", warnings[0])
        self.assertIn("waving [02]: tiny silhouette", warnings[1])

    def test_proof_only_requests_proof_and_keeps_previous_output_on_failure(self):
        model = self.root / "small.glb"
        shutil.copyfile(Path(__file__).resolve().parents[1] / "examples/bobbin/bobbin.glb", model)
        project = new_project(model, None)
        out = self.root / "proof.png"

        def fake_blender(command, check):
            job = json.loads(Path(command[-1]).read_text(encoding="utf-8"))
            self.assertTrue(job["proof"])
            self.assertEqual((job["scale"], job["samples"]), (1, 4))
            for state, index, _ in PROOF:
                target = Path(job["frames"]) / frame_name(state, index)
                target.parent.mkdir(parents=True, exist_ok=True)
                image = Image.new("RGBA", CELL)
                image.putpixel((20, 20), (128, 64, 32, 255))
                image.save(target)

        with patch("pet_workshop.cli.find_blender", return_value="blender"), \
                patch("pet_workshop.cli.subprocess.run", side_effect=fake_blender), \
                redirect_stdout(StringIO()):
            self.assertEqual(main(["proof", str(project), "-o", str(out)]), 0)
        before = out.read_bytes()
        with Image.open(out) as proof:
            self.assertEqual(proof.size, (816, 260))
            self.assertEqual(proof.getpixel((32, 32)), (128, 64, 32))
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["proof", str(project), "-o", str(out), "--scale", "0"]), 1)
        self.assertEqual(out.read_bytes(), before)

    def test_public_player_uses_the_workshop_layout(self):
        demo = Path(__file__).resolve().parents[1] / "docs/demo"
        layout = json.loads((demo / "layout.json").read_text(encoding="utf-8"))
        self.assertEqual(list(layout["rows"].items()), list(ROWS))
        self.assertEqual(tuple(layout["cell"]), CELL)
        with Image.open(demo / "bobbin.webp") as sheet:
            validate_image(sheet)


if __name__ == "__main__":
    unittest.main()
