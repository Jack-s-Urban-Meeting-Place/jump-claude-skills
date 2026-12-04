"""
check_setup.py
-----------------------------------------------------------------------------
Step 3 of the photo scan: checks that this computer has everything the scan
needs, and says in plain words how to get anything that's missing. It doesn't
install or download anything itself.

Run it with:   python check_setup.py [folder where the scan will go]
Prints a checklist like:
    [OK]   Python 3.12
    [OK]   numpy 2.1
    [NO]   COLMAP  ->  how to get it
Exit code 0 if everything REQUIRED is there.
-----------------------------------------------------------------------------
"""

import glob
import importlib
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from find_programs import find_blender, find_colmap

SKILLS = os.path.dirname(os.path.dirname(HERE))      # the folder holding this skill and its neighbours


def line(ok, name, detail="", fix=""):
    mark = "[OK]  " if ok else ("[--]  " if ok is None else "[NO]  ")
    print(f"{mark} {name}" + (f"  {detail}" if detail else ""))
    if not ok and fix:
        for text in fix.split("\n"):
            print(f"         {text}")
    return ok


def python_package(module, pip_name, required=True):
    try:
        m = importlib.import_module(module)
        return line(True, pip_name, getattr(m, "__version__", ""))
    except ImportError:
        return line(False if required else None, pip_name, "" if required else "(optional)",
                    f"Install:  python -m pip install {pip_name}")


def program_version(path, *args):
    try:
        out = subprocess.run([path, *args], capture_output=True, text=True, timeout=60)
        text = (out.stdout + out.stderr).strip().splitlines()
        return next((t.strip() for t in text if any(c.isdigit() for c in t)), "")[:60]
    except Exception:
        return ""


def blender_mcp_addon():
    """Blender Lab's MCP add-on lets Claude work inside a running Blender (optional)."""
    homes = [os.path.join(os.environ.get("APPDATA", ""), "Blender Foundation", "Blender"),
             os.path.expanduser("~/Library/Application Support/Blender"),
             os.path.expanduser("~/.config/blender")]
    for home in homes:
        for manifest in glob.glob(os.path.join(home, "*", "extensions", "*", "*", "blender_manifest.toml")):
            text = open(manifest, encoding="utf-8", errors="replace").read()
            if 'id = "mcp"' in text:
                version = next((l.split("=")[1].strip(' "') for l in text.splitlines() if l.startswith("version")), "")
                return manifest, version
    return None, None


def main():
    target = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
    print("Checking this computer for the photo scan...\n")
    required = []

    v = sys.version_info
    required.append(line(v >= (3, 9), f"Python {v.major}.{v.minor}", "", "Install Python 3.9 or newer from python.org"))
    required.append(python_package("numpy", "numpy"))
    required.append(python_package("cv2", "opencv-python"))
    python_package("pypdfium2", "pypdfium2", required=False)      # step 5: reading datasheet drawings

    colmap = find_colmap()
    required.append(line(bool(colmap), "COLMAP", (program_version(colmap, "help") + "  " + colmap) if colmap else "",
                         "Free photogrammetry software. Download the newest Windows CUDA build\n"
                         "(colmap-x64-windows-cuda.zip) from https://github.com/colmap/colmap/releases ,\n"
                         "unzip it into your home folder's Tools folder (for example Tools\\colmap-4.2.1),\n"
                         "and run this check again. Mac: brew install colmap."))

    gpu = shutil.which("nvidia-smi")
    name = ""
    if gpu:
        name = program_version(gpu, "--query-gpu=name", "--format=csv,noheader")
    line(bool(name) or None, "NVIDIA graphics card", name or "(not found)",
         "COLMAP's dense step (the detailed model) needs an NVIDIA card with CUDA.\n"
         "Without one, scan_photos.py can still place the photos (--no-dense), but not\n"
         "make the surface: run the scan on a computer that has one.")

    blender = find_blender()
    required.append(line(bool(blender), "Blender", (program_version(blender, "--version") + "  " + blender) if blender else "",
                         "Free 3D software: https://www.blender.org/download/ (version 4.5 or newer)."))

    manifest, version = blender_mcp_addon()
    line(bool(manifest) or None, "Blender MCP add-on (optional)", f"version {version}" if manifest else "(not installed)",
         "Lets Claude look at and change a model inside a running Blender. Not needed for the scan.\n"
         "Get it from https://www.blender.org/lab/mcp-server/ (Blender: Edit > Preferences > Get Extensions),\n"
         "then start its server in Blender and connect it in Claude.")

    fitter = os.path.join(SKILLS, "model-from-mesh", "scripts", "fit_primitives.py")
    required.append(line(os.path.exists(fitter), "model-from-mesh skill", "(step 4 and step 6 use its scripts)",
                         "Install the JUMP skills again (install-windows.bat / install-mac.command): it comes with them."))
    helpers = os.path.join(SKILLS, "part-model-from-datasheet", "scripts", "blender_helpers.py")
    required.append(line(os.path.exists(helpers), "part-model-from-datasheet skill", "(step 6 uses its blender_helpers.py)",
                         "Install the JUMP skills again (install-windows.bat / install-mac.command): it comes with them."))

    os.makedirs(target, exist_ok=True) if not os.path.exists(target) else None
    free_gb = shutil.disk_usage(target).free / 1e9
    required.append(line(free_gb >= 5, "Free disk space", f"{free_gb:.0f} GB where the scan goes ({target})",
                         "A scan takes 2-4 GB. Free up space or put the scan folder on another drive."))

    print()
    if all(required):
        print("Everything needed is here. Ready to scan.")
    else:
        print("Something needed is missing (marked [NO]). Fix it, then run this check again.")
    sys.exit(0 if all(required) else 1)


if __name__ == "__main__":
    main()
