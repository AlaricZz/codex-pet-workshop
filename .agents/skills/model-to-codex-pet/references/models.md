# Model preparation and project settings

## Choose motion from the inspection and proof

| Input or observation | Operation |
| --- | --- |
| Human or mechanical character that must wave or step | Use `--motion articulated`. Automatic motion looks for usable pivots, a deforming skeleton or a suitable upright static biped. Check the hand clears the face and the feet alternate. |
| Animal with a walk, run or flight take | Use `--motion source --clip "Name"` for the two travel rows. `inspect --json` lists available takes. A one-based selector such as `--clip '#2'` resolves duplicate names. Inspect travel silhouettes in the final GIF. |
| Prop or rigid assembly | Use `--motion object` for a whole-model greeting, hop and turn. Gaze rotates the body. |
| Authored Blender poses for individual states | Map the timeline in the [atlas reference](atlas.md). The proof includes separate left and right travel cells. |
| Back or side facing the viewer | Set the model’s facing direction **after import into Blender**, e.g. `--front=+Y`. Default `auto` uses paired joints where available and otherwise preserves file orientation. The four explicit axes are `-Y`, `+Y`, `-X` and `+X`. Recheck the face and both travel directions. |
| Hand near the visor, loose equipment or stretched mesh | Inspect the joint names, weights, pivot parents and base in Blender. Fix attachments in a working copy. Use a supplied clip when it expresses the intended movement. |
| Plain, symmetric or faceless model | Judge the turn against distinct surfaces, silhouette or attachments. State when the neighboring directions are visually ambiguous. |

For a character with a long bill, muzzle or wings, judge its outline at the native 192 × 208 size. If a readable three-quarter rest pose makes gaze or travel point the wrong way, set the orientation per state in a working Blender timeline. Sample the original gait or flight there for both travel directions and check the full loop in the final GIF.

## Save a repeatable configuration

For example, after reviewing a front correction and a heavy gait, save the same options. Paths to the model and its credits are resolved relative to the JSON file.

```sh
python "<skill>/scripts/pet.py" init scout.glb --front=+Y --motion articulated --style heavy -o scout.json
python "<skill>/scripts/pet.py" proof scout.json -o scout-proof.png
```

New JSON projects and raw models share the automatic pipeline. Existing JSON files that omit `refine` keep their original pivot or whole-model choreography. A project with an authored `timeline` uses Blender frame numbers. Empty or automatic-only refinement settings from `init` give way to the timeline. Remove explicit procedural overrides before selecting authored poses.

Top-level `id` is the installed identity. `displayName` is its label. `model`, optional `credits`, `front`, optional `joints`, `refine` and `timeline` configure construction. Place a `CREDITS.txt` beside a raw model to carry its attribution into the archive.

| Setting | Meaning |
| --- | --- |
| `framing` | `silhouette` fits actual evaluated mesh vertices across every pose. New projects use it by default. Existing JSON without this field uses the original `bounds` fit. Try `proof project.json --framing silhouette` before saving the change. |
| `refine.motion`, `refine.clip` | `auto`, `articulated`, `source` or `object`. Selecting a clip requires source motion. |
| `refine.style` | `balanced`, `heavy`, `agile` or `gentle`. |
| `refine.armature`, `refine.bones` | Exact armature object and verified pose-bone names. Use the head, upper arms, forearms, upper legs and shins actually present in the model. |
| `joints` | Map verified object pivots at their actual hinges. Use distinct pivot objects for distinct roles. The [Bobbin project](../assets/bobbin/project.json) shows a complete example. |
| `refine.finish` | `source` preserves the artist’s materials. `matte` and `painted-metal` opt into a new surface treatment. |
| `refine.materials` | Blender material-name patterns mapped to `red`, `dark-red`, `gold`, `steel`, `graphite`, `light` or `cloth` for painted metal. |
| `refine.exclude`, `refine.remove_stage` | Object-name patterns to exclude, or a boolean controlling removal of flat display geometry. Review the feet after changing the stage settings. |

Joint roles are `head`, `arm_l`, `arm_r`, `forearm_l`, `forearm_r`, `leg_l`, `leg_r`, `shin_l` and `shin_r`. An explicit mapping can use object pivots or armature bones. For a static character in a posed stance, a fitted skeleton may give poor range of motion. Use an authored rig or pose sequence when the requested movement depends on those joints.
