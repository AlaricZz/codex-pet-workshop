import json
import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

from pet_workshop.cli import main
from pet_workshop.config import check_refine, new_project, read_project
from pet_workshop.gltf import default_pose_model, read_document
from pet_workshop.layout import PROOF, REFINED_PROOF, frame_groups
from pet_workshop.profiles import articulated_pose
from pet_workshop.rig_names import identify, match_roles


class RefinementTests(unittest.TestCase):
    def test_numbered_joint_mapping_uses_unbranched_ancestry(self):
        parents = {"arm_L_8": "chest", "arm_L_5": "arm_L_8", "arm_L_2": "arm_L_5",
                   "leg_joint_right_12": "root", "leg_joint_right_9": "leg_joint_right_12",
                   "leg_joint_right_1": "leg_joint_right_9", "neck_joint_3": "chest",
                   "neck_joint_2": "neck_joint_3"}
        roles, conflicts = match_roles(parents, parents=parents)
        self.assertFalse(conflicts)
        self.assertEqual(roles, {"head": "neck_joint_2", "arm_l": "arm_L_8", "forearm_l": "arm_L_5",
                                 "leg_r": "leg_joint_right_12", "shin_r": "leg_joint_right_9"})
        parents["arm_L_4"] = "arm_L_8"
        roles, conflicts = match_roles(parents, parents=parents)
        self.assertNotIn("forearm_l", roles)
        self.assertIn("arm_l", conflicts)

    def test_default_pose_preserves_source_resources_and_binary_chunk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = {"asset": {"version": "2.0"}, "images": [{"uri": "paint%20blue.png"}],
                   "buffers": [{"uri": "data:test;base64,AAAA"}], "animations": [{"name": "dance"}]}
            data = json.dumps(doc).encode()
            data += b" " * (-len(data) % 4)
            binary = struct.pack("<I4s", 4, b"BIN\0") + b"1234"
            for suffix in (".gltf", ".glb"):
                model = root / ("test" + suffix)
                raw = data if suffix == ".gltf" else (
                    struct.pack("<4sIII4s", b"glTF", 2, 20+len(data)+len(binary), len(data), b"JSON")
                    + data + binary)
                model.write_bytes(raw)
                with default_pose_model(model) as temporary:
                    modified = read_document(temporary)
                    self.assertNotIn("animations", modified)
                    self.assertEqual(Path(unquote(modified["images"][0]["uri"])), (root/"paint blue.png").resolve())
                    self.assertEqual(modified["buffers"], doc["buffers"])
                    if suffix == ".glb":
                        self.assertTrue(temporary.read_bytes().endswith(binary))
                self.assertFalse(temporary.exists())
                self.assertEqual(raw, model.read_bytes())

    def test_named_rigs_sides_export_suffixes_and_ambiguity(self):
        for name, role in {
            "mixamorig:LeftArm": "arm_l", "mixamorigRightLeg": "shin_r",
            "Base_HumanLUpperarm_024": "arm_l", "DEF-shin.R": "shin_r",
            "forearm.L_035": "forearm_l", "head_end_018": None, "upper_arm_twist.L": None,
        }.items():
            self.assertEqual(identify(name), role)
        names = ["head", "Head_012", "DEF-shin.L", "shin.L"]
        roles, conflicts = match_roles(names)
        self.assertEqual(roles, {"shin_l": "DEF-shin.L"})
        self.assertEqual(set(conflicts["head"]), {"head", "Head_012"})
        roles, conflicts = match_roles(names, {"head":"head"})
        self.assertEqual(roles["head"], "head")
        self.assertFalse(conflicts)
        with self.assertRaisesRegex(ValueError, "Missing"):
            match_roles(names, {"head":"absent"})

    def test_direct_model_and_saved_profile_use_same_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "scout.glb"
            model.touch()
            credits = root / "CREDITS.txt"
            credits.write_text("Test artist", encoding="utf-8")
            cfg = new_project(model, root/"scout.json", style="agile", finish="matte")
            saved = json.loads(cfg.read_text())
            self.assertEqual(saved["model"], "scout.glb")
            self.assertEqual(saved["refine"], {"style": "agile", "finish": "matte"})
            saved["credits"] = credits.name
            cfg.write_text(json.dumps(saved))
            with patch("pet_workshop.cli.render") as render, redirect_stdout(StringIO()):
                self.assertEqual(main(["build", str(model), "--style", "agile", "--finish", "matte"]), 0)
                direct = render.call_args.args[0]
                self.assertEqual(direct, read_project(cfg))
                self.assertEqual(main(["proof", str(model), "--name", "My Scout"]), 0)
                self.assertEqual(render.call_args.args[0]["id"], "my-scout")
        self.assertEqual(len(frame_groups(proof=True)), len(PROOF))
        self.assertEqual(len(frame_groups(proof=True, poses=REFINED_PROOF)), 6)
        self.assertIn(("jumping", 2), [(state, i) for state,i,_ in REFINED_PROOF])

    def test_refinement_rejects_mistyped_or_conflicting_input(self):
        for options in ({"style":"typo"}, {"materials":{"body":"mauve"}}, {"bones":{"head":[]}},
                        {"exclude":"ground"}, {"remove_stage":1}, {"armatur":"rig"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                check_refine({"refine":options})
        for project in ({"refine":{}, "timeline":{}},
                        {"refine":{"bones":{"head":"Head"}}, "joints":{"head":"pivot"}}):
            with self.assertRaises(ValueError):
                check_refine(project)

    def test_default_and_front_only_init_round_trip_the_raw_invocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            model = work / "actor.glb"
            model.touch()
            (work / "CREDITS.txt").write_text("Artist", encoding="utf-8")
            for name, flags in (("default", []), ("front", ["--front=+Y"]),
                                ("named", ["--name", "Blue Bot"]),
                                ("clip", ["--clip", "#2"])):
                config = work / (name + ".json")
                with self.subTest(name=name), redirect_stdout(StringIO()), patch("pet_workshop.cli.render") as render:
                    self.assertEqual(main(["init", str(model), "-o", str(config), *flags]), 0)
                    self.assertEqual(main(["proof", str(model), *flags]), 0)
                    raw = render.call_args.args[0]
                    self.assertEqual(main(["proof", str(config)]), 0)
                    self.assertEqual(render.call_args.args[0], raw)
                    self.assertIn("refine", raw)

    def test_stride_jump_and_gaze_differ_by_profile(self):
        _, _, agile = articulated_pose("agile", "jumping", 2, 5)
        _, _, gentle = articulated_pose("gentle", "jumping", 2, 5)
        self.assertLess(agile["leg_r"][0], -65)
        self.assertNotEqual(agile["leg_r"], gentle["leg_r"])
        for name in ("balanced","agile","heavy","gentle"):
            left = articulated_pose(name, "look-b", 4, 8)[2]["head"][2]
            right = articulated_pose(name, "look-a", 4, 8)[2]["head"][2]
            self.assertLess(left, 0)
            self.assertGreater(right, 0)
