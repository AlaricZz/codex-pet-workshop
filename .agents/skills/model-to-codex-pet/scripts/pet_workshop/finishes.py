"""Optional material finishing and removal of presentation geometry in Blender memory."""

from fnmatch import fnmatchcase
from re import sub

from mathutils import Vector

PALETTE = {
    "red": ((.40, .016, .022), .52, .28),
    "dark-red": ((.23, .011, .018), .58, .33),
    "gold": ((.64, .345, .084), .72, .27),
    "steel": ((.20, .235, .255), .75, .32),
    "graphite": ((.054, .062, .071), .65, .32),
    "light": ((.63, .86, 1.), .12, .22),
}


def box(obj):
    points = [obj.matrix_world @ Vector(p) for p in obj.bound_box]
    return tuple(Vector([fn(p[i] for p in points) for i in range(3)]) for fn in (min, max))


def driving_armatures(obj):
    rigs = {m.object for m in obj.modifiers if m.type == "ARMATURE" and m.object and m.show_render}
    node = obj
    while node.parent is not None:
        if node.parent_type == "BONE" and node.parent.type == "ARMATURE":
            rigs.add(node.parent)
        node = node.parent
    return rigs


def remove_stage(objects, options):
    meshes = [o for o in objects if o.type == "MESH" and not o.hide_render]
    for pattern in options.get("exclude", ()):
        matched = [o for o in meshes if fnmatchcase(o.name, pattern)]
        if not matched:
            raise ValueError(f"No visible mesh matches refine.exclude pattern {pattern!r}.")
        for obj in matched:
            obj.hide_render = True
    meshes = [o for o in meshes if not o.hide_render]
    if len(meshes) < 2 or not options.get("remove_stage", True):
        return
    # Anything attached to a rig, including rigid bone-parented armor, belongs to the actor.
    boxes = {o: box(o) for o in meshes}
    protected = {o for o in meshes if driving_armatures(o)}
    if not protected:
        # A freestanding single character may have one or more flat display plates.
        for obj, (lo, hi) in boxes.items():
            extent = hi - lo
            if extent.z > .6 * max(extent.x, extent.y):
                protected.add(obj)
        if len(protected) != 1:
            return
    bottom = min(boxes[o][0].z for o in protected)
    height = max(boxes[o][1].z for o in protected) - bottom
    if height <= 0:
        return
    removed = []
    for obj in meshes:
        if obj in protected:
            continue
        lo, hi = boxes[obj]
        size = hi - lo
        if (hi.z <= bottom + .065 * height and size.z < .10 * height
                and min(size.x, size.y) > .34 * height):
            obj.hide_render = True
            removed.append(obj.name)
    if removed:
        print("Excluded display geometry: " + ", ".join(sorted(removed)), flush=True)


def auto_finish(mat, shader):
    # Keep authored textures and unfamiliar materials. Names are hints only in painted-metal mode.
    if any(shader.inputs[key].is_linked for key in ("Base Color", "Metallic", "Roughness", "Emission Color")):
        return None
    token = sub(r"[^a-z]", "", mat.name.lower())
    if token.startswith(("gold", "brass")) or token in {"face", "faceplate", "visortrim"}:
        return "gold"
    if token.startswith(("light", "led", "emissive")):
        return "light"
    if token.startswith(("steel", "silver", "chrome")):
        return "steel"
    if token.startswith(("iron", "graphite", "joint")):
        return "graphite"
    if token in {"pelvis", "foot", "feet", "boot", "boots"}:
        return "dark-red"
    red, green, blue, _ = shader.inputs["Base Color"].default_value
    if red > 2.5 * max(.02, green, blue):
        return "red" if red > .32 else "dark-red"
    if token in {"armor", "armour", "shell", "torso", "forearm", "leg", "legs", "legsdown",
                 "thigh", "shin", "gauntlet", "helmet", "material"}:
        return "red"
    return None


def finish_materials(objects, options):
    patterns = options.get("materials", {})
    surface = options.get("finish", "source")
    if not patterns and surface == "source":
        return
    materials = {slot.material for o in objects if o.type == "MESH" and not o.hide_render
                 for slot in o.material_slots if slot.material}
    used = set()
    for mat in materials:
        matches = [glob for glob in patterns if fnmatchcase(mat.name, glob)]
        if len(matches) > 1:
            raise ValueError(f"Overlapping material patterns for {mat.name}: {matches}")
        nodes = mat.node_tree.nodes if mat.node_tree else ()
        shader = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
        if shader is None:
            if matches:
                raise ValueError(f"Material {mat.name} needs a Principled BSDF for a finish override.")
            continue
        if matches:
            used.add(matches[0])
            finish = patterns[matches[0]]
        elif surface == "painted-metal":
            finish = auto_finish(mat, shader)
        else:
            finish = "cloth" if surface == "matte" else None
        if finish is None:
            continue
        if finish == "cloth":
            # Keep the artist's base color, normals, emission and opacity maps.
            values = {"Roughness": .97, "Metallic": 0., "Coat Weight": 0.}
        else:
            color, metallic, roughness = PALETTE[finish]
            values = {"Base Color": (*color, 1), "Metallic": metallic, "Roughness": roughness}
            if finish == "light":
                values.update({"Emission Color": (.55, .86, 1., 1), "Emission Strength": 2.})
            else:
                values.update({"Coat Weight": .2, "Coat Roughness": .22})
        for name, value in values.items():
            socket = shader.inputs[name]
            for link in list(socket.links):
                mat.node_tree.links.remove(link)
            socket.default_value = value
    if set(patterns) - used:
        raise ValueError("No visible material matches: " + ", ".join(sorted(set(patterns) - used)))
