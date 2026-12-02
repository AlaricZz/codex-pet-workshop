"""Refresh the public demo using a validated Bobbin ZIP. Run from a checkout."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pet_workshop.atlas import read_archive
from pet_workshop.layout import CELL, ROWS, cell_box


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
    data = {"cell": CELL, "rows": dict(ROWS)}
    (dest / "layout.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
