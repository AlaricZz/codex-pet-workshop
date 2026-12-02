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


def frames():
    for row, (state, count) in enumerate(ROWS):
        for index in range(count):
            yield row, state, index, count


def frame_name(state, index):
    return f"{state}/{index:02d}.png"


def cell_box(row, column):
    x, y = column * CELL[0], row * CELL[1]
    return x, y, x + CELL[0], y + CELL[1]
