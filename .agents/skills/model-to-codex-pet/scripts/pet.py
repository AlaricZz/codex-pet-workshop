"""Run the tools bundled with this skill from any working directory."""

import sys
from pathlib import Path

if __name__ == "__main__":
    # Isolated Python (-I) also needs to find these sibling modules.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from pet_workshop.cli import main
    except ModuleNotFoundError as error:
        if error.name not in {"PIL", "numpy"}:
            raise
        requirements = Path(__file__).resolve().with_name("requirements.txt")
        sys.exit(f'Missing image dependencies. Run "{sys.executable}" -m pip install -r "{requirements}"')
    raise SystemExit(main(prog="pet.py"))
