import hashlib
import json
import os
import struct
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from pet_workshop.cli import main
from pet_workshop.gltf import check_resources
from scripts.release_assets import ROOT, SKILL, tomllib, verify_wheel
from scripts.release_assets import main as make_release


class InputAndReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_missing_gltf_resources_fail_before_blender_and_preserve_outputs(self):
        model = self.root / "kit.gltf"
        model.write_text(json.dumps({
            "buffers": [{"uri": "pose.bin"}],
            "images": [{"uri": "paint%20green.png"}, {"bufferView": 0},
                       {"uri": "data:image/png;base64,AA=="}],
        }))
        cfg = self.root / "project.json"
        cfg.write_text(json.dumps({"id": "kit", "model": model.name, "displayName": "Kit"}))
        for command, ext in [("proof", "png"), ("build", "zip")]:
            output = self.root / ("previous." + ext)
            output.write_bytes(b"previous")
            errors = StringIO()
            with redirect_stderr(errors), patch("pet_workshop.cli.find_blender") as blender:
                self.assertEqual(main([command, str(cfg), "-o", str(output)]), 1)
            blender.assert_not_called()
            self.assertIn("images[0]: paint green.png", errors.getvalue())
            self.assertIn("buffers[0]: pose.bin", errors.getvalue())
            self.assertEqual(output.read_bytes(), b"previous")
        for name in ["paint green.png", "pose.bin"]:
            (self.root / name).touch()
        check_resources(model)

    def test_glb_with_external_and_embedded_resources(self):
        doc = json.dumps({"buffers": [{"byteLength": 4}],
                          "images": [{"bufferView": 0}, {"uri": "outer.png"}]}).encode()
        doc += b" " * (-len(doc) % 4)
        binary = struct.pack("<I4s", 4, b"BIN\0") + b"abcd"
        model = self.root / "mesh.glb"
        header = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(doc) + len(binary), len(doc), b"JSON")
        model.write_bytes(header + doc + binary)
        with self.assertRaisesRegex(ValueError, "outer.png"):
            check_resources(model)
        (self.root / "outer.png").touch()
        check_resources(model)
        model.write_bytes(header[:12])
        with self.assertRaisesRegex(ValueError, "glTF 2"):
            check_resources(model)

    def test_wheel_filename_metadata_and_release_tags_must_agree(self):
        with (ROOT / "pyproject.toml").open("rb") as stream:
            project = tomllib.load(stream)["project"]
        name, version = project["name"], project["version"]
        stem = name.replace("-", "_")
        wheel = self.root / f"{stem}-{version}-py3-none-any.whl"

        def write_metadata(dist_name, dist_version):
            with ZipFile(wheel, "w") as archive:
                archive.writestr(f"{stem}-{version}.dist-info/METADATA",
                                 f"Metadata-Version: 2.1\nName: {dist_name}\nVersion: {dist_version}\n")

        write_metadata(name, version)
        verify_wheel(wheel, ["v" + version])
        with self.assertRaisesRegex(ValueError, "tag"):
            verify_wheel(wheel, ["v0.0.1"])
        for other_name, other_version in [("pip", version), (name, "0.0.1")]:
            write_metadata(other_name, other_version)
            with self.assertRaisesRegex(ValueError, "METADATA"):
                verify_wheel(wheel, [])
        unrelated = wheel.rename(self.root / "pip-25.0-py3-none-any.whl")
        with self.assertRaisesRegex(ValueError, "Expected the"):
            verify_wheel(unrelated, [])

    def test_release_skill_contains_its_own_runtime_references_and_only_bobbin(self):
        (self.root / "private-model.glb").write_bytes(b"local-only")
        with patch("sys.argv", ["release_assets", "--out", str(self.root)]), \
                patch.dict(os.environ, {"GITHUB_REF_TYPE": "branch"}), redirect_stdout(StringIO()):
            make_release()
            path = self.root / "model-to-codex-pet.zip"
            first = path.read_bytes()
            make_release()
            self.assertEqual(first, path.read_bytes())
        with ZipFile(path) as archive:
            prefix = SKILL.name + "/"
            resources = {n.removeprefix(prefix) for n in archive.namelist()}
            self.assertTrue(all(n.startswith(prefix) for n in archive.namelist()))
            base = {"SKILL.md", "LICENSE", "agents/openai.yaml", "scripts/pet.py",
                    "scripts/requirements.txt", "scripts/make_bobbin.py",
                    "references/setup.md", "references/models.md", "references/atlas.md", "references/acting.md",
                    "assets/bobbin/author_motion.py"}
            runtime = {"scripts/pet_workshop/" + f.name for f in (SKILL / "scripts/pet_workshop").glob("*.py")}
            model = {"assets/bobbin/" + n for n in ("bobbin.glb", "project.json", "CREDITS.txt", "LICENSE")}
            self.assertEqual(resources, base | runtime | model)
            for name in resources:
                self.assertEqual(archive.read(prefix + name), (SKILL / name).read_bytes())
            self.assertEqual(archive.read(prefix + "LICENSE"), (ROOT / "LICENSE").read_bytes())
        sums = (self.root / "SHA256SUMS.txt").read_text().splitlines()
        self.assertEqual(sums, [hashlib.sha256(first).hexdigest() + "  " + path.name])
