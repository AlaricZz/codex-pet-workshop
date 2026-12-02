# Character acting at desktop size

Start with the model in front of you. Inspect its proportions, articulating parts, materials and original takes. Ask what the viewer should recognize in a single short loop. For a polished character, choose two or three actions that express its construction, role or temperament.

| State | Example choices | What to look for |
| --- | --- | --- |
| Greeting | A mechanic opens a raised gripper twice. A long-winged animal tips a wing. | A clear change of outline beside the head, readable in four frames. |
| Work or wait | One hand steadies a part while the other tightens it. An alert animal pauses, turns its head, then listens. | A part moves relative to its parent. The pause and recovery fit the gesture. |
| Travel or jump | A heavy body settles over the planted foot. A light flier banks through a beat of its own wings. | Feet or wings change phase. The extremities stay inside the cell on both headings. |

For a distinctive performance, compare the model’s own takes and the pose proof before choosing the method. A named source clip supplies the two travel rows. A style preset supplies a starting rhythm. If the requested greeting, resting habit or work loop needs different joints, author those states on a Blender working copy. Sample original takes for the states they suit. Keep the pose timeline and project JSON beside the model so someone else can reproduce the result. For an executable example see [Bobbin’s two-jaw sequence](../assets/bobbin/author_motion.py). The [timeline mapping](atlas.md) takes frame numbers for every row.

## Inspect the delivered pixels

```sh
python "<skill>/scripts/pet.py" audit pet.zip --json --sheet actions.png
python "<skill>/scripts/pet.py" preview pet.zip -o motion.gif --gaze gaze.png
```

Open the action PNG at 100%. Every tile is one 192 × 208 playback cell. The GIF shows timing and holds. The app determines its on-screen scale and event timing. For a before/after comparison, use the same state, frame and display size.

- `idle_size_px` measures the enclosing rectangle in the first idle frame at alpha 64/255 or higher. `first_visible_pixels` counts actual occupied pixels within it. Long legs or wings leave naturally empty space inside that rectangle.
- `min_margin_px` measures the nearest edge over all 73 playback cells at any nonzero alpha. Open the state and frame listed in `closest_to_edge` when a margin reaches zero. `visible_union_bbox` encloses all playback silhouettes above the reporting threshold, in left, top, right-exclusive, bottom-exclusive coordinates.
- `distinct_frames` counts byte-different frames per row. A deliberate hold can repeat frames, and small sampling variations can make two similar poses count as different. Judge the greeting, work and gait in the artwork at native size.

New models use one orthographic camera fitted to evaluated vertices over the entire performance, including deformed meshes and instances. The fit reserves six native pixels on each side of the limiting dimension before filtering. Long reaches in one pose can shrink every idle frame. Check the pose, unnecessary stage objects and the viewing angle before reducing that reach. Preserve the model’s proportions and keep a fixed camera across a loop. For a softly lit or dark subject, compare the face and joints against a contrasting background. Supersampling helps resolve edges within the fixed cell dimensions.

## Try the original robot

Run the example with Blender from your own working directory. Edit the gripper timing or the pose keys in the generated scene. Both travel rows remain available in the Dope Sheet.

```sh
blender -b --factory-startup --python-exit-code 1 -P "<skill>/assets/bobbin/author_motion.py" -- bobbin-acting
python "<skill>/scripts/pet.py" proof bobbin-acting/project.json -o bobbin-proof.png
```
