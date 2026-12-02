import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw

from pet_workshop.atlas import package, read_archive, validate_image
from pet_workshop.config import read_project
from pet_workshop.layout import CELL, ROWS, SIZE, cell_box, frame_name, frames
from pet_workshop.sampling import reduce_frame


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_external_frames_and_failed_rebuild(self):
        project = {"id": "test-scout", "displayName": "Test Scout"}
        credits = self.root / "art.txt"
        credits.write_text("Sample credit\n", encoding="utf-8")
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
            self.assertEqual(z.read("test-scout/CREDITS.txt"), b"Sample credit\n")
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


if __name__ == "__main__":
    unittest.main()
