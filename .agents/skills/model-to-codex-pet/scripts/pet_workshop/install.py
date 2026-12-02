"""Install a validated v2 archive in the local desktop pet directory."""

import errno
import filecmp
import json
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from .atlas import read_archive, safe_relative
from .config import check_metadata


def install_pet(archive, pets_dir=None, *, as_id=None, display_name=None):
    root = Path(pets_dir or (Path(os.environ.get("CODEX_HOME") or Path.home()/".codex") / "pets"))
    with Path(archive).open("rb") as stream:
        meta, sheet = read_archive(stream)
        sheet.close()
        if as_id is not None:
            meta["id"] = as_id
        if display_name is not None:
            meta["displayName"] = display_name
        check_metadata(meta)
        slug = meta["id"]
        target = root / slug
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".workshop-", dir=root) as tmp, ZipFile(stream) as z:
            staging = Path(tmp) / slug
            staging.mkdir()
            manifest_path = next(PurePosixPath(n) for n in z.namelist() if PurePosixPath(n).name == "pet.json")
            sprite = str(manifest_path.parent / safe_relative(meta["spritesheetPath"]))
            with z.open(sprite) as source:
                signature = source.read(12)
                name = "spritesheet.png" if signature.startswith(b"\x89PNG\r\n\x1a\n") else "spritesheet.webp"
                with (staging / name).open("wb") as dest:
                    dest.write(signature)
                    shutil.copyfileobj(source, dest)
            data = dict(meta, spritesheetPath=name)
            (staging/"pet.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            credits = str(manifest_path.parent / "CREDITS.txt")
            if credits in z.namelist():
                with z.open(credits) as source, (staging/"CREDITS.txt").open("wb") as dest:
                    shutil.copyfileobj(source, dest)
            if not target.exists() and not target.is_symlink():
                try:
                    staging.rename(target)
                    return target.resolve()
                except OSError as error:
                    if error.errno not in (errno.EEXIST, errno.ENOTEMPTY, errno.EACCES) or not target.exists():
                        raise
            identical = (target.is_dir() and not target.is_symlink()
                         and all((target/f.name).is_file() and not (target/f.name).is_symlink()
                                 and filecmp.cmp(f, target/f.name, shallow=False) for f in staging.iterdir()))
            if not identical:
                raise ValueError(f"A different pet already uses {target}. Build with --name to install a second pet.")
            return target.resolve()
