"""Build an editable Bobbin timeline with a gripper greeting and a two-handed repair."""

import json
import math
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EXAMPLE = Path(__file__).resolve().parent
sys.path.insert(0, str(EXAMPLE.parents[1] / "scripts"))

from pet_workshop.config import model_project
from pet_workshop.layout import ROWS
from pet_workshop.render_blender import load_model


def mechanic_pose(mover, joints, state, index):
    if state == "waving":
        opening = (0.05, 0.95, 0.1, 0.8)[index]
        angles = {"head": (-5, -4, 9), "arm_l": (-13, -73, 0), "forearm_l": (-30, -20, 0)}
        turn = 9
    else:
        stroke = (0, 0, 1, 0.66, 0.12, 0)[index]
        opening = 1 - stroke
        angles = {
            "head": (17, 0, 3), "arm_r": (-27, 9, 0), "forearm_r": (-42, 0, 0),
            "arm_l": (-29 - 14 * stroke, -12, 0), "forearm_l": (-48 - 36 * stroke, 0, 0),
        }
        turn = -16
    for role, bias in joints.lower.items():
        x, y, z = angles.get(role, (0, 0, 0))
        angles[role] = (x, y + bias, z)
    joints.rotate(angles)
    mover.rotation_euler.z = math.radians(turn)
    return opening


def build(destination):
    # A new directory keeps an existing artist's scene and assets intact.
    if destination.exists():
        raise ValueError(f"Choose a new working directory: {destination}")
    scene, mover, joints = load_model(model_project(EXAMPLE / "bobbin.glb", motion="articulated"))
    pivots = [obj for obj, _, _ in joints.pivots.values()]
    for obj in pivots:
        obj.rotation_mode = "QUATERNION"
    jaws = [(obj, obj.location.copy()) for obj in scene.objects if obj.name.startswith("Gripper jaw L")]
    if len(jaws) != 2:
        raise ValueError("The example needs the two original left gripper jaws.")
    timeline = {}
    frame = 1
    for state, count in ROWS:
        timeline[state] = list(range(frame, frame + count))
        for index in range(count):
            scene.frame_set(frame)
            joints.apply(mover, state, index, count)
            opening = mechanic_pose(mover, joints, state, index) if state in {"waving", "running"} else 0
            for jaw, rest in jaws:
                offset = math.copysign(0.045 * opening, rest.x)
                jaw.location = rest + Vector((offset, 0, 0))
                jaw.keyframe_insert("location", frame=frame)
            for obj in pivots:
                obj.keyframe_insert("rotation_quaternion", frame=frame)
            mover.keyframe_insert("location", frame=frame)
            mover.keyframe_insert("rotation_euler", frame=frame)
            frame += 1
    scene.frame_end = frame - 1
    scene.frame_set(1)
    destination.mkdir(parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(destination / "actor.blend"), compress=True)
    shutil.copyfile(EXAMPLE / "CREDITS.txt", destination / "CREDITS.txt")
    project = dict(id="bobbin", displayName="Bobbin", model="actor.blend", credits="CREDITS.txt",
                   front="-Y", framing="silhouette", timeline=timeline)
    (destination / "project.json").write_text(json.dumps(project, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
