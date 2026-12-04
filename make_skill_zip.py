"""make_skill_zip.py: builds one zip per skill in downloads/, for claude.ai.

claude.ai (Settings -> Capabilities -> Skills -> Upload) wants a zip with the skill folder
inside it. GitHub's "download the whole repo" zip has extra folders around it, so we keep
ready-made copies here: downloads/jump-attractor-docs.zip, downloads/part-model-from-datasheet.zip...
Run this every time you change anything in a skill folder:

    python make_skill_zip.py
"""
import pathlib
import zipfile

REPO = pathlib.Path(__file__).resolve().parent
SKILLS = REPO / "plugins" / "jump-attractors" / "skills"
DOWNLOADS = REPO / "downloads"

DOWNLOADS.mkdir(exist_ok=True)
for skill_folder in sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").exists()):
    zip_path = DOWNLOADS / (skill_folder.name + ".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for file in sorted(skill_folder.rglob("*")):
            if file.is_file() and "__pycache__" not in file.parts:
                # Paths inside the zip start with the skill's folder name, e.g. "jump-attractor-docs/".
                zip_file.write(file, file.relative_to(SKILLS))
    print(f"Wrote {zip_path} ({zip_path.stat().st_size // 1024} KB)")
