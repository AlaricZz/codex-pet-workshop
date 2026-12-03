# Model to Codex Pet

A Codex skill for turning an existing GLB, glTF or Blender scene into an animated desktop pet. It uses the model’s geometry and materials, renders a short pose sheet for review, and delivers a v2 pet ZIP with a motion preview. Blender runs during creation. The desktop pet plays a WebP sheet.

[Install in Codex](#use-the-skill) · [Download ZIP](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/model-to-codex-pet.zip) · [Pet gallery](https://alariczz.github.io/codex-pet-workshop/#gallery) · [Try Bobbin](https://alariczz.github.io/codex-pet-workshop/#preview) · [中文](docs/README.zh-CN.md)

## Pet gallery

[![Seven desktop pets: Bobbin, Pocket Mark 42, Baby Groot, Flamingo, Hulkbuster, Briar Fox and Miles Morales.](docs/gallery/overview.webp)](https://alariczz.github.io/codex-pet-workshop/#gallery)

Pick a pet to watch its own move, from Baby Groot’s shoulder sway to Briar Fox turning toward a sound. Each clip comes from the finished desktop animation. [Play the seven clips](https://alariczz.github.io/codex-pet-workshop/#gallery) · [Models and artwork credits](docs/gallery/CREDITS.md)

## Use the skill

Run this command from the folder you want to open in Codex. It uses Node.js and installs the skill in that project’s `.agents/skills/` directory.

```sh
npx skills add AlaricZz/codex-pet-workshop --skill model-to-codex-pet --agent codex
```

You can also open this checkout directly in Codex, or install manually by extracting the release ZIP into your project’s `.agents/skills/` directory. For access across projects, place the skill folder in `~/.agents/skills/`. [Skill folder](.agents/skills/model-to-codex-pet) · [Codex skill locations](https://learn.chatgpt.com/docs/build-skills)

Open a chat in the project, attach your model and ask Codex to make the pet.

> Use $model-to-codex-pet to make this model a desktop pet. Keep its materials, check that the wave and stride read at desktop size, and give me the ZIP and preview.

Render locally with Python 3.10+, NumPy, Pillow and Blender. The skill carries its Python scripts. It can use a project virtual environment for the two image dependencies. A multi-file glTF needs its sibling textures and buffers. [Runtime setup](.agents/skills/model-to-codex-pet/references/setup.md)

## What happens to the model

1. Inspect the geometry, joints and authored clips. A humanoid or mechanical rig can move its limbs. A bird or horse can use its own travel animation. Props can tilt, turn and hop.
2. Choose a greeting and a working or resting habit that the model can express. Review a pose sheet at desktop size. An authored Blender timeline can animate an actual tool, head, tail or wing. The [acting guide and executable gripper example](.agents/skills/model-to-codex-pet/references/acting.md) show how to stage the gestures.
3. Build the ZIP. The camera fits evaluated mesh silhouettes over the entire performance. Run `pet.py audit pet.zip --sheet actions.png` to see native-size poses, the idle silhouette dimensions and the minimum playback margin. Play the GIF to judge timing and all sixteen gaze directions.

For a character concept or reference illustration, the desktop app’s `hatch-pet` skill supports image-based creation. [OpenAI Pets guide](https://learn.chatgpt.com/docs/pets)

## Try Bobbin

The skill includes the [original editable Bobbin model](.agents/skills/model-to-codex-pet/assets/bobbin), a cable-repair robot with a swiveling head and mechanical grippers. Ask Codex to try it before bringing your own character. To try the finished pet, extract [Bobbin’s pet ZIP](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin.zip) into the Codex pets directory and refresh **Settings → Pets**.

The browser preview plays Bobbin and can open a local v2 pet ZIP or atlas. Pointer tracking and the direction slider use the sixteen gaze cells. Model construction and visual corrections take place in Codex and Blender. [Open the player](https://alariczz.github.io/codex-pet-workshop/#preview) · [Bobbin in motion (GIF)](docs/bobbin.gif)

## Develop and package

The source of the installable skill is `.agents/skills/model-to-codex-pet/`. Its [scripts](.agents/skills/model-to-codex-pet/scripts) own the renderer, packer and local installer. The [model settings](.agents/skills/model-to-codex-pet/references/models.md) and [frame and timeline specification](.agents/skills/model-to-codex-pet/references/atlas.md) cover custom rigs, authored poses and external renders.

From a checkout, install the developer dependencies and build the standalone skill archive.

```sh
python -m pip install -e ".[release]"
python -m unittest discover -s tests -v
python scripts/release_assets.py --out dist
python tests/check_skill.py dist/model-to-codex-pet.zip --out dist/review
```

The last check uses Blender and runs the extracted skill from a separate working directory. It compares raw and saved-project proofs, builds Bobbin, validates and previews the final ZIP, and exercises an isolated installation. Pull requests run this check with lower sampling. Push builds use the default render quality.

To package the reviewed Bobbin alongside the skill, run `python scripts/release_assets.py --out dist --bobbin dist/review/bobbin.zip`. The output includes SHA-256 sums. The optional `pet-workshop` console command uses the same Python package for existing scripts. Serve the browser player locally with `python -m http.server --directory docs`.

Code and documentation use [GPL-3.0-or-later](LICENSE). Bobbin’s model, materials and rendered artwork use [CC BY 4.0](.agents/skills/model-to-codex-pet/assets/bobbin/LICENSE) with [attribution](.agents/skills/model-to-codex-pet/assets/bobbin/CREDITS.txt). The browser ZIP reader carries its [MIT license](docs/vendor/fflate-LICENSE.txt).
