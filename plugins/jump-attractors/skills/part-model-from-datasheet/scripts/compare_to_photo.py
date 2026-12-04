"""
compare_to_photo.py
-----------------------------------------------------------------------------
Checks a 3D model against a product photo. It lays the model's outline (red)
over the photo, both scaled so the same feature (for example the frame) is the
same size and in the same place. Where the red lines follow the photo's edges,
the model is right; where they don't, read the gap in millimetres.

Works best with a straight-on photo (product shots from far away with a long
lens are close to that) and the matching straight-on render from the part's
Blender script (one tile of its *-views.png).

Needs:  python -m pip install opencv-python numpy
Use:    python compare_to_photo.py <photo> <render> <photo box> <render box> <output.png>
        Each box is "x0,y0,x1,y1" in pixels: the SAME feature in both pictures
        (find it with ruler.py). The render box can be worked out from the
        script's camera: pixels per mm = picture width / ortho scale.
Makes:  three panels side by side: photo | render | photo with the model's outline.
-----------------------------------------------------------------------------
"""

import sys

import cv2
import numpy as np


def box(text):
    return [float(v) for v in text.split(",")]


def main():
    if len(sys.argv) < 6:
        print(__doc__)
        sys.exit(1)
    photo, render = cv2.imread(sys.argv[1]), cv2.imread(sys.argv[2])
    p, r = box(sys.argv[3]), box(sys.argv[4])

    # One scale for both directions (a photo isn't stretched), from the box's width and height.
    scale = ((r[2] - r[0]) / (p[2] - p[0]) + (r[3] - r[1]) / (p[3] - p[1])) / 2
    photo_middle = np.array([(p[0] + p[2]) / 2, (p[1] + p[3]) / 2]) * scale
    render_middle = np.array([(r[0] + r[2]) / 2, (r[1] + r[3]) / 2])
    shift = render_middle - photo_middle
    move = np.float32([[scale, 0, shift[0]], [0, scale, shift[1]]])
    h, w = render.shape[:2]
    photo_fit = cv2.warpAffine(photo, move, (w, h), borderValue=(255, 255, 255))

    outline = cv2.Canny(cv2.cvtColor(render, cv2.COLOR_BGR2GRAY), 30, 90)
    overlay = photo_fit.copy()
    overlay[outline > 0] = (0, 0, 255)
    cv2.imwrite(sys.argv[5], np.hstack([photo_fit, render, overlay]))
    print(f"saved {sys.argv[5]}  (photo scaled x{scale:.3f})")


main()
