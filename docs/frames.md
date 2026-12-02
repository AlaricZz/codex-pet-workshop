# Frame and timeline reference

The v2 sheet is **1536 × 2288**, with eight columns, eleven rows and **192 × 208** pixels per cell. Fill the 73 required cells left to right. Workshop builds leave the other fifteen transparent. Imported sheets may also contain an optional pose at `idle/06`. The fourteen remaining cells must be transparent. A package contains one pet directory with `pet.json`, `spritesheet.webp` and optional `CREDITS.txt`.

| Row | Frame directory | Count | Motion |
| --- | --- | ---: | --- |
| 0 | idle | 6 | Resting loop |
| 1 | running-right | 8 | Travel facing screen-right |
| 2 | running-left | 8 | Travel facing screen-left |
| 3 | waving | 4 | Greeting |
| 4 | jumping | 5 | Lift and land |
| 5 | failed | 8 | React to an error |
| 6 | waiting | 6 | Wait for input |
| 7 | running | 6 | Work in place |
| 8 | review | 6 | Inspect something |
| 9 | look-a | 8 | Gaze from 0° through 157.5° |
| 10 | look-b | 8 | Gaze from 180° through 337.5° |

Gaze is clockwise in screen space. Index 0 looks up, 4 right, 8 down and 12 left. A full set has 73 images. Keep one camera, canvas size and baseline across states.

The browser preview measures from the center of the sprite rectangle. Small movements near the center hold a neutral pose. A three-degree margin at sector boundaries keeps the head steady as the pointer moves or drags. The native desktop app controls its own hover, drag and gaze behavior.

`validate` prints a visibility warning for a frame whose peak alpha is below 32/255 or that has fewer than 16 pixels at or above that alpha. These warnings are advisory. Structural errors still cause a nonzero exit status.

## Using a Blender timeline

Use a scene containing the character and its dependencies. Put skinned animations on the evaluated timeline (for example, as active actions or NLA strips). Save required external textures beside the scene or pack them in Blender. The renderer opens a temporary Blender process, fits its own camera and lights, and renders the chosen frame numbers. It does not save changes to your scene. Object-pivot motions and timeline mode are alternative inputs.

This project uses sequential frame numbers. You may repeat or reorder them, including in the gaze rows, to match how you authored your poses.

```json
{
  "id": "my-actor",
  "displayName": "My Actor",
  "model": "actor.blend",
  "front": "-Y",
  "timeline": {
    "idle": [1, 2, 3, 4, 5, 6],
    "running-right": [7, 8, 9, 10, 11, 12, 13, 14],
    "running-left": [15, 16, 17, 18, 19, 20, 21, 22],
    "waving": [23, 24, 25, 26],
    "jumping": [27, 28, 29, 30, 31],
    "failed": [32, 33, 34, 35, 36, 37, 38, 39, 40],
    "waiting": [41, 42, 43, 44, 45, 46],
    "running": [47, 48, 49, 50, 51, 52],
    "review": [53, 54, 55, 56, 57, 58],
    "look-a": [58, 59, 60, 61, 62, 63, 64, 65],
    "look-b": [66, 67, 68, 69, 70, 71, 72, 73]
  }
}
```

## Packing external renders

Name frames `frames/idle/00.png` through `frames/idle/05.png`, `frames/running-right/00.png` through `07.png`, and so on using the counts above. Use RGBA PNGs with the cell aspect ratio and at least the native cell resolution. In the project JSON, supply the id and display name, and optional description and credits.

```sh
pet-workshop pack project.json frames -o dist/my-actor.zip
pet-workshop validate dist/my-actor.zip
pet-workshop preview dist/my-actor.zip -o dist/my-actor.gif
```

The packer filters larger frames with premultiplied alpha in linear light, encodes a lossless WebP and reads back the ZIP to check every cell and pixel before replacing the output.
