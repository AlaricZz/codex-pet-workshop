"""Recognize an upright, bilateral skeleton from its joint heads and parent graph."""

from itertools import combinations

from mathutils import Vector


def infer_biped(rig):
    children = {b.name: [child.name for child in b.children] for b in rig.pose.bones}
    pos = {b.name: rig.matrix_world @ b.head for b in rig.pose.bones}
    if len(pos) < 9:
        return {}
    height = max(p.z for p in pos.values()) - min(p.z for p in pos.values())
    if height < 1e-6:
        return {}
    matches = []
    for pelvis, branches in children.items():
        legs = []
        for hip in branches:
            knees = [n for n in children[hip] if pos[hip].z - pos[n].z > .09 * height]
            if len(knees) == 1:
                ankles = [n for n in children[knees[0]] if pos[knees[0]].z - pos[n].z > .09 * height]
                if len(ankles) == 1:
                    legs.append((hip, knees[0], ankles[0]))
        if len(legs) != 2:
            continue
        hip_a, hip_b = (pos[leg[0]] for leg in legs)
        lateral = hip_a - hip_b
        lateral.z = 0
        if not .04 * height < lateral.length < .55 * height or abs(hip_a.z - hip_b.z) > .10 * height:
            continue
        lateral.normalize()
        center = (hip_a + hip_b) * .5
        if abs((pos[pelvis] - center).dot(lateral)) > .08 * height:
            continue
        # Toe direction resolves the left/right ambiguity of an anonymous skeleton.
        # Without two agreeing feet, there is no evidence for its facing direction.
        feet = []
        for _, _, ankle in legs:
            hints = []
            for n in children[ankle]:
                direction = pos[n] - pos[ankle]
                direction.z = 0
                direction -= lateral * direction.dot(lateral)
                if direction.length > .025 * height:
                    hints.append(direction.normalized())
            if len(hints) == 1:
                feet.append(hints[0])
        if len(feet) != 2 or feet[0].dot(feet[1]) < .8:
            continue
        left = Vector((0, 0, 1)).cross(feet[0])
        sides = sorted(legs, key=lambda chain: (pos[chain[0]] - center).dot(left), reverse=True)
        # Walk only the central rising branch, never a hand, accessory or tail.
        trunks = [n for n in branches if n not in {leg[0] for leg in legs}
                  and pos[n].z > center.z and abs((pos[n]-center).dot(left)) < .1 * height]
        while len(trunks) == 1:
            chest = trunks[0]
            arms, middle = [], []
            for n in children[chest]:
                side = (pos[n] - center).dot(left)
                if abs(side) <= .08 * height:
                    if pos[n].z > pos[chest].z:
                        middle.append(n)
                elif pos[n].z > center.z + .20 * height:
                    elbows = [c for c in children[n] if (pos[c]-pos[n]).length > .065 * height]
                    if len(elbows) == 1:
                        arms.append((side, n, elbows[0]))
            if len(middle) == 1:
                for a,b in combinations(arms, 2):
                    if a[0]*b[0] >= 0 or abs(pos[a[1]].z-pos[b[1]].z) > .09 * height:
                        continue
                    head = middle[0]
                    if pos[head].z < (pos[a[1]].z + pos[b[1]].z)*.5:
                        continue
                    mapping = {"head": head}
                    for key, arm, leg in zip(("l","r"), sorted((a,b), reverse=True), sides):
                        mapping["arm_"+key], mapping["forearm_"+key] = arm[1:]
                        mapping["leg_"+key], mapping["shin_"+key] = leg[:2]
                    matches.append(mapping)
            trunks = middle
    return matches[0] if len(matches) == 1 else {}
