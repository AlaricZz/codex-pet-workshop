"""Fit joints to the surface of an upright, separated-limb static mesh in Blender."""

import heapq
import math
from statistics import median

import bpy
from mathutils import Matrix, Vector, kdtree

FIT_ERROR = ("Could not identify two feet and two free arms on this static mesh. "
             "Use an upright A-pose with separated limbs, named object pivots, or a rigged model.")


def smooth(lo, hi, x):
    t = max(0., min(1., (x - lo) / (hi - lo)))
    return t*t*(3 - 2*t)


def components(graph, members):
    remaining = set(members)
    while remaining:
        start = remaining.pop()
        result, stack = {start}, [start]
        while stack:
            near = remaining.intersection(graph[stack.pop()])
            remaining.difference_update(near)
            result.update(near)
            stack.extend(near)
        yield result


def surface_distance(graph, seeds):
    dist = {i: 0. for i in seeds}
    queue = [(0., i) for i in seeds]
    heapq.heapify(queue)
    while queue:
        cost, i = heapq.heappop(queue)
        if cost > dist[i]:
            continue
        for j, length in graph[i].items():
            new = cost + length
            if new < dist.get(j, math.inf):
                dist[j] = new
                heapq.heappush(queue, (new, j))
    return dist


def welded_mesh(mesh, matrix):
    world = [matrix @ v.co for v in mesh.vertices]
    lo, hi = (Vector([fn(p[i] for p in world) for i in range(3)]) for fn in (min, max))
    height = hi.z - lo.z
    if height <= 1e-8:
        raise ValueError(FIT_ERROR)
    origin = Vector(((lo.x + hi.x)/2, (lo.y + hi.y)/2, lo.z))
    # Weld coincident UV seams in the graph only. The original mesh and UVs stay intact.
    points = [tuple(round(v, 5) for v in (p - origin) / height) for p in world]
    keys = {p: i for i, p in enumerate(dict.fromkeys(points))}
    verts = list(keys)
    indices = [keys[p] for p in points]
    graph = [{} for _ in verts]
    for edge in mesh.edges:
        a, b = (indices[i] for i in edge.vertices)
        if a != b:
            graph[a][b] = graph[b][a] = math.dist(verts[a], verts[b])
    return origin, height, verts, indices, graph


def body_sections(verts, graph, shell):
    def below(z):
        return list(components(graph, (i for i in shell if verts[i][2] < z)))

    def feet(parts):
        return [g for g in parts if min(verts[i][2] for i in g) < .08
                and max(verts[i][2] for i in g) > .12]

    # Find where the separate legs merge into the pelvis.
    separated = []
    for k in range(8, 29):
        z = k / 50
        legs = feet(below(z))
        if len(legs) == 2 and all(abs(median(verts[i][0] for i in g)) > .015 for g in legs):
            centers = [median(verts[i][0] for i in g) for g in legs]
            if min(centers) < 0 < max(centers):
                separated.append(z)
        elif separated:
            break
    if not separated:
        raise ValueError(FIT_ERROR)
    hip = min(.57, max(separated) + .065)
    # The neck is the narrowest populated horizontal slice above the shoulders.
    upper = []
    for k in range(31, 45):
        z = k / 50
        xs = sorted(abs(verts[i][0]) for i in shell if abs(verts[i][2] - z) < .018)
        if len(xs) >= 5:
            upper.append((xs[int(.90*(len(xs)-1))], z))
    if not upper:
        raise ValueError(FIT_ERROR)
    neck = min(upper)[1]
    branches = {}
    for k in range(round((neck - .06)*100), round(hip*100) - 3, -2):
        cut = k/100
        parts = below(cut)
        body = feet(parts)
        if len(body) != 1:
            continue
        for sign in (1, -1):
            choices = [g for g in parts if g is not body[0] and len(g) >= 5
                       and min(verts[i][2] for i in g) < cut - .045
                       and max(verts[i][2] for i in g) > cut - .045
                       and sign*median(verts[i][0] for i in g) > .10]
            if choices:
                branches[sign] = max(choices, key=len)
        if len(branches) == 2:
            break
        branches.clear()
    if len(branches) != 2:
        raise ValueError(FIT_ERROR)
    return hip, neck, cut, body[0], branches


def section_center(verts, ids, z):
    # A local slice also works with coarsely tessellated, non-uniform geometry.
    samples = sorted(ids, key=lambda i: abs(verts[i][2] - z))
    band = max(.019, abs(verts[samples[min(5, len(samples)-1)]][2] - z))
    close = [verts[i] for i in samples if abs(verts[i][2] - z) <= band]
    return (median(p[0] for p in close), median(p[1] for p in close), z)


def fit_surface(mesh, matrix):
    origin, height, verts, indices, graph = welded_mesh(mesh, matrix)
    shell = max(components(graph, range(len(verts))), key=len)
    hip, neck, cut, torso, branches = body_sections(verts, graph, shell)
    shoulder = min(neck-.034, cut+.072)
    anchors = {"trunk": ((0, 0, hip), (0, 0, neck)), "head": ((0, 0, neck), (0, 0, 1))}
    body_seeds = set(torso)
    arm_seeds = set.union(*branches.values())
    elbows = {}
    for sign, side in ((1, "l"), (-1, "r")):
        limb = branches[sign]
        wrist_z = min(verts[i][2] for i in limb) + .045
        elbow_z = .58 * shoulder + .42 * wrist_z
        elbows[sign] = elbow_z
        elbow = section_center(verts, limb, elbow_z)
        wrist = section_center(verts, limb, wrist_z)
        upper_x, upper_y, _ = section_center(verts, limb, cut)
        shoulder_point = (.66 * upper_x, upper_y, shoulder)
        anchors["arm_"+side] = (shoulder_point, elbow)
        anchors["forearm_"+side] = (elbow, wrist)
        half = [i for i in torso if sign*verts[i][0] > 0]
        if not half:
            raise ValueError(FIT_ERROR)
        knee = section_center(verts, half, hip * .52)
        anchors["leg_"+side] = ((knee[0]*.82, knee[1], hip), knee)
        anchors["shin_"+side] = (knee, section_center(verts, half, .035))
        body_seeds.update(i for i in shell if abs(verts[i][0]) < abs(shoulder_point[0])*.58)
        arm_seeds.update(i for i in shell if cut < verts[i][2] < shoulder-.025
                         and sign*verts[i][0] > abs(upper_x)*.94)
    body_seeds.update(i for i in shell if verts[i][2] > neck)
    da, db = surface_distance(graph, arm_seeds), surface_distance(graph, body_seeds)
    weights = {}
    for i in shell:
        x, _, z = verts[i]
        side = "l" if x >= 0 else "r"
        head = smooth(neck-.034, neck+.034, z)
        distance = da[i] + db[i]
        arm = (1-head)*smooth(0, 1, db[i]/distance) if distance else 0.
        rest = 1-head-arm
        pelvis = (1-smooth(.008,.06,abs(x)))*smooth(hip-.11,hip,z)
        leg = rest*(1-smooth(hip-.03,hip+.05,z))*(1-.8*pelvis)
        width = .002 + .05*smooth(hip-.12,hip,z)
        left = smooth(-width,width,x)
        elbow = elbows[1 if x >= 0 else -1]
        fore = 1-smooth(elbow-.032,elbow+.032,z)
        shin = 1-smooth(hip*.52-.032,hip*.52+.032,z)
        weights[i] = {"head":head, "trunk":rest-leg, "arm_"+side:arm*(1-fore),
                      "forearm_"+side:arm*fore, "leg_l":leg*(1-shin)*left,
                      "leg_r":leg*(1-shin)*(1-left), "shin_l":leg*shin*left,
                      "shin_r":leg*shin*(1-left)}
    if len(shell) < len(verts):
        tree = kdtree.KDTree(len(shell))
        for i in shell:
            tree.insert(verts[i], i)
        tree.balance()
        chest_y = [verts[i][1] for i in shell if abs(verts[i][0]) < .10
                   and hip < verts[i][2] < neck]
        mid_y = median(chest_y) if chest_y else None
        for island in components(graph, set(range(len(verts))) - shell):
            xs, ys, zs = (sorted(verts[i][axis] for i in island) for axis in range(3))
            # A detached shell behind or in front of the chest can sit closer to
            # an elbow than the spine. Attach that whole shell to the torso.
            central = xs[0] < -.025 and xs[-1] > .025
            # On a modular figure the entire head can be detached from the
            # largest body shell. Its nearest body vertices are then the collar.
            if central and zs[0] > shoulder-.035 and zs[-1] > .92 and median(zs) > neck-.025:
                weights.update(dict.fromkeys(island, {"head": 1.}))
                continue
            at_torso = hip-.10 < zs[0] < neck-.065 and zs[-1] > hip+.08
            outside = mid_y is not None and (ys[0] >= mid_y or ys[-1] <= mid_y)
            if central and at_torso and outside:
                weights.update(dict.fromkeys(island, {"trunk": 1.}))
                continue
            # The source supplies no skin weights for detached details. Vote
            # across each piece, so a seam beside an elbow cannot split a plate.
            votes = {}
            for i in sorted(island):
                _, nearest, _ = tree.find(verts[i])
                for joint, weight in weights[nearest].items():
                    votes[joint] = votes.get(joint, 0.) + weight
            owner = max(votes, key=votes.get)
            weights.update(dict.fromkeys(island, {owner: 1.}))
    joints = {name: tuple(origin + height*Vector(p) for p in ends) for name, ends in anchors.items()}
    return joints, [weights[i] for i in indices]


def skin_biped(actor, mover):
    if not actor.data.vertices or actor.modifiers or actor.data.shape_keys:
        raise ValueError("Static fitting needs a plain mesh; use an exported mesh or a rigged timeline.")
    matrix = actor.matrix_world.copy()
    anchors, weights = fit_surface(actor.data, matrix)
    skeleton = bpy.data.armatures.new("Workshop biped")
    armature = bpy.data.objects.new("Workshop biped", skeleton)
    bpy.context.scene.collection.objects.link(armature)
    armature.parent = mover
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail) in anchors.items():
        bone = skeleton.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if name != "trunk":
            parent = "trunk"
            if name.startswith("forearm_"):
                parent = "arm_" + name[-1]
            elif name.startswith("shin_"):
                parent = "leg_" + name[-1]
            bone.parent = skeleton.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    actor.data = actor.data.copy()
    actor.data.transform(matrix)
    actor.parent = armature
    actor.matrix_parent_inverse = Matrix.Identity(4)
    actor.matrix_basis = Matrix.Identity(4)
    modifier = actor.modifiers.new("Workshop skin", "ARMATURE")
    modifier.object = armature
    modifier.use_deform_preserve_volume = True
    if any(actor.vertex_groups.get(name) for name in anchors):
        raise ValueError("Mesh already has named skin groups. Supply its armature or an authored timeline.")
    groups = {name: actor.vertex_groups.new(name=name) for name in anchors}
    for i, influences in enumerate(weights):
        for name, weight in influences.items():
            if weight > .00001:
                groups[name].add([i], weight, "REPLACE")
    bpy.context.view_layer.update()
    return armature, {name:name for name in anchors if name != "trunk"}
