"""Assemble and check installable v2 pet archives."""

import io
import json
import os
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from PIL import Image, ImageDraw

from .config import check_metadata, manifest
from .layout import (
    CELL, COLUMNS, OPTIONAL_IDLE_CELL, PROOF, ROWS, SIZE, cell_box, frame_groups, frame_name,
)
from .sampling import reduce_frame

MAX_SHEET = 20 * 1024 * 1024


def validate_image(image, *, visibility_warnings=None):
    if image.size != SIZE or image.mode != "RGBA":
        raise ValueError(
            f"Expected a transparent RGBA v2 sheet at {SIZE}, got {image.size} {image.mode}."
        )
    alpha = image.getchannel("A")
    for row, (state, count) in enumerate(ROWS):
        faint, tiny = [], []
        for col in range(COLUMNS):
            cell = alpha.crop(cell_box(row, col))
            minimum, maximum = cell.getextrema()
            occupied = maximum > 0
            if (row, col) != OPTIONAL_IDLE_CELL and occupied != (col < count):
                problem = "empty required frame" if col < count else "nonempty unused cell"
                raise ValueError(f"{state}/{col:02d}: {problem}.")
            if minimum == 255:
                raise ValueError(f"{state}/{col:02d}: the frame needs a transparent background.")
            if occupied and visibility_warnings is not None:
                if maximum < 32:
                    faint.append(col)
                elif sum(cell.histogram()[32:]) < 16:
                    tiny.append(col)
        if visibility_warnings is not None:
            for indices, reason in (
                (faint, "nearly transparent (peak alpha below 32/255)"),
                (tiny, "tiny silhouette (fewer than 16 pixels at alpha 32/255 or higher)"),
            ):
                if indices:
                    cells = ", ".join(f"{i:02d}" for i in indices)
                    visibility_warnings.append(f"{state} [{cells}]: {reason}.")


def rendered_images(directory, groups):
    for group in groups:
        _, state, col, _ = group[0]
        path = directory / frame_name(state, col)
        with Image.open(path) as source:
            if (
                source.mode != "RGBA"
                or source.width < CELL[0]
                or source.width * CELL[1] != source.height * CELL[0]
            ):
                raise ValueError(
                    f"{path}: expected transparent RGBA frames with aspect 192:208, at native size or larger."
                )
            frame = reduce_frame(source)
        yield group, frame


def assemble(directory, groups=None):
    atlas = Image.new("RGBA", SIZE)
    for group, frame in rendered_images(directory, frame_groups() if groups is None else groups):
        for row, _, col, _ in group:
            atlas.paste(frame, cell_box(row, col)[:2])
    validate_image(atlas)
    return atlas


def safe_relative(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("Expected a relative archive path.")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or ":" in value:
        raise ValueError(f"Unsafe archive path: {value}")
    return path


def read_archive(path, *, visibility_warnings=None):
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("The ZIP contains duplicate members.")
        for name in names:
            safe_relative(name)
        manifests = [n for n in names if PurePosixPath(n).name == "pet.json"]
        if len(manifests) != 1:
            raise ValueError("Expected one pet.json in the ZIP.")
        meta = manifests[0]
        if archive.getinfo(meta).file_size > 64 * 1024:
            raise ValueError("Oversized manifest.")
        data = json.loads(archive.read(meta))
        check_metadata(data)
        if data.get("spriteVersionNumber") != 2:
            raise ValueError("This tool expects spriteVersionNumber 2.")
        member = str(PurePosixPath(meta).parent / safe_relative(data.get("spritesheetPath")))
        if member not in names or archive.getinfo(member).file_size > MAX_SHEET:
            raise ValueError("Sprite sheet is missing or exceeds 20 MiB.")
        with Image.open(io.BytesIO(archive.read(member))) as image:
            if image.format not in {"WEBP", "PNG"}:
                raise ValueError("Expected a WebP or PNG sheet.")
            validate_image(image, visibility_warnings=visibility_warnings)
            return data, image.copy()


def write_member(archive, name, content, compress=ZIP_DEFLATED):
    info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, content, compress_type=compress)


def package(data, directory, output, *, groups=None):
    image = assemble(directory, groups)
    encoded = io.BytesIO()
    image.save(encoded, format="WEBP", lossless=True, quality=90, method=6, exact=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "pet.zip"
        prefix = data["id"] + "/"
        with ZipFile(candidate, "w") as archive:
            metadata = json.dumps(manifest(data), indent=2, ensure_ascii=False) + "\n"
            write_member(archive, prefix + "pet.json", metadata.encode())
            write_member(archive, prefix + "spritesheet.webp", encoded.getvalue(), ZIP_STORED)
            if "credits" in data:
                write_member(archive, prefix + "CREDITS.txt", Path(data["credits"]).read_bytes())
        _, decoded = read_archive(candidate)
        if decoded.tobytes() != image.tobytes():
            raise ValueError("The encoded atlas failed the pixel round trip.")
        os.replace(candidate, output)


def make_preview(package_path, output):
    _, sheet = read_archive(package_path)
    sequence, durations = [], []
    for row, (state, count) in enumerate(ROWS):
        for column in range(count):
            frame = sheet.crop(cell_box(row, column))
            backdrop = Image.new("RGB", CELL, "#152729")
            backdrop.paste(frame, mask=frame.getchannel("A"))
            sequence.append(backdrop)
            durations.append(180 if state.startswith("look-") else 150)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "preview.gif"
        sequence[0].save(
            candidate,
            save_all=True,
            append_images=sequence[1:],
            duration=durations,
            loop=0,
            disposal=2,
            optimize=True,
        )
        os.replace(candidate, output)


def write_proof(folder, output, *, groups=None):
    margin, gap, caption = 12, 8, 28
    width, height = CELL
    board = Image.new(
        "RGB", (margin * 2 + len(PROOF) * (width + gap) - gap, margin * 2 + height + caption),
        "#142c2b",
    )
    draw = ImageDraw.Draw(board)
    selected = {}
    for group, frame in rendered_images(folder, frame_groups(proof=True) if groups is None else groups):
        for _, state, index, _ in group:
            selected[state, index] = frame
    for i, (state, index, label) in enumerate(PROOF):
        x = margin + i * (width + gap)
        frame = selected[state, index]
        alpha = frame.getchannel("A")
        if alpha.getbbox() is None or alpha.getextrema() == (255, 255):
            raise ValueError(
                f"{state}/{index:02d}: expected a visible pet on a transparent background."
            )
        draw.rectangle((x, margin, x + width - 1, margin + height - 1), fill="#294846")
        board.paste(frame, (x, margin), alpha)
        draw.text((x + 3, margin + height + 6), label, fill="#f1f5e4")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "proof.png"
        board.save(candidate)
        os.replace(candidate, output)
