"""Match common exported humanoid bones and rigid object pivots."""

import re

_LIMBS = {
    "arm": ("upperarm", "arm"),
    "forearm": ("forearm", "lowerarm"),
    "leg": ("thigh", "upleg", "upperleg"),
    "shin": ("shin", "calf", "lowerleg", "leg"),
}
_PIVOTS = {"arm": "shoulder", "forearm": "elbow", "leg": "hip", "shin": "knee"}


def identify(name, *, pivots=False):
    # glTF exports often append a numeric node index. Ignore namespaces, ends and twist bones.
    name = re.sub(r"_\d+$", "", name.rsplit(":", 1)[-1]).casefold()
    key = re.sub(r"[^a-z0-9]", "", name)
    key = re.sub(r"^(mixamorig\d*|basehuman|bip00?1|def)", "", key)
    if key == "head" or (pivots and key == "headswivel"):
        return "head"
    for role, aliases in _LIMBS.items():
        parts = (*aliases, _PIVOTS[role]) if pivots else aliases
        for side, long_side in (("l", "left"), ("r", "right")):
            for part in parts:
                if key in (part + side, side + part, part + long_side, long_side + part):
                    return role + "_" + side
    return None


def chain_roles(parents):
    """Resolve generic arm/leg/neck joint chains by ancestry, independent of numbering."""
    groups = {}
    for name in parents:
        local = name.rsplit(":", 1)[-1]
        words = re.findall(r"[a-z]+|[0-9]+", re.sub(r"([a-z])([A-Z])", r"\1_\2", local).lower())
        segment = next((s for s in ("arm", "leg", "neck") if s in words), None)
        if not segment or ("joint" not in words and not any(w.isdigit() for w in words)):
            continue
        if any(w in words for w in ("twist", "roll", "end", "helper", "ik", "upper", "lower")):
            continue
        sides = {s for s, word in (("l","left"),("r","right")) if s in words or word in words}
        if segment == "neck" and not sides:
            key = (segment, "")
        elif segment != "neck" and len(sides) == 1:
            key = (segment, sides.pop())
        else:
            continue
        groups.setdefault(key, set()).add(name)
    result, numbered = {}, set()
    for (segment, side), group in groups.items():
        roots = [n for n in group if parents[n] not in group]
        if len(roots) != 1:
            continue
        chain = roots
        while len(chain) < len(group):
            children = [n for n in group if parents[n] == chain[-1]]
            if len(children) != 1:
                break
            chain.append(children[0])
        if len(chain) != len(group):
            continue
        if segment == "neck" and len(chain) >= 2:
            result["head"] = chain[-1]
        elif segment in ("arm", "leg") and len(chain) >= 3:
            second = "forearm" if segment == "arm" else "shin"
            result[segment + "_" + side], result[second + "_" + side] = chain[:2]
        else:
            continue
        numbered.update(chain)
    return result, numbered


def match_roles(names, overrides=None, *, pivots=False, parents=None):
    overrides = overrides or {}
    names = set(names)
    missing = set(overrides.values()) - names
    if missing:
        raise ValueError("Missing named bones: " + ", ".join(sorted(missing)))
    roles = dict(overrides)
    choices = {}
    chains, numbered = chain_roles(parents) if parents else ({}, set())
    for name in sorted(names - set(overrides.values()) - numbered):
        role = identify(name, pivots=pivots)
        if role and role not in overrides:
            choices.setdefault(role, []).append(name)
    # Ambiguities are surfaced for the chosen armature; never choose by iteration order.
    conflicts = {}
    for role, candidates in choices.items():
        deform = [n for n in candidates if n.rsplit(":", 1)[-1].lower().startswith("def-")]
        preferred = deform or candidates
        if len(preferred) == 1:
            roles[role] = preferred[0]
        else:
            conflicts[role] = preferred
    for role, name in chains.items():
        if role not in roles and role not in conflicts and name not in roles.values():
            roles[role] = name
    return roles, conflicts
