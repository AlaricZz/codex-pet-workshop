"""The desktop v2 atlas, in playback order. No application assets are needed."""

CELL = (192, 208)
COLUMNS = 8
ROWS = (
    ("idle", 6),
    ("running-right", 8),
    ("running-left", 8),
    ("waving", 4),
    ("jumping", 5),
    ("failed", 8),
    ("waiting", 6),
    ("running", 6),
    ("review", 6),
    ("look-a", 8),
    ("look-b", 8),
)
SIZE = (COLUMNS * CELL[0], len(ROWS) * CELL[1])
OPTIONAL_IDLE_CELL = (0, 6)
PROOF = (
    ("idle", 0, "Front / idle"),
    ("waving", 2, "Wave"),
    ("look-b", 4, "Look left"),
    ("look-a", 4, "Look right"),
)


def frames():
    for row, (state, count) in enumerate(ROWS):
        for index in range(count):
            yield row, state, index, count


def frame_groups(timeline=None, *, proof=False):
    """Group destinations that use the same authored Blender frame, in atlas order."""
    selected = {(state, index) for state, index, _ in PROOF} if proof else None
    groups = {}
    for frame in frames():
        _, state, index, _ = frame
        slot = (state, index)
        if selected is not None and slot not in selected:
            continue
        key = timeline[state][index] if timeline is not None else slot
        groups.setdefault(key, []).append(frame)
    return list(groups.values())


def frame_name(state, index):
    return f"{state}/{index:02d}.png"


def cell_box(row, column):
    x, y = column * CELL[0], row * CELL[1]
    return x, y, x + CELL[0], y + CELL[1]
