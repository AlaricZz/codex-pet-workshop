---
name: model-to-codex-pet
description: Create or repair a local Codex desktop pet from a supplied GLB, glTF or Blender scene, using its geometry, materials and motion. Use when the user wants to animate their model, review its poses or package the rendered frames.
---

# Model to Codex Pet

Use the supplied model and any visual references to judge the result. For a text concept or illustration, the desktop app’s `hatch-pet` skill supports image-based creation. The original editable model in [assets/bobbin](assets/bobbin) is available when the user wants an example.

## Inspect the model

Locate this `SKILL.md` and resolve [scripts/pet.py](scripts/pet.py) beside it. Run that file with a Python interpreter containing [the image dependencies](scripts/requirements.txt). Keep the working directory in the user’s project and write outputs there. For first use, missing dependencies or a custom Blender location, read [setup](references/setup.md).

Run the following commands with the resolved script path. `MODEL` may also be an existing project JSON. For a multi-file glTF, keep the source directory structure, buffers and textures together.

```sh
python "<skill>/scripts/pet.py" inspect MODEL --json
python "<skill>/scripts/pet.py" proof MODEL -o proof.png
```

Open the proof at its native size. Identify what this character can move and two gestures a viewer could recognize from its silhouette. Use the face, feet, wings, tools or existing clips as evidence. For a distinctive or finished pet, use the [acting and framing guide](references/acting.md) to design a greeting and a working or resting loop, then compare those visibly different actions before delivery.

- **Articulated** moves the actual joints or a fitted humanoid skin. Require `--motion articulated` when the user needs independently moving limbs or a head. Examine joint mapping or the working copy when the bind fails.
- **Source** samples an original glTF clip for left and right travel. The other interactions move the whole model. Pick a named clip if the default take misses the intended gait.
- **Object** tilts, turns and hops the whole model. It suits a prop. If a required limb gesture cannot be produced, show the limitation and the specific model edit it needs.

## Correct and reproduce

For wrong facing, stretched geometry, detached parts, materials or clip selection, read [model preparation and project settings](references/models.md). Change the relevant setting and render another proof. Compare the affected poses before building. Preserve the supplied source and edit a working copy when geometry needs work.

For a raw model, save the reviewed flags with `init MODEL -o pet-project.json` in the working directory. Use that JSON for the final proof and build. For a supplied project, carry changes into a working copy, keeping relative asset paths valid. An authored Blender timeline supports distinct orientations per state. Check its left and right travel cells on the proof. For timeline and external RGBA frame mappings, read [the atlas reference](references/atlas.md).

## Build and review the actual ZIP

```sh
python "<skill>/scripts/pet.py" build pet-project.json -o pet.zip
python "<skill>/scripts/pet.py" validate pet.zip --strict
python "<skill>/scripts/pet.py" audit pet.zip --json --sheet actions.png
python "<skill>/scripts/pet.py" preview pet.zip -o motion.gif --gaze gaze.png
```

Open the native-size action sheet, GIF and gaze sheet from the ZIP. Read the idle width and height, the actual painted pixel count and the smallest margin across playback. If the subject is hard to read, inspect which body part or outlying pose sets the framing. Adjust the camera, lighting or that pose, then compare the two ZIPs. Check loop contacts and clockwise gaze. Identify the gestures actually seen and any adjacent directions that remain ambiguous. Return the ZIP and preview. Install locally with `install pet.zip` when requested. Use `--pets-dir` for an isolated import. For a real desktop comparison, `install pet.zip --as-id my-pet-studio --display-name "My Pet Studio"` adds a visibly distinct entry.
