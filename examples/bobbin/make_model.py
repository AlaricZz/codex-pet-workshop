"""Create Bobbin from geometric primitives and export its named pivot hierarchy.

blender -b --factory-startup -P examples/bobbin/make_model.py -- /path/to/bobbin.glb
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, hex_rgb, *, metal=0.0, roughness=0.36, glow=0.0):
    def linear(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    color = tuple(linear(hex_rgb[i : i + 2]) for i in (0, 2, 4)) + (1,)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = roughness
    if glow:
        shader.inputs["Emission Color"].default_value = color
        shader.inputs["Emission Strength"].default_value = glow
    return mat


mint = material("Seafoam enamel", "62c6b1", metal=0.22)
pale = material("Warm porcelain", "f1e7cc", metal=0.18)
petrol = material("Petrol chassis", "20444a", metal=0.42)
rubber = material("Rubber and bellows", "233236", roughness=0.66)
steel = material("Machined nickel", "a6c5c1", metal=0.72)
orange = material("Tangerine cable", "f08443", roughness=0.42)
glass = material("Smoked face glass", "102b32", metal=0.12, roughness=0.24)
light = material("Phosphor optics", "8cffe4", glow=1.4)
amber = material("Signal lamp", "ffb05a", glow=0.55)


def node(name, xyz, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = xyz
    obj.empty_display_size = 0.06
    return obj


def solid(name, verts, faces, xyz, mat, parent, bevel=0):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=4, affect="EDGES")
    bm.normal_update()
    for face in bm.faces:
        face.smooth = max(abs(n) for n in face.normal) < 0.997
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = xyz
    mesh.materials.append(mat)
    return obj


def box(name, xyz, size, mat, parent, bevel=0.04):
    x, y, z = (n / 2 for n in size)
    verts = [
        (-x, -y, -z),
        (x, -y, -z),
        (x, y, -z),
        (-x, y, -z),
        (-x, -y, z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    ]
    faces = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return solid(name, verts, faces, xyz, mat, parent, min(bevel, 0.46 * min(size)))


def panel(name, xyz, size, radius, mat, parent):
    w, depth, h = size
    outline = []
    for x, z, start in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for j in range(7):
            angle = math.radians(start + j * 15)
            outline.append(
                (
                    x * (w / 2 - radius) + radius * math.cos(angle),
                    z * (h / 2 - radius) + radius * math.sin(angle),
                )
            )
    n = len(outline)
    verts = [(x, y, z) for y in (-depth / 2, depth / 2) for x, z in outline]
    faces = [tuple(range(n)), tuple(range(n, 2 * n))]
    faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
    return solid(name, verts, faces, xyz, mat, parent)


def drum(name, xyz, radius, depth, mat, parent, axis="Z", sides=32):
    lip = min(0.025, depth * 0.18, radius * 0.12)
    rings = [
        (radius - lip, -depth / 2),
        (radius, -depth / 2 + lip),
        (radius, depth / 2 - lip),
        (radius - lip, depth / 2),
    ]
    verts = [
        (r * math.cos(i * math.tau / sides), r * math.sin(i * math.tau / sides), z)
        for r, z in rings
        for i in range(sides)
    ]
    faces = [tuple(range(sides)), tuple(range(3 * sides, 4 * sides))]
    for band in range(3):
        for i in range(sides):
            a = band * sides + i
            b = band * sides + (i + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    obj = solid(name, verts, faces, xyz, mat, parent)
    if axis == "X":
        obj.rotation_euler.y = math.pi / 2
    if axis == "Y":
        obj.rotation_euler.x = math.pi / 2
    return obj


def bolt(name, x, y, z, parent):
    drum(name, (x, y, z), 0.036, 0.018, steel, parent, "Y", 12)
    slot = box(name + " slot", (x, y - 0.012, z), (0.039, 0.008, 0.009), petrol, parent, 0.002)
    slot.rotation_euler.y = math.radians(-32)


root = node("Bobbin", (0, 0, 0))
box("Pelvis", (0, 0.01, 0.99), (0.76, 0.48, 0.27), rubber, root, 0.10)
box("Service jacket", (0, 0, 1.46), (1.19, 0.73, 0.82), mint, root, 0.15)
box("Lower bumper", (0, -0.01, 1.10), (1.02, 0.67, 0.17), petrol, root, 0.08)
panel("Instrument cover", (0, -0.371, 1.47), (0.94, 0.05, 0.55), 0.11, pale, root)
panel("Dispatch grille", (-0.14, -0.409, 1.49), (0.52, 0.035, 0.32), 0.052, petrol, root)
for i in range(4):
    panel(
        "Grille louver", (-0.14, -0.435, 1.385 + i * 0.07), (0.40, 0.022, 0.025), 0.009, steel, root
    )
panel("Status inset", (0.29, -0.412, 1.49), (0.15, 0.032, 0.30), 0.044, rubber, root)
for j, mat in enumerate((amber, light, orange)):
    box("Status bar", (0.29, -0.435, 1.395 + j * 0.09), (0.086, 0.018, 0.032), mat, root, 0.008)
for x in (-0.39, 0.39):
    bolt("Cover screw", x, -0.40, 1.27, root)
drum("Neck bellows", (0, 0.015, 1.93), 0.235, 0.23, rubber, root)
drum("Neck collar", (0, 0.015, 1.88), 0.28, 0.066, steel, root)

# The bobbin carries an externally wound spool of orange repair cable.
box("Spool bracket", (0.36, 0.29, 1.73), (0.36, 0.36, 0.56), petrol, root, 0.05)
drum("Cable winding", (0.50, 0.42, 1.88), 0.30, 0.77, orange, root, "X")
for i in range(9):
    drum("Wound cable", (0.18 + i * 0.077, 0.42, 1.88), 0.311, 0.040, orange, root, "X")
for x in (0.09, 0.91):
    drum("Spool flange", (x, 0.42, 1.88), 0.374, 0.084, pale, root, "X")
drum("Spool hub", (0.968, 0.42, 1.88), 0.145, 0.051, petrol, root, "X")
drum("Axle cap", (0.999, 0.42, 1.88), 0.073, 0.023, orange, root, "X")

head = node("Head swivel", (0, 0, 1.99), root)
box("Monitor shell", (0, 0, 0.39), (1.40, 0.80, 0.88), pale, head, 0.19)
panel("Screen gasket", (0, -0.390, 0.39), (1.28, 0.10, 0.739), 0.18, petrol, head)
panel("Screen bezel", (0, -0.443, 0.39), (1.16, 0.052, 0.632), 0.144, mint, head)
panel("Curved visor", (0, -0.478, 0.39), (1.055, 0.050, 0.538), 0.117, glass, head)
for x in (-0.234, 0.234):
    panel("Optical bar", (x, -0.509, 0.414), (0.129, 0.023, 0.263), 0.062, light, head)
for i in range(3):
    panel(
        "Level indicator",
        (-0.39 + i * 0.067, -0.506, 0.206),
        (0.042, 0.012, 0.021),
        0.008,
        orange if i == 0 else petrol,
        head,
    )
for sign in (-1, 1):
    drum("Hinge ear", (sign * 0.694, -0.005, 0.394), 0.201, 0.097, mint, head, "X")
    drum("Hinge pin", (sign * 0.748, -0.005, 0.394), 0.09, 0.023, petrol, head, "X")
box("Aerial collar", (-0.423, 0.024, 0.845), (0.19, 0.18, 0.105), petrol, head, 0.025)
mast = box("Spring aerial", (-0.455, 0.024, 1.003), (0.039, 0.045, 0.236), steel, head, 0.013)
mast.rotation_euler.y = math.radians(-10)
panel("Aerial paddle", (-0.487, 0.024, 1.157), (0.168, 0.080, 0.162), 0.052, orange, head)
for i in range(3):
    box(
        "Roof channel", (0.176 + i * 0.102, 0.095, 0.831), (0.046, 0.32, 0.022), petrol, head, 0.010
    )

for sign, suffix in ((1, "L"), (-1, "R")):
    arm = node("Shoulder " + suffix, (sign * 0.68, 0, 1.67), root)
    drum("Bearing " + suffix, (0, 0, 0), 0.185, 0.19, petrol, arm, "X")
    drum("Shoulder cap " + suffix, (sign * 0.096, 0, 0), 0.13, 0.05, orange, arm, "X")
    box("Upper arm " + suffix, (sign * 0.015, 0, -0.201), (0.24, 0.30, 0.36), pale, arm, 0.067)
    fore = node("Elbow " + suffix, (sign * 0.022, 0, -0.391), arm)
    drum("Elbow hinge " + suffix, (0, 0, 0), 0.122, 0.23, steel, fore, "X")
    box("Gauntlet " + suffix, (0, -0.008, -0.155), (0.284, 0.324, 0.298), mint, fore, 0.064)
    box("Wrist seal " + suffix, (0, -0.008, -0.298), (0.212, 0.225, 0.095), rubber, fore, 0.037)
    box("Gripper block " + suffix, (0, -0.014, -0.353), (0.25, 0.22, 0.084), petrol, fore, 0.031)
    for side in (-1, 1):
        jaw = box(
            "Gripper jaw " + suffix,
            (side * 0.091, -0.024, -0.421),
            (0.066, 0.154, 0.145),
            orange,
            fore,
            0.02,
        )
        jaw.rotation_euler.y = side * math.radians(12)
    leg = node("Hip " + suffix, (sign * 0.295, 0, 1.003), root)
    drum("Hip bushing " + suffix, (0, 0, -0.025), 0.150, 0.22, petrol, leg, "X")
    box("Thigh shell " + suffix, (0, 0.004, -0.224), (0.34, 0.40, 0.355), pale, leg, 0.082)
    shin = node("Knee " + suffix, (0, 0, -0.421), leg)
    drum("Knee coupling " + suffix, (0, 0, 0), 0.144, 0.31, steel, shin, "X")
    panel("Kneepad " + suffix, (0, -0.176, 0.004), (0.268, 0.116, 0.176), 0.068, orange, shin)
    box("Shin sleeve " + suffix, (0, 0.002, -0.168), (0.289, 0.32, 0.262), mint, shin, 0.063)
    box("Ankle seal " + suffix, (0, 0, -0.308), (0.226, 0.25, 0.125), rubber, shin, 0.044)
    box("Boot " + suffix, (0, -0.076, -0.397), (0.40, 0.56, 0.199), pale, shin, 0.065)
    box("Tread " + suffix, (0, -0.077, -0.485), (0.412, 0.576, 0.085), petrol, shin, 0.030)
    for x in (-0.105, 0.105):
        box("Toe cleat " + suffix, (x, -0.348, -0.391), (0.048, 0.017, 0.071), steel, shin, 0.008)

target = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
target.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=str(target),
    export_format="GLB",
    export_animations=False,
    export_copyright="Bobbin (c) 2026 AlaricZz. CC BY 4.0 https://creativecommons.org/licenses/by/4.0/",
    export_cameras=False,
    export_lights=False,
    export_yup=True,
)
print(f"Exported the original Bobbin model to {target.name}")
