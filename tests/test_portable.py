import json
import io
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from pet_workshop.atlas import make_gaze_sheet
from pet_workshop.audit import audit_archive
from pet_workshop.gltf import travel_clip
from pet_workshop.install import install_pet
from pet_workshop.layout import CELL, SIZE, cell_box, frames


class PortableTests(unittest.TestCase):
    def test_audit_measures_ink_and_halos_at_native_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sheet = Image.new("RGBA", SIZE)
            for row, _, col, _ in frames():
                x, y = cell_box(row, col)[:2]
                sheet.paste((70, 80, 90, 64), (x + 12, y + 32, x + 32, y + 42))
            sheet.putpixel((1, 52), (255, 255, 255, 1))
            # A special neutral pose is outside the 73 playback frames.
            sheet.putpixel((6 * CELL[0], 0), (255, 255, 255, 255))
            raw = io.BytesIO()
            sheet.save(raw, format="PNG")
            pack, output = root / "pet.zip", root / "poses.png"
            with ZipFile(pack, "w") as z:
                z.writestr("pet.json", json.dumps(dict(id="test", displayName="Test",
                           spriteVersionNumber=2, spritesheetPath="sheet.png")))
                z.writestr("sheet.png", raw.getvalue())
            audit = audit_archive(pack, output)
            self.assertEqual(audit["playback_frames"], 73)
            self.assertEqual(audit["idle_size_px"], [20, 10])
            self.assertEqual(audit["rows"]["idle"]["first_visible_pixels"], 200)
            self.assertEqual(audit["rows"]["idle"]["distinct_frames"], 2)
            self.assertEqual(audit["rows"]["waving"]["distinct_frames"], 1)
            self.assertEqual(audit["visible_union_bbox"], (12, 32, 32, 42))
            self.assertEqual(audit["min_margin_px"], 1)
            self.assertEqual(audit["closest_to_edge"]["left"], {"px": 1, "state": "idle", "frame": 0})
            with Image.open(output) as board:
                tile = sheet.crop(cell_box(0, 0))
                composite = Image.new("RGB", CELL, "#3c4a56")
                composite.paste(tile, mask=tile.getchannel("A"))
                self.assertEqual(board.crop((8, 8, 200, 216)).tobytes(), composite.tobytes())
            with self.assertRaisesRegex(ValueError, "png"):
                audit_archive(pack, pack)

    def test_clip_selection_and_ambiguity(self):
        self.assertEqual(travel_clip(["Idle", "RunForward", "Hello"]), 1)
        self.assertIsNone(travel_clip(["Pose A", "Pose B"]))
        self.assertEqual(travel_clip(["Take", "Take"], "#2"), 1)
        with self.assertRaisesRegex(ValueError, "unique"):
            travel_clip(["Take", "Take"], "Take")

    def test_install_is_atomic_idempotent_and_preserves_local_edits(self):
        art = (Path(__file__).resolve().parents[1]/"docs/demo/bobbin.webp").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root/"pet.zip"
            meta = dict(id="test-pet", displayName="Test Pet", spriteVersionNumber=2,
                        spritesheetPath="art/frame.webp")
            with ZipFile(pack, "w") as z:
                z.writestr("bundle/pet.json",json.dumps(meta))
                z.writestr("bundle/art/frame.webp",art)
                z.writestr("bundle/CREDITS.txt","Source artist")
                z.writestr("bundle/extra.txt","unrelated")
            pets = root/"pets"
            with ThreadPoolExecutor(max_workers=2) as executor:
                locations = list(executor.map(lambda _: install_pet(pack,pets), range(2)))
            self.assertEqual(locations, [(pets/"test-pet").resolve()]*2)
            out = locations[0]
            self.assertEqual({p.name for p in out.iterdir()}, {"spritesheet.webp","pet.json","CREDITS.txt"})
            self.assertEqual((out/"spritesheet.webp").read_bytes(), art)
            self.assertEqual(json.loads((out/"pet.json").read_text())["spritesheetPath"], "spritesheet.webp")
            (out/"CREDITS.txt").write_text("local artist note", encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"different pet"):
                install_pet(pack,pets)
            self.assertEqual((out/"CREDITS.txt").read_text(), "local artist note")
            self.assertEqual([entry.resolve() for entry in pets.iterdir()], [out])
            alternate = install_pet(pack, pets, as_id="test-studio", display_name="Test Studio")
            self.assertEqual(alternate, (pets / "test-studio").resolve())
            self.assertEqual((alternate / "spritesheet.webp").read_bytes(), art)
            self.assertEqual((alternate / "CREDITS.txt").read_text(), "Source artist")
            self.assertEqual(json.loads((alternate / "pet.json").read_text())["displayName"], "Test Studio")
            self.assertEqual((out / "CREDITS.txt").read_text(), "local artist note")
            with self.assertRaisesRegex(ValueError, "slug"):
                install_pet(pack, pets, as_id="../outside")
            view = root/"gaze.png"
            make_gaze_sheet(pack,view)
            with Image.open(view) as board, Image.open(out/"spritesheet.webp") as atlas:
                for i in range(16):
                    x, y = 192*(i%8), 208*(9+i//8)
                    tile = atlas.crop((x,y,x+192,y+208))
                    expected = Image.new("RGB", tile.size, "#294846")
                    expected.paste(tile,mask=tile.getchannel("A"))
                    x, y = 8+(i%4)*200, 8+(i//4)*240
                    self.assertEqual(board.crop((x,y,x+192,y+208)).tobytes(),expected.tobytes())
