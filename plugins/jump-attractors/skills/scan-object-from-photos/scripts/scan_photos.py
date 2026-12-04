"""
scan_photos.py
-----------------------------------------------------------------------------
Turns a folder of photos (taken on the photo mat) into a 3D model, using
COLMAP: free, open-source photogrammetry software that runs from the command
line. Nobody has to open COLMAP's own windows.

What COLMAP does, in plain words:
  1. Finds thousands of little recognisable specks in every photo.
  2. Matches the same specks between photos.
  3. Works out where the phone was for each photo, and where each speck is in 3D.
  4. Fills in a dense cloud of 3D points, then wraps a surface (a mesh) around them.

Run it with:
    python scan_photos.py "scan/photos"
or, for a quick rough try first:
    python scan_photos.py "scan/photos" --quality low

It writes into a folder next to the photos, named after them ("scan/photos-scan"),
or wherever --output says. Keep it off GitHub: it's large (often over 1 GB).
    sparse\\0\\              camera positions and the rough point cloud
    dense\\0\\fused.ply      the dense point cloud (open it in Blender or MeshLab)
    dense\\0\\meshed-poisson.ply   the surface
    scan-report.txt         how many photos COLMAP could place, and the next steps

Needs: COLMAP (Windows CUDA build) and an NVIDIA graphics card for the dense
step. find_programs.py finds COLMAP (or set the COLMAP environment variable).

Note: COLMAP's model has the right SHAPE but an unknown SIZE and angle. At the
end, this script runs set_real_size.py, which uses the mat's numbered targets
(targets*.json) to save the model in real inches into <output>\\real-size\\.
-----------------------------------------------------------------------------
"""

import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from find_programs import find_colmap

COLMAP_PATH = find_colmap()   # None if it isn't installed: main() then says what to do


def run(step_name, arguments, log):
    """Runs one COLMAP command, writes its output to the log, stops if it fails."""
    print(f"--- {step_name} ...", flush=True)
    started = time.time()
    result = subprocess.run([COLMAP_PATH] + arguments, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    log.write(f"\n===== {step_name} =====\n{result.stdout}\n{result.stderr}\n")
    log.flush()
    if result.returncode != 0:
        print(f"    {step_name} failed. The end of COLMAP's message:\n")
        print((result.stdout + result.stderr)[-1500:])
        sys.exit(1)
    print(f"    done in {time.time() - started:.0f} s", flush=True)


def count_photos(folder):
    endings = (".jpg", ".jpeg", ".png", ".tif", ".tiff")
    return len([n for n in os.listdir(folder) if n.lower().endswith(endings)])


def main():
    parser = argparse.ArgumentParser(description="Make a 3D model from photos with COLMAP.")
    parser.add_argument("photos", help="folder of photos")
    parser.add_argument("--output", help="where to put the results (default: <photos folder>-scan)")
    parser.add_argument("--quality", default="high", choices=["low", "medium", "high", "extreme"],
                        help="low is quick for a first try; high is for the real model")
    parser.add_argument("--no-dense", action="store_true",
                        help="stop after placing the photos (fast; no dense cloud or mesh)")
    args = parser.parse_args()

    photos = os.path.abspath(args.photos)
    output = os.path.abspath(args.output or photos.rstrip("\\/") + "-scan")
    if not COLMAP_PATH:
        from find_programs import need
        need("COLMAP")
    if not os.path.isdir(photos) or count_photos(photos) == 0:
        sys.exit(f"No photos found in {photos}")
    os.makedirs(output, exist_ok=True)
    print(f"{count_photos(photos)} photos in {photos}\nResults go to {output}\n")

    with open(os.path.join(output, "colmap-log.txt"), "w", encoding="utf-8") as log:
        # One command does it all. single_camera: every photo came from the same phone at
        # the same zoom, which makes COLMAP's guess about the lens far more accurate.
        run("COLMAP automatic reconstruction", [
            "automatic_reconstructor",
            "--image_path", photos,
            "--workspace_path", output,
            "--quality", args.quality,
            "--single_camera", "1",
            "--dense", "0" if args.no_dense else "1",
            "--mesher", "poisson",
            "--use_gpu", "1",
        ], log)

        # Save a readable summary of how many photos were placed.
        sparse = os.path.join(output, "sparse", "0")
        if os.path.isdir(sparse):
            run("Summary", ["model_analyzer", "--path", sparse], log)

    write_report(output, photos)

    # Step 2: set the model to real inches using the mat's numbered targets.
    if not args.no_dense:
        print("\n--- Setting the real size from the mat's targets ...")
        from set_real_size import set_real_size
        set_real_size(output, photos)


def write_report(output, photos):
    """Pulls the key numbers out of the log into scan-report.txt."""
    log_text = open(os.path.join(output, "colmap-log.txt"), encoding="utf-8").read()
    summary = log_text.split("===== Summary =====")[-1]
    keep = [line.strip() for line in summary.splitlines()
            if any(word in line for word in ("Cameras", "Images", "Registered", "Points", "Observations",
                                             "Mean track", "Mean reprojection"))]
    dense = os.path.join(output, "dense", "0")
    lines = [
        f"Scan of {photos}",
        f"Made {time.strftime('%Y-%m-%d %H:%M')}",
        "",
        "COLMAP summary (Registered images = photos it could place; aim for all of them):",
    ] + [f"  {line.split(']')[-1].strip()}" for line in keep] + [
        "",
        "Files:",
        f"  Dense point cloud: {os.path.join(dense, 'fused.ply')}  "
        f"({'made' if os.path.exists(os.path.join(dense, 'fused.ply')) else 'not made'})",
        f"  Surface:           {os.path.join(dense, 'meshed-poisson.ply')}  "
        f"({'made' if os.path.exists(os.path.join(dense, 'meshed-poisson.ply')) else 'not made'})",
        "",
        "If many photos weren't placed: they were blurry, too far apart (turn less between shots),",
        "or showed mostly plain black or shiny surface. Retake those angles.",
    ]
    with open(os.path.join(output, "scan-report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
