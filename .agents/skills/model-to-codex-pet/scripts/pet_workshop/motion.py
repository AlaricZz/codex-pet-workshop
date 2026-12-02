"""Procedural motion in camera-facing coordinates. Angles are degrees.

Models stand upright on Z, face -Y and have their left side at +X after normalization.
The renderer converts these rotations into each pivot's own rest axes.
"""

from math import cos, sin, tau


def pose(state, index, count, has_head):
    phase = tau * index / count
    s, c = sin(phase), cos(phase)
    z, roll, pitch, yaw = 0.0, 0.0, 0.0, 0.0
    joints = {}

    if state.startswith("look-"):
        step = index + (8 if state == "look-b" else 0)
        dx, up = sin(tau * step / 16), cos(tau * step / 16)
        if has_head:
            pitch, yaw = -3 * up, 5 * dx
            joints["head"] = (-23 * up, -3 * dx, 38 * dx)
        else:
            pitch, yaw = -19 * up, 36 * dx
    elif state == "idle":
        z, roll = 0.012 * (1 - c), 1.2 * s
        joints["head"] = (-2 + 2.8 * s, 2 * c, 5 * s)
        joints["forearm_l"] = (-8 + 3 * s, 0, 0)
    elif state.startswith("running-"):
        direction = 1 if state.endswith("right") else -1
        z, pitch, yaw = 0.065 * abs(s), 8 + 1.5 * c, direction * (68 + 3 * s)
        roll = 2.5 * c
        joints["head"] = (-5, 0, -direction * 7)
        for side, sign in (("l", 1), ("r", -1)):
            step = sign * s
            joints["leg_" + side] = (32 * step, 0, 0)
            joints["shin_" + side] = (-max(0, 22 * step + 14 * sign * c), 0, 0)
            joints["arm_" + side] = (-31 * step, -sign * 6, 0)
            joints["forearm_" + side] = (-21 + 9 * step, 0, 0)
    elif state == "waving":
        pitch, roll, yaw = -3, -3 + 3 * s, 5 * c
        joints["head"] = (-5, -6, 8)
        joints["arm_l"] = (-15, -113 + 7 * c, 0)
        joints["forearm_l"] = (0, -29 + 23 * c, 0)
    elif state == "jumping":
        height = (0.0, 0.13, 0.37, 0.19, 0.015)[index]
        tuck = (16, 8, 31, 18, 12)[index]
        z, pitch = height, (9, -5, -9, -3, 7)[index]
        for side, sign in (("l", 1), ("r", -1)):
            joints["leg_" + side] = (-tuck, 0, 0)
            joints["shin_" + side] = (tuck * 1.5, 0, 0)
            joints["arm_" + side] = (-8, -sign * (13 + height * 133), 0)
        joints["head"] = (-9, 0, 0)
    elif state == "failed":
        dip = (0.22, 0.75, 1.0, 0.94, 0.82, 0.65, 0.43, 0.17)[index]
        pitch, roll, z = 9 * dip, -8 * dip, -0.09 * dip
        joints["head"] = (21 * dip, -6, 3 * s)
        joints["arm_r"] = (-31 * dip, 9, 0)
        joints["forearm_r"] = (-67 * dip, 0, 0)
    elif state == "waiting":
        roll, yaw = 2.6 * s, -8 + 4 * c
        joints["head"] = (-6 + 4 * c, -8, -19 + 8 * s)
        joints["arm_l"] = (-9, -15, 0)
        joints["forearm_l"] = (-36 + 9 * c, 0, 0)
    elif state == "running":
        z, pitch, yaw = 0.015 * (1 - c), 6 + 2 * s, 5 * c
        joints["head"] = (8 + 4 * c, 0, 5 * s)
        for side, sign in (("l", 1), ("r", -1)):
            joints["arm_" + side] = (-34 + 12 * sign * s, -sign * 9, -sign * 8)
            joints["forearm_" + side] = (-41 + 15 * sign * c, 0, 0)
    elif state == "review":
        pitch, roll, yaw = 3 + 2 * s, -3, 8 * c
        joints["head"] = (12 + 5 * c, -5 + 3 * s, 16 + 10 * s)
        joints["arm_l"] = (-28, -15, -7)
        joints["forearm_l"] = (-53 + 6 * c, 0, 0)
    else:
        raise ValueError(f"Unknown motion: {state}")
    return z, (pitch, roll, yaw), joints
