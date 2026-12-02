"""Blender geometry checks on original synthetic inputs, run against the installed package."""

import sys
from pathlib import Path

import bpy
import numpy as np

# Blender loads its native extensions from its own Python distribution.
sys.path.append(sys.argv[-1])
try:
    from pet_workshop.biped import fit_surface
    from pet_workshop.render_blender import bounds, extend_silhouette, load_model, set_pose
finally:
    sys.path.pop()


def character(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    points = [(0,0,.43), (0,0,.57), (0,0,.69), (0,0,.78), (0,0,.88), (0,0,.97)]
    sizes = [(.13,.095),(.16,.09),(.14,.085),(.045,.046),(.112,.10),(.07,.065)]
    edges = [(i,i+1) for i in range(5)]
    for sign in (-1,1):
        for parent, chain in [
            (0, [(.08,.39,.068),(.11,.23,.06),(.13,.05,.056)]),
            (2, [(.15,.67,.046),(.23,.56,.041),(.33,.40,.036)]),
        ]:
            for x,z,radius in chain:
                points.append((sign*x,0,z))
                sizes.append((radius,radius))
                index = len(points)-1
                edges.append((parent,index))
                parent = index
    mesh = bpy.data.meshes.new("Surface")
    mesh.from_pydata(points, edges, [])
    actor = bpy.data.objects.new("Anonymous figure", mesh)
    scene.collection.objects.link(actor)
    bpy.context.view_layer.objects.active = actor
    skin = actor.modifiers.new("Create surface", "SKIN")
    for vertex,radius in zip(mesh.skin_vertices[0].data,sizes):
        vertex.radius = radius
    mesh.skin_vertices[0].data[0].use_root = True
    bpy.ops.object.modifier_apply(modifier=skin.name)
    sub = actor.modifiers.new("Round surface", "SUBSURF")
    sub.levels = 2
    bpy.ops.object.modifier_apply(modifier=sub.name)
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0,0,-.04))
    bpy.context.object.name = "Unlabelled plate"
    # A spare armature in a scene must not take precedence over the visible mesh.
    bpy.ops.object.armature_add()
    bpy.context.object.name = "Unused rig"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def deformed(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(deps)
    return [mesh.matrix_world @ v.co for v in mesh.data.vertices]


def check_motion_fallbacks(directory):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    actor = bpy.context.object
    path = directory / "plain.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    project = {"model":str(path), "front":"auto", "refine":{}}
    report = {}
    scene, mover, motion = load_model(project,report)
    assert report["mode"] == "object" and report["notes"]
    project["refine"]["motion"] = "articulated"
    try:
        load_model(project)
    except ValueError as error:
        assert "two feet" in str(error)
    else:
        raise AssertionError("Strict limb motion silently fell back")

    bpy.ops.wm.open_mainfile(filepath=str(path))
    actor = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    actor.shape_key_add(name="Basis")
    shape = actor.shape_key_add(name="Stretch")
    for vert in shape.data:
        if vert.co.z > 0:
            vert.co.x += 1.
    for frame, value in ((1,0.),(9,1.),(17,0.)):
        shape.value = value
        shape.keyframe_insert(data_path="value", frame=frame)
    bpy.context.scene.frame_set(1)
    path = directory / "morph.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB")
    project = {"model":str(path), "front":"auto", "refine":{}}
    scene, mover, motion = load_model(project,report)
    assert report["mode"] == "source" and report["source"] in report["clips"]
    actor = next(o for o in scene.objects if o.type == "MESH")
    def shape_at(index):
        set_pose(scene,project,mover,motion,"running-right",index,8)
        inv = mover.matrix_world.inverted()
        return [inv @ p for p in deformed(actor)]
    assert max((a-b).length for a,b in zip(shape_at(0),shape_at(4))) > .12


def check_silhouette_fit():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("Diagonal")
    vertices = np.array([(0, 0, 0), (2, 0.5, 2), (1, -0.5, 1.2)])
    mesh.from_pydata(vertices.tolist(), [], [(0, 1, 2)])
    obj = bpy.data.objects.new("Diagonal", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (1, 2, 3)
    bpy.context.view_layer.update()
    axes = np.array([[1, 0, -1], [0, 1, 0]], dtype=float)
    projected = (vertices + np.array(obj.location)) @ axes.T
    low, high = np.full(2, np.inf), np.full(2, -np.inf)
    extend_silhouette(axes, low, high)
    np.testing.assert_allclose(low, projected.min(axis=0), atol=1e-6)
    np.testing.assert_allclose(high, projected.max(axis=0), atol=1e-6)
    box_width = np.ptp([np.asarray(point) @ axes[0] for point in bounds()])
    assert high[0] - low[0] < 0.1 * box_width


def main():
    check_silhouette_fit()
    directory = Path(sys.argv[-2])
    bpy.ops.wm.open_mainfile(filepath=str(directory / "mechanic/actor.blend"))
    scene = bpy.context.scene
    jaws = [obj for obj in scene.objects if obj.name.startswith("Gripper jaw L")]
    assert len(jaws) == 2

    def jaw_gap(frame):
        scene.frame_set(frame)
        return (jaws[0].location - jaws[1].location).length

    for frames in ((23, 24, 25, 26), (46, 47, 48, 49, 50, 51)):
        gaps = [jaw_gap(frame) for frame in frames]
        assert max(gaps) - min(gaps) > 0.05, "The visible gripper must articulate in both authored gestures"
    path = directory / "figure.blend"
    character(path)
    original = path.read_bytes()
    project = {"model":str(path),"refine":{"style":"gentle"}}
    scene, mover, rig = load_model(project)
    assert scene.objects["Unlabelled plate"].hide_render
    assert len(rig.bones) == 9 and rig.bones["head"][0].id_data.name != "Unused rig"
    actor = scene.objects["Anonymous figure"]
    assert all(abs(sum(v.weight for v in vert.groups)-1) < .0001 for vert in actor.data.vertices)
    set_pose(scene,project,mover,rig,"idle",0,6)
    rest = deformed(actor)
    hand = max(range(len(rest)),key=lambda i: rest[i].x)
    other_hand = min(range(len(rest)),key=lambda i: rest[i].x)
    set_pose(scene,project,mover,rig,"waving",2,4)
    wave = deformed(actor)
    assert wave[hand].z > rest[hand].z + .45, "waving hand did not rise"
    assert abs(wave[other_hand].z-rest[other_hand].z) < .25, "idle arm followed the wave"
    assert all(abs(v) < 6 for p in bounds() for v in p)
    assert path.read_bytes() == original
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    try:
        fit_surface(cube.data,cube.matrix_world)
    except ValueError as error:
        assert "two feet" in str(error)
    else:
        raise AssertionError("An unarticulated cube was accepted as a biped")

    # An animated source pivot must still move its mesh at render evaluation time.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.object.empty_add()
    pivot = bpy.context.object
    pivot.name = "Neck"
    for frame in (1, 8):
        pivot.keyframe_insert(data_path="rotation_euler", frame=frame)
    bpy.ops.mesh.primitive_cube_add(size=.5, location=(.6, 0, 0))
    bpy.context.object.parent = pivot
    bpy.ops.object.empty_add()
    bpy.context.object.name = "Unattached"
    path = directory / "animated-pivots.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    project = {"model": str(path), "refine": {}, "joints": {"head": "Neck"}}
    scene, mover, joints = load_model(project)
    obj = next(o for o in scene.objects if o.type == "MESH")
    set_pose(scene, project, mover, joints, "look-a", 4, 8)
    scene.frame_set(1)
    assert abs(joints.pivots["head"][0].rotation_euler.z) > .4
    assert deformed(obj)
    project["joints"]["head"] = "Unattached"
    try:
        load_model(project)
    except ValueError as error:
        assert "does not move visible geometry" in str(error)
    else:
        raise AssertionError("An unattached pivot was accepted")
    check_motion_fallbacks(directory)


if __name__ == "__main__":
    main()
