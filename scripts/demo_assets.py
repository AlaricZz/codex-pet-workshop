"""Refresh the public demo using a validated Bobbin ZIP. Run from a checkout."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/model-to-codex-pet/scripts"))

from pet_workshop.atlas import make_preview, read_archive
from pet_workshop.layout import CELL, NEUTRAL_LOOK_CELL, ROWS, cell_box


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    meta, sheet = read_archive(args.archive)
    if meta["id"] != "bobbin":
        parser.error("Supply the original Bobbin example package.")
    dest = ROOT / "docs" / "demo"
    dest.mkdir(exist_ok=True)
    sheet.save(dest / "bobbin.webp", quality=86, method=6, alpha_quality=100)
    frame = sheet.crop(cell_box(3, 2))
    frame.thumbnail((96, 96))
    frame.save(dest / "bobbin-icon.png")
    neutral = sheet.crop(cell_box(*NEUTRAL_LOOK_CELL)).getchannel("A")
    data = {"cell": CELL, "rows": dict(ROWS), "neutralColumn": NEUTRAL_LOOK_CELL[1] if neutral.getbbox() else 0}
    (dest / "layout.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    make_preview(args.archive, dest.parent / "bobbin.gif")


if __name__ == "__main__":
    main()
