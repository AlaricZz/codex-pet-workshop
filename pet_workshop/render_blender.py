"""Background Blender entry point; invoked by pet-workshop build."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

# Share only the dependency-free layout and motion code with Blender's Python.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from pet_workshop.layout import CELL, PROOF, frame_name, frames
    from pet_workshop.motion import pose
finally:
    sys.path.pop(0)


def empty(scene, name):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    return obj


def bounds(meshes):
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in meshes:
        evaluated = obj.evaluated_get(deps)
        for corner in evaluated.bound_box:
            yield evaluated.matrix_world @ Vector(corner)


def load_model(project):
    model = Path(project["model"])
    if model.suffix.lower() == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False, use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(model))
    scene = bpy.context.scene
    original = list(scene.objects)
    for obj in original:
        if obj.type in {"LIGHT", "CAMERA"}:
            obj.hide_render = True

    def visible_objects(layer):
        if not layer.exclude and not layer.collection.hide_render:
            yield from layer.collection.objects
            for child in layer.children:
                yield from visible_objects(child)

    visible = set(visible_objects(bpy.context.view_layer.layer_collection))
    meshes = [
        o for o in original
        if o in visible and o.type == "MESH" and not o.hide_render and len(o.data.vertices)
    ]
    if not meshes:
        raise ValueError(f"No renderable meshes in {model.name}.")
    if "timeline" in project:
        scene.frame_set(project["timeline"]["idle"][0])
    bpy.context.view_layer.update()
    corners = list(bounds(meshes))
    lo = Vector([min(p[i] for p in corners) for i in range(3)])
    hi = Vector([max(p[i] for p in corners) for i in range(3)])
    span = max(hi - lo)
    if span < 1e-8 or not math.isfinite(span):
        raise ValueError("The model has empty or invalid bounds.")
    center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    mover = empty(scene, "Workshop motion")
    normal = empty(scene, "Workshop normalization")
    normal.parent = mover
    for obj in original:
        if obj.parent is None:
            obj.parent = normal
    angle = {"-Y": 0, "+Y": 180, "+X": -90, "-X": 90}[project.get("front", "-Y")]
    normal.matrix_basis = (
        Matrix.Scale(2.6 / span, 4)
        @ Matrix.Rotation(math.radians(angle), 4, "Z")
        @ Matrix.Translation(-center)
    )
    bpy.context.view_layer.update()
    names = {o.name: o for o in original}
    joints = {}
    for role, name in project.get("joints", {}).items():
        if name not in names:
            raise ValueError(
                f"Missing joint object {name!r} for {role}. "
                "Use the exact object or pivot name from the Blender Outliner. "
                "For armature bones use a .blend timeline."
            )
        obj = names[name]
        joints[role] = (obj, obj.matrix_basis.copy(), obj.matrix_world.to_quaternion())
    return scene, meshes, mover, joints


def set_pose(scene, project, mover, joints, state, index, count):
    if "timeline" in project:
        scene.frame_set(project["timeline"][state][index])
    else:
        z, rotation, angles = pose(state, index, count, "head" in joints)
        mover.location.z = z
        mover.rotation_euler = [math.radians(a) for a in rotation]
        for role, (obj, rest, rest_world) in joints.items():
            local = Euler(
                tuple(math.radians(a) for a in angles.get(role, (0, 0, 0)))
            ).to_quaternion()
            delta = rest_world.inverted() @ local @ rest_world
            obj.matrix_basis = rest @ delta.to_matrix().to_4x4()
    bpy.context.view_layer.update()


def area(scene, name, position, power, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.shape, data.size, data.color = power, "DISK", size, color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector((0, 0, 1.15)) - obj.location).to_track_quat("-Z", "Y").to_euler()


def studio(scene, job):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = job["samples"]
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = job["threads"]
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    scene.render.use_sequencer = False
    scene.render.use_compositing = False
    scene.render.use_border = False
    scene.render.use_motion_blur = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.resolution_x, scene.render.resolution_y = (n * job["scale"] for n in CELL)
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    world = bpy.data.worlds.new("Workshop soft ambient")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.43, 0.52, 0.58, 1)
    bg.inputs["Strength"].default_value = 0.38
    area(scene, "Key", (-3.6, -4.4, 5.8), 470, 4.0, (1, 0.91, 0.79))
    area(scene, "Fill", (3.7, -3, 3.0), 265, 3.0, (0.80, 0.94, 1))
    area(scene, "Rim", (1.8, 3, 4.2), 490, 3.0, (0.90, 1, 0.97))


def fit_camera(scene, project, meshes, mover, joints):
    direction = Vector((0.155, -1.0, 0.12)).normalized()
    orientation = (-direction).to_track_quat("-Z", "Y")
    right = orientation @ Vector((1, 0, 0))
    up = orientation @ Vector((0, 1, 0))
    left, bottom, rightmost, top = math.inf, math.inf, -math.inf, -math.inf
    for _, state, index, count in frames():
        set_pose(scene, project, mover, joints, state, index, count)
        for p in bounds(meshes):
            x, y = right.dot(p), up.dot(p)
            left, rightmost = min(left, x), max(rightmost, x)
            bottom, top = min(bottom, y), max(top, y)
    data = bpy.data.cameras.new("Workshop orthographic")
    data.type, data.sensor_fit = "ORTHO", "VERTICAL"
    data.ortho_scale = max(top - bottom, (rightmost - left) * CELL[1] / CELL[0]) / 0.91
    camera = bpy.data.objects.new("Workshop camera", data)
    scene.collection.objects.link(camera)
    camera.location = right * ((left + rightmost) / 2) + up * ((bottom + top) / 2) + direction * 12
    camera.rotation_euler = orientation.to_euler()
    scene.camera = camera
    # An authored animation can contain camera-switch markers.
    for marker in scene.timeline_markers:
        marker.camera = None


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    project, folder = job["project"], Path(job["frames"])
    scene, meshes, mover, joints = load_model(project)
    studio(scene, job)
    fit_camera(scene, project, meshes, mover, joints)
    subset = {(state, index) for state, index, _ in PROOF} if job.get("proof") else None
    for _, state, index, count in frames():
        if subset is not None and (state, index) not in subset:
            continue
        set_pose(scene, project, mover, joints, state, index, count)
        target = folder / frame_name(state, index)
        target.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        if index == 0:
            print(f"Rendered {state}", flush=True)


if __name__ == "__main__":
    main()
