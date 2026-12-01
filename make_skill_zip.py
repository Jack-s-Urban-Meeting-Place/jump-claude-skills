"""make_skill_zip.py: builds downloads/jump-attractor-docs.zip for claude.ai.

claude.ai (Settings -> Capabilities -> Skills -> Upload) wants a zip with the skill folder
inside it. GitHub's "download the whole repo" zip has extra folders around it, so we keep a
ready-made copy here. Run this every time you change anything in the skill folder:

    python make_skill_zip.py
"""
import pathlib
import zipfile

REPO = pathlib.Path(__file__).resolve().parent
SKILL_FOLDER = REPO / "plugins" / "jump-attractors" / "skills" / "jump-attractor-docs"
ZIP_PATH = REPO / "downloads" / "jump-attractor-docs.zip"

ZIP_PATH.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zip_file:
    for file in sorted(SKILL_FOLDER.rglob("*")):
        if file.is_file() and "__pycache__" not in file.parts:
            # Paths inside the zip start with "jump-attractor-docs/".
            zip_file.write(file, file.relative_to(SKILL_FOLDER.parent))
print(f"Wrote {ZIP_PATH} ({ZIP_PATH.stat().st_size // 1024} KB)")
