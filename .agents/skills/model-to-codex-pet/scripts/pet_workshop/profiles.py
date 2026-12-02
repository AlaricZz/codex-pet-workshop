"""Articulated motion in workshop coordinates, independent of Blender and the model."""

from math import cos, sin, tau

from .motion import pose

STYLES = ("balanced", "heavy", "agile", "gentle")
FINISHES = ("red", "dark-red", "gold", "steel", "graphite", "light", "cloth")
SURFACES = ("source", "painted-metal", "matte")


def articulated_pose(style, state, index, count):
    z, (pitch, roll, yaw), joints = pose(state, index, count, True)
    phase = tau * index / count
    s, c = sin(phase), cos(phase)
    heavy = style == "heavy"
    if state.startswith("running-"):
        yaw = (1 if state.endswith("right") else -1) * (65 if heavy else 72)
        pitch = {"heavy": 4, "gentle": 6, "agile": 12, "balanced": 8}[style]
        z = (.042 if heavy else .068) * (1 - cos(2 * phase)) / 2
        for side, sign in (("l", 1), ("r", -1)):
            stride = sign * s
            joints["leg_" + side] = ((19 if heavy else 29) * stride - 3, 0, 0)
            joints["shin_" + side] = ((10 if heavy else 14) + (18 if heavy else 29) * max(0, -stride), 0, 0)
            joints["arm_" + side] = (-(17 if heavy else 30) * stride, 0, 0)
            joints["forearm_" + side] = ((-18 if heavy else -39) + 8 * stride, 0, 0)
    elif state == "waving" and style == "balanced":
        # Keep the elbow out to the side so the palm clears a broad head.
        joints.update(arm_l=(-12, -77 + 5*c, 0), forearm_l=(-14, -44 + 14*c, 3*s))
    elif state == "waving" and heavy:
        joints.update(arm_l=(-51 + 5*c, -19, 4), forearm_l=(-49, -9 + 7*c, 4*s), head=(-3, 0, 5*c))
        pitch, roll, yaw = -2, -2, -9
    elif state == "waving" and style == "agile":
        joints.update(arm_l=(-55, -66 + 5*c, 0), forearm_l=(-37, -12 + 8*c, -13 + 6*s))
        pitch, roll, yaw = 3, -4, -13
    elif state == "waving" and style == "gentle":
        joints.update(arm_l=(-9, -93 + 4*c, 0), forearm_l=(-10, -39 + 19*c, -4*s))
        roll, yaw = -3 + 2*s, 3
    elif state == "jumping" and style == "balanced":
        lift = (0., .48, 1., .55, .05)[index]
        yaw = -14*lift
        joints.update(arm_l=(-10 - 16*lift, -13 - 27*lift, 0),
                      forearm_l=(-10 - 24*lift, -13*lift, 0),
                      arm_r=(-8 + 5*lift, 13 + 18*lift, 0),
                      forearm_r=(-12 - 27*lift, 5*lift, 0),
                      leg_r=(-16 - 39*lift, 0, 0), shin_r=(24 + 44*lift, 0, 0))
    elif state == "jumping" and heavy:
        z, pitch = z * .56, pitch * .55
    elif state == "jumping" and style == "agile":
        lift = (.16, .58, 1., .63, .20)[index]
        z = (-.13, .10, .34, .14, -.10)[index]
        pitch, roll, yaw = 11 - 10*lift, -4 - 6*lift, -17 - 16*lift
        joints.update(head=(-7 - 7*lift, 0, -6), arm_l=(-30 - 32*lift, -45 - 38*lift, -6),
                      forearm_l=(-41 + 14*lift, -7, -8), arm_r=(4 + 11*lift, 19 + 15*lift, 7),
                      forearm_r=(-35 + 6*lift, 5, 0), leg_r=(-36 - 47*lift, 3, -4),
                      shin_r=(51 + 40*lift, 0, 0), leg_l=(-26 + 31*lift, -3, 3),
                      shin_l=(46 + 4*lift, 0, 0))
    elif state == "jumping" and style == "gentle":
        lift = (.12, .54, 1., .62, .16)[index]
        joints.update(arm_l=(-18, -34 - 24*lift, 0), forearm_l=(-14, -12 - 17*lift, -3),
                      arm_r=(-4, 18 + 10*lift, 4), forearm_r=(-26, 10 + 9*lift, 2),
                      leg_l=(-19 - 17*lift, 0, 0), shin_l=(34 + 19*lift, 0, 0),
                      leg_r=(-14 - 7*lift, 0, 0), shin_r=(29 + 10*lift, 0, 0),
                      head=(-5 - 5*lift, 3, 8*lift))
        roll, yaw = -4 - 3*lift, 7 + 9*lift
    elif state == "waiting" and style == "gentle":
        roll, yaw, z = 3.6*s, 6*s, .015*(1-c)
        joints.update(head=(-5 + 2*c, 5*s, 14*s), forearm_l=(-14, -5 - 7*c, 0),
                      forearm_r=(-14, 5 + 7*c, 0))
    if heavy and state.startswith("look-"):
        x, y, rz = joints["head"]
        joints["head"] = (x * .67, y * .4, rz * .74)
        yaw *= 1.7
    elif heavy and state != "waving" and not state.startswith("running-"):
        joints = {key: tuple(v * .65 for v in value) for key, value in joints.items()}
        roll *= .6
    if style == "agile":
        for side, sign in (("l", 1), ("r", -1)):
            key = "arm_" + side
            x, y, rz = joints.get(key, (0, 0, 0))
            joints[key] = (x - 3, y, rz)
            if not state.startswith("running-") and state != "jumping":
                joints["leg_" + side] = (-6 - (3 if side == "l" else 0), 0, sign * 3)
                joints["shin_" + side] = (12, 0, 0)
    return z, (pitch, roll, yaw), joints
