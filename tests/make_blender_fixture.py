"""Create equivalent direct and instanced Blender scenes with two held poses."""

import sys
from pathlib import Path

import bpy

folder = Path(sys.argv[sys.argv.index("--") + 1])
for variant in ("direct", "instanced"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_cube_add(size=1)
    body = bpy.context.object
    body.scale = (0.8, 0.55, 1.1)
    actor = body
    if variant == "instanced":
        parts = bpy.data.collections.new("Parts")
        parts.objects.link(body)
        for collection in list(body.users_collection):
            if collection != parts:
                collection.objects.unlink(body)
        sub = bpy.data.objects.new("Subassembly", None)
        sub.instance_type = "COLLECTION"
        sub.instance_collection = parts
        assembly = bpy.data.collections.new("Assembly")
        assembly.objects.link(sub)
        actor = bpy.data.objects.new("Pet", None)
        scene.collection.objects.link(actor)
        actor.instance_type = "COLLECTION"
        actor.instance_collection = assembly
        # A viewport helper in an excluded layer must have no effect on framing.
        hidden = bpy.data.collections.new("Helpers")
        scene.collection.children.link(hidden)
        helper = bpy.data.objects.new("Helper", body.data)
        hidden.objects.link(helper)
        helper.location.x = 300
        bpy.context.view_layer.layer_collection.children[hidden.name].exclude = True
    for frame, x in [(1, -0.35), (8, 0.35)]:
        actor.location.x = x
        actor.keyframe_insert(data_path="location", frame=frame)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (variant + ".blend")))
