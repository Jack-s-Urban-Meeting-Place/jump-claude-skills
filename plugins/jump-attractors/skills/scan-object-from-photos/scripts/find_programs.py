"""
find_programs.py
-----------------------------------------------------------------------------
Finds the two programs the scan needs, on any computer, so no script has one
person's folder names written into it:

  COLMAP   free photogrammetry software (turns photos into a 3D model)
  Blender  free 3D software (makes the model lighter, saves .glb/.stl, pictures)

Where it looks, in order:
  1. A setting you give it: the COLMAP or BLENDER environment variable, e.g.
     set COLMAP=D:\\Tools\\colmap-4.2.1\\bin\\colmap.exe
  2. The PATH (programs you can type the name of in a terminal).
  3. The usual install folders (Program Files, your home folder's Tools,
     Downloads and Desktop, the Mac Applications folder).

On Windows it always uses COLMAP's bin\\colmap.exe, never COLMAP.bat: the .bat
breaks on folder names with " - " in them (like "OneDrive - Jacks Urban Meeting Place").

The other scripts import find_colmap() and find_blender() from here.
Run it on its own to see what it finds:   python find_programs.py
-----------------------------------------------------------------------------
"""

import glob
import os
import shutil
import sys

HOME = os.path.expanduser("~")


def _first_existing(patterns):
    """The newest-looking match of the first pattern that matches anything."""
    for pattern in patterns:
        found = sorted(glob.glob(pattern))
        if found:
            return found[-1]          # sorted names: the highest version number comes last
    return None


def find_colmap():
    """Full path to the COLMAP program, or None."""
    if os.environ.get("COLMAP") and os.path.exists(os.environ["COLMAP"]):
        return os.environ["COLMAP"]
    on_path = shutil.which("colmap")
    if on_path and not on_path.lower().endswith(".bat"):
        return on_path
    if sys.platform == "win32":
        return _first_existing([
            os.path.join(HOME, "Tools", "colmap*", "bin", "colmap.exe"),
            os.path.join(HOME, "Downloads", "colmap*", "bin", "colmap.exe"),
            os.path.join(HOME, "Desktop", "colmap*", "bin", "colmap.exe"),
            r"C:\Program Files\COLMAP*\bin\colmap.exe",
            r"C:\Tools\colmap*\bin\colmap.exe",
            r"C:\colmap*\bin\colmap.exe",
        ])
    return _first_existing(["/Applications/COLMAP.app/Contents/MacOS/colmap",
                            "/opt/homebrew/bin/colmap", "/usr/local/bin/colmap", "/usr/bin/colmap"])


def find_blender():
    """Full path to the Blender program, or None."""
    if os.environ.get("BLENDER") and os.path.exists(os.environ["BLENDER"]):
        return os.environ["BLENDER"]
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    if sys.platform == "win32":
        return _first_existing([r"C:\Program Files\Blender Foundation\Blender*\blender.exe",
                                os.path.join(HOME, "AppData", "Local", "Programs", "Blender*", "blender.exe")])
    return _first_existing(["/Applications/Blender.app/Contents/MacOS/Blender"])


def need(program):
    """find_colmap() or find_blender(), or stop with plain instructions."""
    path = find_colmap() if program == "COLMAP" else find_blender()
    if not path:
        sys.exit(f"{program} not found. Run check_setup.py for install steps, or tell this script where it is:\n"
                 f"  Windows:  set {program.upper()}=C:\\path\\to\\{'colmap.exe' if program == 'COLMAP' else 'blender.exe'}\n"
                 f"  Mac:      export {program.upper()}=/path/to/{program.lower()}")
    return path


if __name__ == "__main__":
    print("COLMAP: ", find_colmap() or "not found")
    print("Blender:", find_blender() or "not found")
