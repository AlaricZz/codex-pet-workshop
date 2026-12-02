"""Measure actual playback cells and export a contact sheet without rerendering."""

import hashlib
import os
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .atlas import read_archive
from .layout import CELL, ROWS, cell_box

VISIBLE_ALPHA = 64
POSES = (
    ("idle", 0), ("idle", 3), ("waving", 2), ("jumping", 2),
    ("running-left", 2), ("running-right", 2), ("running", 2), ("review", 2),
    ("waiting", 3), ("failed", 3), ("look-b", 4), ("look-a", 4),
)


def pose_sheet(sheet, output):
    width, height = CELL
    board = Image.new("RGB", (4 * (width + 8) + 8, 3 * (height + 28) + 8), "#172a30")
    draw = ImageDraw.Draw(board)
    rows = {state: row for row, (state, _) in enumerate(ROWS)}
    for slot, (state, index) in enumerate(POSES):
        x = 8 + slot % 4 * (width + 8)
        y = 8 + slot // 4 * (height + 28)
        tile = sheet.crop(cell_box(rows[state], index))
        draw.rectangle((x, y, x + width - 1, y + height - 1), fill="#3c4a56")
        board.paste(tile, (x, y), tile.getchannel("A"))
        draw.text((x, y + height + 3), f"{state}/{index:02d}", fill="#f1f4ed")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "poses.png"
        board.save(candidate)
        os.replace(candidate, output)


def audit_archive(archive, output=None):
    if output and (output.suffix.lower() != ".png" or output.resolve() == archive.resolve()):
        raise ValueError("Choose a .png sheet path different from the input archive.")
    meta, sheet = read_archive(archive)
    threshold = [0] * VISIBLE_ALPHA + [255] * (256 - VISIBLE_ALPHA)
    rows = {}
    width, height = CELL
    edges = {}
    union = Image.new("L", CELL)
    with sheet:
        for row, (state, count) in enumerate(ROWS):
            digests, areas = set(), []
            for index in range(count):
                tile = sheet.crop(cell_box(row, index))
                digests.add(hashlib.sha256(tile.tobytes()).digest())
                alpha = tile.getchannel("A")
                left, top, right, bottom = alpha.getbbox()
                for side, gap in zip(("left", "top", "right", "bottom"),
                                     (left, top, width - right, height - bottom)):
                    if side not in edges or gap < edges[side]["px"]:
                        edges[side] = dict(px=gap, state=state, frame=index)
                mask = alpha.point(threshold)
                union.paste(255, mask=mask)
                areas.append(mask.histogram()[255])
                if index == 0:
                    visible = mask.getbbox() or (0, 0, 0, 0)
                    first_size = [visible[2] - visible[0], visible[3] - visible[1]]
            rows[state] = dict(frames=count, distinct_frames=len(digests), first_size_px=first_size,
                               first_visible_pixels=areas[0], visible_pixels_range=[min(areas), max(areas)])
        if output:
            pose_sheet(sheet, output)
    return dict(id=meta["id"], cell_size_px=list(CELL), visible_alpha_min=VISIBLE_ALPHA,
                playback_frames=sum(n for _, n in ROWS), idle_size_px=rows["idle"]["first_size_px"],
                visible_union_bbox=union.getbbox(), min_margin_px=min(e["px"] for e in edges.values()),
                closest_to_edge=edges, rows=rows)
