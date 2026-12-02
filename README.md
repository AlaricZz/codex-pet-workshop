# Codex Pet Workshop

Turn a 3D model into an animated Codex desktop pet. Blender renders the poses once. The desktop pet plays a transparent WebP sprite sheet.

[**Try the interactive demo**](https://alariczz.github.io/codex-pet-workshop/) · [Download Bobbin](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin.zip) · [中文说明](docs/README.zh-CN.md)

![Bobbin, a seafoam cable-repair robot, walking, waving and looking around](docs/bobbin.gif)

**Bobbin** is an original cable-repair mechanic with a swivelling monitor head, a spool of orange cable and two grippers. The example includes the editable GLB, its procedural Blender source and its joint mapping.

In the browser, switch between nine actions or choose **Follow cursor** to try sixteen gaze directions. **Open local pet** previews your own v2 ZIP, PNG or WebP on your device. The player loads one sprite sheet and pauses playback while its stage is out of view.

## Try the pet

1. Download `bobbin.zip` from Releases and unzip it.
2. Place the extracted `bobbin` folder in `~/.codex/pets/` (Windows: `%USERPROFILE%\.codex\pets\`). If you set `CODEX_HOME`, use its `pets` directory. You should have `pets/bobbin/pet.json`.
3. Open **Settings → Pets**, refresh the list and choose **Bobbin**. Use **Show pet** to open the desktop overlay.

## Build the example

Install Python 3.10+ and Blender. The reference build uses Blender **5.3** and CPU Cycles.

**From a release.** In a Python virtual environment, install the tool with this command. Download and unzip the [editable Bobbin kit](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin-model-kit.zip) to get its model, joint configuration, generator and artwork credit.

~~~sh
python -m pip install https://github.com/AlaricZz/codex-pet-workshop/releases/download/v0.2.1/codex_pet_workshop-0.2.1-py3-none-any.whl
pet-workshop proof bobbin/project.json
pet-workshop build bobbin/project.json
~~~

**From this checkout.** To edit the tool itself, run:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
pet-workshop proof examples/bobbin/project.json -o dist/bobbin-proof.png
pet-workshop build examples/bobbin/project.json -o dist/bobbin.zip
pet-workshop validate dist/bobbin.zip
pet-workshop preview dist/bobbin.zip -o dist/bobbin.gif
```

On Windows, activate with `.venv\Scripts\Activate.ps1` in PowerShell. If Blender lives outside the default paths, supply `--blender PATH` to proof or build, or set `BLENDER_BIN`. Packing, validation and GIF export only need Python.

## Use your own model

Start with a mesh. A rig is optional. These commands create a project next to the model, render a four-pose contact sheet and build the installable ZIP. New IDs retain a stable suffix when a filename contains characters such as Chinese or Japanese. Existing projects keep the ID in their JSON.

~~~sh
pet-workshop init models/my-robot.glb --name "My Robot"
pet-workshop proof models/project.json
pet-workshop build models/project.json -o dist/my-robot.zip
pet-workshop validate dist/my-robot.zip
~~~

Open `dist/my-robot-proof.png`. Check the front, the waving arm and the two side glances. If the front is wrong, edit `front` and run proof again. The proof uses the full build's camera framing and renders only four cells. Example project:

```json
{
  "id": "my-robot",
  "displayName": "My Robot",
  "description": "My desktop companion.",
  "model": "my-robot.glb",
  "front": "-Y"
}
```

- **Rigid or unrigged model** — use a `.glb`, `.gltf` or `.blend`. The default motion tilts, turns and lifts the whole model. The studio fits one fixed camera across all poses. Set `front` to the direction the model faces in Blender after import (`-Y`, `+Y`, `+X` or `-X`). Blender Z is up. For multi-file glTF, keep its buffers and textures next to it.
- **Articulated mechanical model** — map named object pivots to the optional `joints` roles in [Bobbin's project file](examples/bobbin/project.json). Place a pivot at the actual hinge and parent its moving geometry to it. Map only the roles your model has. Their rest poses should stand upright with lowered arms. The software converts motion to each pivot's local axes.
- **Skinned character or hand-authored actions** — arrange the poses on an asset-only Blender scene's timeline and give the frame numbers in the project. This works with your existing armature, actions and materials. See [the timeline and frame reference](docs/frames.md).
- **Frames from another tool** — render your own RGBA PNGs and use `pet-workshop pack project.json frames -o dist/my-robot.zip`. This path needs no model, joint mapping or Blender install. Add `"credits": "CREDITS.txt"` to include your artwork attribution in the ZIP.

The default render is 384 × 416 per pose with 12 samples and four CPU threads. For a draft, use `--scale 1 --samples 3`. For a larger source render, use `--scale 4`. The installed atlas always uses 192 × 208 cells. [Output and layout details](docs/frames.md)

The importer checks external glTF textures and buffers before rendering. Blender collection instances contribute their placed geometry to the camera framing. In a timeline project, cells that reference the same Blender frame share one render per build.

## Regenerate the demo model

```sh
blender -b --factory-startup --python-exit-code 1 -P examples/bobbin/make_model.py -- examples/bobbin/bobbin.glb
```

The generator builds every mesh and material from primitives. The GLB embeds its geometry and materials and opens directly in Blender. Render a new ZIP after editing the model.

## Development

```sh
python -m pip install -e ".[release]"
python -m unittest discover -s tests -v
```

The demo is static. Run `python -m http.server --directory docs` to serve it locally. To refresh the preview atlas after editing Bobbin, run `python scripts/demo_assets.py dist/bobbin.zip`. The ZIP reader is [fflate 0.8.3](https://github.com/101arrowz/fflate), loaded on demand under its [MIT license](docs/vendor/fflate-LICENSE.txt).

CI installs the wheel into a fresh environment and uses Blender to render, package and validate a two-pose fixture and Bobbin. To assemble release downloads, place the built wheel and Bobbin ZIP together and run `python scripts/release_assets.py path/to/wheel.whl --tag v0.2.1`. The script checks the wheel name, embedded metadata and release version before creating the model kit and checksums.

## Licensing

The tool code, model-generation script and documentation are [GPL-3.0-or-later](LICENSE). The supplied **Bobbin** model, materials, rendered artwork and preview are [CC BY 4.0](examples/bobbin/LICENSE). When redistributing Bobbin, retain [its credit](examples/bobbin/CREDITS.txt) and describe any modifications. Your own characters and renders follow the rights to the artwork you supply.

An independent project for the Codex desktop pet format.
