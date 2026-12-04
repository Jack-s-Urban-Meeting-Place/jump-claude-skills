"""
check_photos.py
-----------------------------------------------------------------------------
Step 4, before the long scan: looks through the uploaded photos and points out
problems while it's still easy to retake them. COLMAP can take an hour; a bad
set of photos wastes it.

For every photo it checks:
  - the file type (COLMAP reads .jpg/.png/.tif, not iPhone .heic or video)
  - the size matches the others (all from the same camera, same zoom)
  - it's sharp (not blurred by a shaky hand or the wrong focus)
  - it's not too dark or washed out
  - it isn't nearly the same picture as the one before (turn more between shots)
  - how many of the mat's numbered targets show (the scan needs them for real size)
And for the whole set: enough photos, and enough targets across them.

Run it with:   python check_photos.py scan/photos [--sheet where.png]
Makes scan/photos-check.png (or --sheet): a contact sheet of every photo with its problems
marked in red, so you (or Claude) can look at the whole set at once.
Needs: numpy, opencv-python.
-----------------------------------------------------------------------------
"""

import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# ----- Settings ----------------------------------------------------------------
GOOD_TYPES = (".jpg", ".jpeg", ".png", ".tif", ".tiff")
BAD_TYPES = {".heic": "iPhone HEIC: set the camera to 'Most Compatible' (JPEG), or convert them",
             ".mov": "a video: pull photos out of it with frames_from_video.py",
             ".mp4": "a video: pull photos out of it with frames_from_video.py",
             ".dng": "RAW: export JPEGs", ".cr2": "RAW: export JPEGs", ".nef": "RAW: export JPEGs"}
MIN_PHOTOS = 40              # three rings of 16-24 photos is about right; fewer leaves gaps
SHARPNESS_SHARE = 0.35       # a photo much blurrier than the set's typical photo is flagged
DARK, BRIGHT = 45, 215       # average brightness (0-255) outside this is too dark / washed out
SAME_AS_LAST = 0.97          # pictures this alike (0-1) are nearly the same shot
CHECK_WIDTH = 1600           # photos are shrunk to this width for checking (much faster)


def sharpness(gray):
    """How crisp a photo is: the amount of fine detail (variance of the Laplacian)."""
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def likeness(a, b):
    """How alike two small grey pictures are, 0-1 (correlation of a tiny thumbnail)."""
    a, b = cv2.resize(a, (64, 48)).astype(float).ravel(), cv2.resize(b, (64, 48)).astype(float).ravel()
    a, b = a - a.mean(), b - b.mean()
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def count_targets(gray):
    """How many numbered bullseye targets show (same finder as set_real_size.py)."""
    from set_real_size import find_bullseyes
    path = os.path.join(os.environ.get("TEMP", "/tmp"), "_check_photo.png")
    cv2.imwrite(path, gray)
    found = find_bullseyes(path)
    os.remove(path)
    return len(found)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    folder = os.path.abspath(sys.argv[1])
    sheet_path = sys.argv[sys.argv.index("--sheet") + 1] if "--sheet" in sys.argv else folder.rstrip("/" + chr(92)) + "-check.png"
    names = sorted(os.listdir(folder))
    photos = [n for n in names if n.lower().endswith(GOOD_TYPES)]
    problems = {}
    for n in names:
        ext = os.path.splitext(n)[1].lower()
        if ext in BAD_TYPES:
            problems.setdefault(n, []).append(BAD_TYPES[ext])
    if not photos:
        print(f"No photos COLMAP can read in {folder}.", *(f"  {n}: {p[0]}" for n, p in problems.items()), sep="\n")
        sys.exit(1)

    info, previous = [], None
    for n in photos:
        image = cv2.imread(os.path.join(folder, n))
        if image is None:
            problems.setdefault(n, []).append("can't be opened")
            continue
        h, w = image.shape[:2]
        small = cv2.resize(image, (CHECK_WIDTH, int(h * CHECK_WIDTH / w))) if w > CHECK_WIDTH else image
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        row = {"name": n, "size": (w, h), "sharp": sharpness(gray), "bright": float(gray.mean()),
               "targets": count_targets(gray), "thumb": cv2.resize(small, (240, int(240 * h / w)))}
        if previous is not None and likeness(gray, previous) > SAME_AS_LAST:
            problems.setdefault(n, []).append("almost the same as the photo before it")
        previous = gray
        info.append(row)

    sizes = [r["size"] for r in info]
    usual_size = max(set(sizes), key=sizes.count)
    typical_sharp = float(np.median([r["sharp"] for r in info]))
    for r in info:
        if r["size"] != usual_size:
            problems.setdefault(r["name"], []).append(f"different size {r['size']} (another camera or zoom?)")
        if r["sharp"] < SHARPNESS_SHARE * typical_sharp:
            problems.setdefault(r["name"], []).append("blurry")
        if r["bright"] < DARK:
            problems.setdefault(r["name"], []).append("too dark")
        if r["bright"] > BRIGHT:
            problems.setdefault(r["name"], []).append("washed out")

    # Contact sheet: every photo small, problems in red.
    cells = []
    for r in info:
        cell = np.full((r["thumb"].shape[0] + 36, 240, 3), 255, np.uint8)
        cell[:r["thumb"].shape[0]] = r["thumb"]
        bad = problems.get(r["name"])
        cv2.putText(cell, f"{r['name'][:26]}  t{r['targets']}", (4, r["thumb"].shape[0] + 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, (40, 40, 40), 1)
        if bad:
            cv2.rectangle(cell, (0, 0), (239, r["thumb"].shape[0] - 1), (0, 0, 220), 4)
            cv2.putText(cell, bad[0][:34], (4, r["thumb"].shape[0] + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (0, 0, 200), 1)
        cells.append(cell)
    height = max(c.shape[0] for c in cells)
    cells = [np.vstack([c, np.full((height - c.shape[0], 240, 3), 255, np.uint8)]) for c in cells]
    per_row = 8
    rows = [np.hstack(cells[i:i + per_row] + [np.full((height, 240, 3), 255, np.uint8)] * (per_row - len(cells[i:i + per_row])))
            for i in range(0, len(cells), per_row)]
    cv2.imwrite(sheet_path, np.vstack(rows))

    print(f"{len(info)} photos in {folder}, {usual_size[0]} x {usual_size[1]} pixels.")
    with_targets = sum(r["targets"] > 0 for r in info)
    print(f"Mat targets seen in {with_targets} of them (t<number> on the contact sheet). Close-ups without")
    print("targets are fine, but the scan needs targets in many photos to set the real size.")
    if with_targets < 0.5 * len(info):
        print("TOO FEW PHOTOS SHOW THE MAT'S TARGETS: step back so the mat's edges are in more of them.")
    if len(info) < MIN_PHOTOS:
        print(f"ONLY {len(info)} PHOTOS: take at least {MIN_PHOTOS} (three rings around the object).")
    if problems:
        print(f"\n{len(problems)} photo(s) to look at:")
        for n, p in problems.items():
            print(f"  {n}: {', '.join(p)}")
        print("\nRetake or delete those (a few blurry ones are fine to just delete), then check again.")
    else:
        print("No problems found.")
    print(f"\nContact sheet: {sheet_path}")


if __name__ == "__main__":
    main()
