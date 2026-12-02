"""Bind reusable motion to source pose bones, mechanical pivots or a fitted biped."""

import math

import bpy
from mathutils import Euler, Matrix

from .biped import skin_biped
from .finishes import driving_armatures
from .profiles import articulated_pose
from .rig_geometry import infer_biped
from .rig_names import match_roles


def quaternion(angles):
    return Euler(tuple(math.radians(a) for a in angles)).to_quaternion()


def enough(roles):
    return "head" in roles and any(k in roles for k in ("arm_l", "arm_r", "leg_l", "leg_r"))


def choose_armature(rigs, options):
    requested = options.get("armature")
    if requested:
        rigs = [rig for rig in rigs if rig.name == requested]
        if not rigs:
            raise ValueError(f"Missing visible armature {requested!r}.")
    overrides = options.get("bones", {})
    rigs = [rig for rig in rigs if all(name in rig.pose.bones for name in overrides.values())]
    if not rigs:
        raise ValueError("No armature contains the requested bones. Check refine.bones and refine.armature.")
    candidates = []
    for rig in rigs:
        parents = {b.name: b.parent.name if b.parent else None for b in rig.pose.bones}
        roles, conflicts = match_roles(parents, overrides, parents=parents)
        inferred = False
        if not conflicts and not overrides and not enough(roles):
            inferred_roles = infer_biped(rig)
            if inferred_roles and all(inferred_roles.get(k) == v for k, v in roles.items()):
                roles, inferred = inferred_roles, True
        candidates.append((len(roles) + len(conflicts), rig, roles, conflicts, inferred))
    score = max(item[0] for item in candidates)
    best = [item for item in candidates if item[0] == score]
    if len(best) > 1:
        raise ValueError("Multiple candidate armatures. Set refine.armature to one of: " +
                         ", ".join(sorted(item[1].name for item in best)))
    _, rig, roles, conflicts, inferred = best[0]
    if conflicts:
        raise ValueError(f"Ambiguous bone names {conflicts}. Choose exact names in refine.bones.")
    if not enough(roles):
        raise ValueError("Could not match a head and limbs. Map roles to exact names in refine.bones "
                         "or use an authored timeline. Found: " + ", ".join(sorted(roles)))
    if not overrides:
        required = {"head", "arm_l", "arm_r", "leg_l", "leg_r"}
        if missing := sorted(required - roles.keys()):
            raise ValueError("Automatic humanoid motion needs both arms, both legs and a head. "
                             "Map refine.bones or use an authored timeline. Missing: " + ", ".join(missing))
        points = {role: rig.matrix_world @ rig.pose.bones[roles[role]].head for role in required}
        shoulders = (points["arm_l"] + points["arm_r"]) / 2
        hips = (points["leg_l"] + points["leg_r"]) / 2
        spine = shoulders - hips
        if spine.z <= .45 * spine.length or points["head"].z <= hips.z:
            raise ValueError("The detected skeleton is not an upright biped. "
                             "Supply an upright source pose, an explicit bone map or a timeline.")
    return rig, roles, inferred


def align_front(normal, positions, report):
    pairs = []
    for part in ("arm", "leg"):
        if part+"_l" in positions and part+"_r" in positions:
            across = positions[part+"_l"] - positions[part+"_r"]
            across.z = 0
            if across.length > .01:
                pairs.append(across.normalized())
    if not pairs or (len(pairs) == 2 and pairs[0].dot(pairs[1]) < .65):
        return
    across = sum(pairs[1:], pairs[0].copy())
    angle = -math.atan2(across.y, across.x)
    if abs(math.degrees(angle)) >= 2:
        normal.matrix_basis = Matrix.Rotation(angle, 4, "Z") @ normal.matrix_basis
        bpy.context.view_layer.update()
    else:
        angle = 0.
    report["front"] = f"Paired joints, {math.degrees(angle):.1f} degrees of correction"


class Articulation:
    def __init__(self, style, *, rig=None, bones=None, pivots=None):
        self.style = style
        self.pivots = pivots or {}
        self.bones = {}
        self.lower = {}
        positions = {}
        if rig is not None:
            for role, name in bones.items():
                bone = rig.pose.bones[name]
                if any(not c.mute and c.influence > 0 for c in bone.constraints):
                    raise ValueError(f"Pose bone {name} is constrained. Use a baked deform rig or a timeline.")
                axes = (rig.matrix_world @ bone.matrix).to_quaternion().normalized()
                base = bone.matrix_basis.to_quaternion().normalized()
                bone.rotation_mode = "QUATERNION"
                bone.rotation_quaternion = base
                self.bones[role] = bone, base, axes
                positions[role] = rig.matrix_world @ bone.head
        else:
            positions = {role: obj.matrix_world.translation.copy()
                         for role, (obj, _, _) in self.pivots.items()}
        # Lower an exported A/T-pose relative to its own elbow direction.
        for side, sign in (("l", 1), ("r", -1)):
            arm, elbow = "arm_" + side, "forearm_" + side
            if arm in positions and elbow in positions:
                vector = positions[elbow] - positions[arm]
                spread = math.degrees(math.atan2(sign*vector.x, -vector.z))
                target = {"heavy": 28, "gentle": 43, "balanced": 25, "agile": 22}[style]
                self.lower[arm] = sign*min(85, max(0, spread-target))

    def apply(self, mover, state, index, count):
        z, rotation, angles = articulated_pose(self.style, state, index, count)
        mover.location.z = z
        mover.rotation_euler = tuple(math.radians(v) for v in rotation)
        for role, bias in self.lower.items():
            x, y, rz = angles.get(role, (0, 0, 0))
            angles[role] = x, y+bias, rz
        self.rotate(angles)

    def rotate(self, angles):
        for role, (bone, base, axes) in self.bones.items():
            delta = quaternion(angles.get(role, (0, 0, 0)))
            bone.rotation_quaternion = base @ axes.inverted() @ delta @ axes
        for role, (obj, base, axes) in self.pivots.items():
            delta = axes.inverted() @ quaternion(angles.get(role, (0, 0, 0))) @ axes
            obj.matrix_basis = base @ delta.to_matrix().to_4x4()


def bind(project, mover, normal, visible, pivots, wrapped, report):
    options = project["refine"]
    style = options.get("style", "balanced")
    if wrapped and not pivots:
        raise ValueError("For an instanced assembly, supply object joints or an authored timeline.")
    meshes = [o for o in visible if o.type == "MESH" and not o.hide_render]
    rigs = {rig for obj in meshes for rig in driving_armatures(obj)}
    auto_front = project.get("front") == "auto" and not wrapped
    if not pivots and not rigs and "bones" not in options and "armature" not in options:
        objects = {o.name: o for o in visible if o.type == "EMPTY"}
        names, conflicts = match_roles(objects, pivots=True)
        if conflicts:
            raise ValueError(f"Ambiguous object pivots {conflicts}. Choose exact names in project.joints.")
        if enough(names):
            for role, name in names.items():
                obj = objects[name]
                pivots[role] = (obj, obj.matrix_basis.copy(), obj.matrix_world.to_quaternion().normalized())
    if pivots:
        if auto_front:
            align_front(normal, {k: o.matrix_world.translation.copy() for k,(o,_,_) in pivots.items()}, report)
            pivots = {k: (o, base, o.matrix_world.to_quaternion().normalized()) for k,(o,base,_) in pivots.items()}
        roles = {k:o.name for k,(o,_,_) in pivots.items()}
        result = Articulation(style, pivots=pivots)
        source = "mapped object pivots" if project.get("joints") else "detected object pivots"
    elif rigs or "bones" in options or "armature" in options:
        rig, roles, inferred = choose_armature(rigs, options)
        if auto_front:
            align_front(normal, {k:rig.matrix_world @ rig.pose.bones[n].head for k,n in roles.items()}, report)
        result = Articulation(style, rig=rig, bones=roles)
        source = ("bilateral skeleton " if inferred else "source armature ") + rig.name
    else:
        if len(meshes) != 1:
            raise ValueError("Static fitting needs a single character mesh. For multipart models "
                             "use named pivots, project.joints or an authored timeline.")
        rig, roles = skin_biped(meshes[0], mover)
        result = Articulation(style, rig=rig, bones=roles)
        source = "fitted static biped"
    report.update(mode="articulated", source=source, roles=dict(roles))
    print(f"Articulation: {source}; {style}; {len(roles)} roles ({', '.join(sorted(roles))})", flush=True)
    bpy.context.view_layer.update()
    return result
