"""update_docs.py
---------------------------------------------------------------------------
Copies the project's written docs and code into assembly/docs-data.js, so the
3D viewer page can show them nicely in its main area.

Why this is needed: a web page opened by double-clicking it is not allowed to
read other files on the disk (a browser safety rule). A page *can* load a
.js file next to it, so this script packs the README, BOM and code into one.

Run it after changing README.md, BOM.md or any code file (the breadboard
generator runs it for you after redrawing):
    python assembly/update_docs.py
(or double-click update-docs.bat in this folder). The viewer shows the date of
the last update, so it's easy to see if someone forgot.
---------------------------------------------------------------------------
"""
import json
import os
from datetime import datetime

# ----- Settings: what to include ---------------------------------------------

# Markdown documents: (key used by the page, file name in the project folder)
DOCUMENTS = [
    ("readme", "README.md"),
    ("bom", "BOM.md"),
]

# Drawings the viewer makes interactive (tooltips, step-by-step): (key, file)
# Each gets a step-by-step page with Back / Next buttons. Keep the one the build uses:
#   breadboard  images/make_breadboard_diagram.py (a build on a breadboard)
#   steps       images/make_wiring_steps.py (no breadboard: screw-terminal board, perfboard, panel parts)
INTERACTIVE_SVGS = [
    ("breadboard", "images/breadboard-layout.svg"),
    # ("steps", "images/wiring-steps.svg"),
]

# The code folder, and which file to show first (the one people change most).
CODE_FOLDER = "my_sketch"          # <-- the project's code folder
CODE_FIRST = "settings.h"
CODE_EXTENSIONS = (".ino", ".h", ".cpp", ".py")

# ----- No need to change anything below --------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def code_files():
    folder = os.path.join(PROJECT, CODE_FOLDER)
    if not os.path.isdir(folder):      # no code yet: the Code page will say so
        return []
    names = [n for n in os.listdir(folder) if n.endswith(CODE_EXTENSIONS)]

    # settings first, then the main sketch (.ino), then the rest A to Z
    def order(name):
        if name == CODE_FIRST:
            return (0, name)
        if name.endswith(".ino"):
            return (1, name)
        return (2, name)

    return [{"name": n, "path": CODE_FOLDER + "/" + n, "text": read_text(os.path.join(folder, n))}
            for n in sorted(names, key=order)]


def main():
    data = {
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "docs": {key: {"file": name, "text": read_text(os.path.join(PROJECT, name))}
                 for key, name in DOCUMENTS if os.path.exists(os.path.join(PROJECT, name))},
        "code": code_files(),
        "svgs": {key: {"file": name, "text": read_text(os.path.join(PROJECT, name))}
                 for key, name in INTERACTIVE_SVGS if os.path.exists(os.path.join(PROJECT, name))},
    }
    out = os.path.join(HERE, "docs-data.js")
    with open(out, "w", encoding="utf-8") as f:
        f.write("// docs-data.js: made by update_docs.py. Don't edit by hand; edit the real files and re-run it.\n")
        f.write("const DOCS_DATA = ")
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write(";\n")
    print("Updated", out, "with", len(data["docs"]), "documents,", len(data["code"]), "code files and",
          len(data["svgs"]), "interactive drawings.")


if __name__ == "__main__":
    main()
