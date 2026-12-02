# Running the bundled scripts

Use Python 3.10 or later. Inspecting, posing and rendering a model also require Blender with the glTF importer. The development tests cover Blender 4.5 and 5.3. Packing external frames, validating and previewing a ZIP use Python alone.

Resolve `<skill>` to the directory containing the active `SKILL.md`. The script locates its own renderer modules. Use the user’s project as the working directory for model paths and outputs. An existing Python environment with NumPy and Pillow works. To create one in the working project on macOS or Linux, run these commands after substituting the actual skill path.

```sh
python3 -m venv .pet-venv
.pet-venv/bin/python -m pip install -r "<skill>/scripts/requirements.txt"
.pet-venv/bin/python "<skill>/scripts/pet.py" --help
```

In Windows PowerShell, use the interpreter directly.

```powershell
py -3 -m venv .pet-venv
.\.pet-venv\Scripts\python.exe -m pip install -r "<skill>/scripts/requirements.txt"
.\.pet-venv\Scripts\python.exe "<skill>/scripts/pet.py" --help
```

Use that interpreter for the remaining commands. Python resolves the two dependencies on first installation. The renderer checks `BLENDER_BIN`, the `blender` executable on PATH and standard macOS and Windows installation locations. Supply `--blender "/path/to/blender"` on `inspect`, `proof` or `build` to select a specific executable. `--threads 2` sets Blender’s worker count for model processing and CPU rendering. Blender exits after rendering. The installed desktop pet plays its WebP atlas.

To try the original example, use `<skill>/assets/bobbin/bobbin.glb`. Its neighboring `CREDITS.txt` is included in the pet ZIP. The supplied `project.json` demonstrates an older project with explicit mechanical pivots. The generator can rebuild the editable GLB into a working directory with `blender -b --factory-startup --python-exit-code 1 -P "<skill>/scripts/make_bobbin.py" -- bobbin.glb`.

For a local installation, the default target is the Codex pets directory, normally `~/.codex/pets`. Open **Settings → Pets** and refresh after installation. An identical installation is reusable. A different pet under the same ID requires choosing a different ID or managing the existing pet deliberately.

When comparing two revisions in the real overlay, give the new installation its own ID and visible label. For example, run `pet.py install bobbin.zip --as-id bobbin-studio --display-name "Bobbin Studio"`, refresh and select **Bobbin Studio**. Both entries can be selected independently. The command uses the original sprite bytes and credits.
