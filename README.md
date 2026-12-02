# Codex Pet Workshop

Turn a 3D model into an animated Codex desktop pet. Blender renders the poses once. The desktop pet plays a transparent WebP sprite sheet.

[中文说明](docs/README.zh-CN.md) · [Download Bobbin](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin.zip)

![Bobbin, a seafoam cable-repair robot, walking, waving and looking around](docs/bobbin.gif)

**Bobbin** is an original cable-repair mechanic with a swivelling monitor head, a spool of orange cable and two grippers. The example includes the editable GLB, its procedural Blender source and its joint mapping.

## Try the pet

1. Download `bobbin.zip` from Releases and unzip it.
2. Place the extracted `bobbin` folder in `~/.codex/pets/` (Windows: `%USERPROFILE%\.codex\pets\`). If you set `CODEX_HOME`, use its `pets` directory. You should have `pets/bobbin/pet.json`.
3. Open **Settings → Pets**, refresh the list and choose **Bobbin**. Use **Show pet** to open the desktop overlay.

## Build the example

Install Python 3.10+ and Blender. The reference build uses Blender **5.3**, its CPU Cycles renderer, and a Python virtual environment. From this checkout:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
pet-workshop build examples/bobbin/project.json -o dist/bobbin.zip
pet-workshop validate dist/bobbin.zip
pet-workshop preview dist/bobbin.zip -o dist/bobbin.gif
```

On Windows, activate with `.venv\Scripts\Activate.ps1` in PowerShell. If Blender is outside the usual install directories, pass `--blender "/path/to/blender"` to `build`, or set `BLENDER_BIN`. Validation, packaging and previews only need Python.

## Use your own model

Put your model and a `project.json` in the same folder. A mesh with no rig is enough for the first build.

```json
{
  "id": "my-robot",
  "displayName": "My Robot",
  "description": "My desktop companion.",
  "model": "my-robot.glb",
  "front": "-Y"
}
```

```sh
pet-workshop build path/to/project.json -o dist/my-robot.zip
pet-workshop validate dist/my-robot.zip
```

- **Rigid or unrigged model** — use a `.glb`, `.gltf` or `.blend`. The default motion tilts, turns and lifts the whole model. The studio fits one fixed camera across all poses. Set `front` to the direction the model faces in Blender after import (`-Y`, `+Y`, `+X` or `-X`). Blender Z is up. For multi-file glTF, keep its buffers and textures next to it.
- **Articulated mechanical model** — map named object pivots to the optional `joints` roles in [Bobbin's project file](examples/bobbin/project.json). Place a pivot at the actual hinge and parent its moving geometry to it. Map only the roles your model has. Their rest poses should stand upright with lowered arms. The software converts motion to each pivot's local axes.
- **Skinned character or hand-authored actions** — arrange the poses on an asset-only Blender scene's timeline and give the frame numbers in the project. This works with your existing armature, actions and materials. See [the timeline and frame reference](docs/frames.md).
- **Frames from another tool** — render your own RGBA PNGs and use `pet-workshop pack project.json frames -o dist/my-robot.zip`. This path needs no model, joint mapping or Blender install. Add `"credits": "CREDITS.txt"` to include your artwork attribution in the ZIP.

The default render is 384 × 416 per pose with 12 samples and four CPU threads. For a draft, use `--scale 1 --samples 3`. For a larger source render, use `--scale 4`. The installed atlas always uses 192 × 208 cells. [Output and layout details](docs/frames.md)

## Regenerate the demo model

```sh
blender -b --factory-startup --python-exit-code 1 -P examples/bobbin/make_model.py -- examples/bobbin/bobbin.glb
```

The generator builds every mesh and material from primitives. The GLB embeds its geometry and materials and opens directly in Blender. Render a new ZIP after editing the model.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Licensing

The tool code, model-generation script and documentation are [GPL-3.0-or-later](LICENSE). The supplied **Bobbin** model, materials, rendered artwork and preview are [CC BY 4.0](examples/bobbin/LICENSE). When redistributing Bobbin, retain [its credit](examples/bobbin/CREDITS.txt) and describe any modifications. Your own characters and renders follow the rights to the artwork you supply.

An independent project for the Codex desktop pet format.
