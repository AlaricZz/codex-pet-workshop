"""Background Blender entry point; invoked by pet-workshop build."""

import json
import math
import sys
from contextlib import nullcontext
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

# Share only the dependency-free layout and motion code with Blender's Python.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from pet_workshop.articulation import bind
    from pet_workshop.finishes import finish_materials, remove_stage
    from pet_workshop.gltf import clip_names, default_pose_model, travel_clip
    from pet_workshop.layout import CELL, frame_groups, frame_name, proof_poses
    from pet_workshop.motion import pose
finally:
    sys.path.pop(0)


def empty(scene, name):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    return obj


def visible_objects(layer):
    if not layer.exclude and not layer.collection.hide_render:
        yield from layer.collection.objects
        for child in layer.children:
            yield from visible_objects(child)


def collection_members(collection, seen):
    if collection in seen or collection.hide_render:
        return
    seen.add(collection)
    for obj in collection.objects:
        if not obj.hide_render:
            yield obj
            if obj.instance_type == "COLLECTION" and obj.instance_collection:
                yield from collection_members(obj.instance_collection, seen)
    for child in collection.children:
        yield from collection_members(child, seen)


def mesh_placements():
    deps = bpy.context.evaluated_depsgraph_get()
    direct = set(visible_objects(bpy.context.view_layer.layer_collection))
    for obj in direct:
        if obj.type == "MESH" and not obj.hide_render:
            mesh = obj.evaluated_get(deps)
            if not mesh.is_instancer or mesh.show_instancer_for_render:
                yield mesh, mesh.matrix_world
    members = {}
    for placement in deps.object_instances:
        if not placement.is_instance or placement.object.type != "MESH":
            continue
        mesh, owner = placement.object, placement.parent.original
        if mesh.hide_render or owner not in direct or owner.hide_render:
            continue
        collection = owner.instance_collection
        if owner.instance_type == "COLLECTION" and collection:
            if collection not in members:
                members[collection] = set(collection_members(collection, set()))
            if mesh.original not in members[collection]:
                continue
        yield mesh, placement.matrix_world


def bounds():
    for mesh, matrix in mesh_placements():
        if len(mesh.data.vertices):
            for corner in mesh.bound_box:
                yield matrix @ Vector(corner)


def check_mesh_motion(scene, joints):
    """Probe one joint at a time after Blender evaluates the frame as it does for a render."""
    def sample(angles):
        joints.rotate(angles)
        scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
        points = {}
        for mesh, matrix in mesh_placements():
            vertices = mesh.data.vertices
            stride = max(1, math.ceil(len(vertices) / 256))
            points.setdefault(mesh.original, []).extend(
                matrix @ vertices[i].co for i in range(0, len(vertices), stride))
        return points

    neutral = sample({})
    controls = set(joints.bones) | set(joints.pivots)
    probes = {"head": (0, 0, 30), "arm_l": (0, -35, 0), "arm_r": (0, 35, 0),
              "leg_l": (30, 0, 0), "leg_r": (-30, 0, 0)}
    for role, rotation in probes.items():
        if role not in controls:
            continue
        posed = sample({role: rotation})
        # Models have been normalized to a 2.6-unit span. A root turn, idle bob
        # or active source clip must not pass for motion of the individual limb.
        if not any((a - b).length > .005 for mesh in neutral
                   for a, b in zip(neutral[mesh], posed.get(mesh, ()))):
            raise ValueError(f"The {role} joint does not move visible geometry after frame evaluation. "
                             "Check its skin weights, rigid attachments or drivers, or supply a timeline.")
    joints.rotate({})
    bpy.context.view_layer.update()


def hold_blend_pose(objects):
    for obj in objects:
        animation = obj.animation_data
        if animation and (animation.action or len(animation.nla_tracks)):
            local = obj.matrix_basis.copy()
            bones = [(b, b.matrix_basis.copy()) for b in obj.pose.bones] if obj.pose else []
            animation.action = None
            animation.use_nla = False
            obj.matrix_basis = local
            for bone, basis in bones:
                bone.matrix_basis = basis


def included_collection(layer):
    if layer.exclude:
        return None
    source = layer.collection
    for child in layer.children:
        branch = included_collection(child)
        if branch != child.collection:
            # Collection instances do not inherit view-layer exclusions.
            if source == layer.collection:
                source = layer.collection.copy()
            source.children.unlink(child.collection)
            if branch is not None:
                source.children.link(branch)
    return source


def wrap_instances(scene):
    # Move the assembly as a whole. Parenting a visible prototype and its instancer
    # separately applies normalization twice to the instanced copy.
    source = bpy.data.collections.new("Workshop source assembly")
    for layer in bpy.context.view_layer.layer_collection.children:
        branch = included_collection(layer)
        if branch is not None:
            source.children.link(branch)
    for obj in scene.collection.objects:
        source.objects.link(obj)
    for child in list(scene.collection.children):
        scene.collection.children.unlink(child)
    for obj in list(scene.collection.objects):
        scene.collection.objects.unlink(obj)
    placement = empty(scene, "Workshop assembly")
    placement.instance_type = "COLLECTION"
    placement.instance_collection = source
    return placement


def prepare_scene(project, clip=None):
    model = Path(project["model"])
    if model.suffix.lower() == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False, use_scripts=False)
        if "refine" in project:
            hold_blend_pose(o for o in bpy.context.scene.objects if o.is_editable)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        source = default_pose_model(model, clip) if "refine" in project else nullcontext(model)
        with source as path:
            if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(path)):
                raise ValueError(f"Blender could not import {model.name}.")
    scene = bpy.context.scene
    original = list(scene.objects)
    for obj in original:
        if obj.type in {"LIGHT", "CAMERA"} and obj.is_editable:
            obj.hide_render = True

    if "timeline" in project:
        scene.frame_set(project["timeline"]["idle"][0])
    bpy.context.view_layer.update()
    if "refine" in project:
        visible = set(visible_objects(bpy.context.view_layer.layer_collection))
        remove_stage(visible, project["refine"])
        finish_materials(visible, project["refine"])
        bpy.context.view_layer.update()
    corners = list(bounds())
    if not corners:
        raise ValueError(f"No renderable meshes in {model.name}.")
    lo = Vector([min(p[i] for p in corners) for i in range(3)])
    hi = Vector([max(p[i] for p in corners) for i in range(3)])
    span = max(hi - lo)
    if span < 1e-8 or not math.isfinite(span):
        raise ValueError("The model has empty or invalid bounds.")
    center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    visible = set(visible_objects(bpy.context.view_layer.layer_collection))
    wrapped = any(o.instance_type == "COLLECTION" or o.library for o in visible)
    roots = [wrap_instances(scene)] if wrapped else [o for o in original if not o.parent]
    mover = empty(scene, "Workshop motion")
    normal = empty(scene, "Workshop normalization")
    normal.parent = mover
    for obj in roots:
        obj.parent = normal
    angle = {"auto": 0, "-Y": 0, "+Y": 180, "+X": -90, "-X": 90}[project.get("front", "-Y")]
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
        axes = obj.matrix_world.to_quaternion()
        if wrapped:
            axes = normal.matrix_world.to_quaternion() @ axes
        joints[role] = (obj, obj.matrix_basis.copy(), axes)
    return scene, mover, normal, visible, joints, wrapped


def check_fitted_surface(scene, mover, joints):
    # Stretching a long, rigid accessory creates spikes even when every joint
    # passes the individual motion probe. Measure edges on the deformed mesh.
    def sample():
        mesh, matrix = next(mesh_placements())
        step = max(1, math.ceil(len(mesh.data.edges) / 12000))
        verts = mesh.data.vertices
        basis = matrix.to_3x3()
        return [(basis @ (verts[e.vertices[0]].co - verts[e.vertices[1]].co)).length
                for e in (mesh.data.edges[i] for i in range(0, len(mesh.data.edges), step))]

    rest = sample()
    for state, index, count in (("waving", 2, 4), ("running-right", 2, 8), ("jumping", 2, 5)):
        joints.apply(mover, state, index, count)
        bpy.context.view_layer.update()
        if any(after > 3*before and after-before > .10 for before, after in zip(rest, sample())):
            raise ValueError("Automatic skinning stretches the surface in the " + state +
                             " pose. Use an authored rig for limb motion.")


def frame_at(scene, frame):
    whole = math.floor(frame)
    scene.frame_set(whole, subframe=frame-whole)


def box_center():
    corners = list(bounds())
    return Vector([(min(p[i] for p in corners) + max(p[i] for p in corners))*.5 for i in range(3)])


def clip_range(scene, visible):
    actions = set()
    for obj in visible:
        if obj.type in {"LIGHT", "CAMERA"}:
            continue
        for owner in (obj, getattr(obj.data, "shape_keys", None)):
            ad = getattr(owner, "animation_data", None)
            if ad and ad.action:
                actions.add(ad.action)
    if not actions:
        raise ValueError("The clip has no active character or shape-key animation.")
    start = min(a.frame_range[0] for a in actions)
    end = max(a.frame_range[1] for a in actions)
    if end <= start:
        raise ValueError("The selected clip has no duration.")
    def samples():
        result = {}
        for mesh, matrix in mesh_placements():
            v = mesh.data.vertices
            result.setdefault(mesh.original, []).extend(
                matrix @ v[i].co for i in range(0, len(v), max(1, math.ceil(len(v)/192))))
        return result
    frame_at(scene, start)
    original = samples()
    center = box_center()
    travel = False
    changed = False
    for phase in (.23, .51, .79, 1.):
        frame_at(scene, start + phase*(end-start))
        posed = samples()
        changed |= any((a-b).length > .004 for obj, values in original.items()
                       for a,b in zip(values, posed.get(obj, ())))
        travel |= (box_center() - center).to_2d().length > .8
    frame_at(scene, start)
    if not changed:
        raise ValueError("The selected clip did not move the visible model.")
    return start, end, center if travel else None


class ObjectMotion:
    def __init__(self, scene, frames=None):
        self.scene = scene
        self.frames = frames

    def apply(self, mover, state, index, count):
        z, angles, _ = pose(state, index, count, False)
        if state == "waving":
            phase = math.tau * index / count
            angles = (-3, 14*math.cos(phase), 6*math.sin(phase))
        offset = Vector((0, 0, 0))
        if self.frames:
            start, end, center = self.frames
            mover.location = mover.rotation_euler = (0, 0, 0)
            phase = index/count if state.startswith("running-") else 0
            frame_at(self.scene, start + (end-start)*phase)
            if center is not None:
                offset = center - box_center()
                offset.z = 0
        mover.rotation_euler = tuple(math.radians(v) for v in angles)
        mover.location = mover.rotation_euler.to_matrix() @ offset + Vector((0, 0, z))


def load_model(project, report=None):
    if report is None:
        report = {}
    front = project.get("front", "-Y")
    report.update(front="File orientation (-Y); use --front if needed" if front == "auto" else front,
                  framing=project.get("framing", "bounds"), notes=[])
    if "refine" not in project:
        scene, mover, _, _, joints, _ = prepare_scene(project)
        report["mode"] = "timeline" if "timeline" in project else ("pivots" if joints else "object")
        return scene, mover, joints
    options = project["refine"]
    mode = options.get("motion", "auto")
    model = Path(project["model"])
    clips = clip_names(model)
    report["clips"] = clips
    if mode in {"auto", "articulated"}:
        scene, mover, normal, visible, pivots, wrapped = prepare_scene(project)
        try:
            joints = bind(project, mover, normal, visible, pivots, wrapped, report)
            check_mesh_motion(scene, joints)
            if report["source"] == "fitted static biped":
                check_fitted_surface(scene, mover, joints)
            return scene, mover, joints
        except ValueError as error:
            if mode == "articulated" or project.get("joints") or options.get("bones") or options.get("armature"):
                raise
            report["notes"].append(str(error))
            report.pop("roles", None)
            report["front"] = "File orientation (-Y); use --front if needed" if front == "auto" else front
    if mode != "object":
        clip = travel_clip(clips, options.get("clip"))
        if clip is not None:
            scene, mover, _, visible, _, _ = prepare_scene(project, clip)
            try:
                span = clip_range(scene, visible)
            except ValueError as error:
                if mode == "source":
                    raise
                report["notes"].append(str(error))
            else:
                report.update(mode="source", source=clips[clip])
                return scene, mover, ObjectMotion(scene, span)
        elif mode == "source":
            raise ValueError("Source motion needs a glTF animation. Available clips: " +
                             (", ".join(clips) + ". Select one with --clip." if clips else "(none)."))
        elif clips:
            report["notes"].append("Several source clips are available. Use --clip NAME to choose one.")
    # Reopen the original so a failed fit or a partially bound rig cannot leak
    # any changes into the whole-object render.
    scene, mover, _, _, _, _ = prepare_scene(project)
    report.update(mode="object", source="Whole-object movement")
    return scene, mover, ObjectMotion(scene)


def set_pose(scene, project, mover, joints, state, index, count):
    if "timeline" in project:
        scene.frame_set(project["timeline"][state][index])
    elif "refine" in project:
        joints.apply(mover, state, index, count)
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


def extend_silhouette(axes, low, high):
    """Accumulate projected, deformed vertices, including transformed mesh instances."""
    for mesh, matrix in mesh_placements():
        vertices = mesh.data.vertices
        if not len(vertices):
            continue
        transform = np.asarray(matrix, dtype=np.float64)
        local_axes = axes @ transform[:3, :3]
        offset = axes @ transform[:3, 3]
        corners = np.asarray(mesh.bound_box)
        if not np.all(corners == -1):
            projected = corners @ local_axes.T + offset
            if np.all(projected.min(axis=0) >= low) and np.all(projected.max(axis=0) <= high):
                continue
        coords = np.empty(len(vertices) * 3, dtype=np.float32)
        vertices.foreach_get("co", coords)
        for axis in range(2):
            values = np.einsum("ij,j->i", coords.reshape(-1, 3), local_axes[axis]) + offset[axis]
            low[axis] = min(low[axis], values.min())
            high[axis] = max(high[axis], values.max())


def fit_camera(scene, project, mover, joints, groups):
    direction = Vector((0.155, -1.0, 0.12)).normalized()
    orientation = (-direction).to_track_quat("-Z", "Y")
    right = orientation @ Vector((1, 0, 0))
    up = orientation @ Vector((0, 1, 0))
    silhouette = project.get("framing", "bounds") == "silhouette"
    low = np.full(2, np.inf)
    high = np.full(2, -np.inf)
    axes = np.asarray((right, up), dtype=np.float64)
    for group in groups:
        _, state, index, count = group[0]
        set_pose(scene, project, mover, joints, state, index, count)
        if silhouette:
            extend_silhouette(axes, low, high)
        else:
            for p in bounds():
                for axis, v in enumerate((right.dot(p), up.dot(p))):
                    low[axis] = min(low[axis], v)
                    high[axis] = max(high[axis], v)
    w, h = CELL
    extent = high - low
    if silhouette:
        # Reserve six native pixels on each side of the limiting dimension.
        scale = max(extent[1] * h / (h - 12), extent[0] * h / (w - 12))
    else:
        scale = max(extent[1], extent[0] * h / w) / .91
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("No visible geometry could be framed for these poses.")
    data = bpy.data.cameras.new("Workshop orthographic")
    data.type, data.sensor_fit = "ORTHO", "VERTICAL"
    data.ortho_scale = scale
    camera = bpy.data.objects.new("Workshop camera", data)
    scene.collection.objects.link(camera)
    center_x, center_y = (low + high) / 2
    camera.location = right * center_x + up * center_y + direction * 12
    camera.rotation_euler = orientation.to_euler()
    scene.camera = camera
    # An authored animation can contain camera-switch markers.
    for marker in scene.timeline_markers:
        marker.camera = None


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    project, folder = job["project"], Path(job["frames"])
    report = {}
    scene, mover, joints = load_model(project, report)
    if "report" in job:
        Path(job["report"]).write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    if job.get("inspect"):
        return
    studio(scene, job)
    groups = frame_groups(project.get("timeline"))
    fit_camera(scene, project, mover, joints, groups)
    if job.get("proof"):
        poses = proof_poses("refine" in project, report["mode"])
        groups = frame_groups(project.get("timeline"), proof=True, poses=poses)
    for group in groups:
        _, state, index, count = group[0]
        set_pose(scene, project, mover, joints, state, index, count)
        target = folder / frame_name(state, index)
        target.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        if index == 0:
            print(f"Rendered {state}", flush=True)
    print(f"Rendered {len(groups)} source poses for {sum(map(len, groups))} atlas cells.", flush=True)


if __name__ == "__main__":
    main()
