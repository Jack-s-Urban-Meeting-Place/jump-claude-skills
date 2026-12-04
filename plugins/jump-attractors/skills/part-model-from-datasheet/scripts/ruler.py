"""
ruler.py
-----------------------------------------------------------------------------
Cuts a piece out of a picture (a drawing view or a product photo), enlarges it
and draws pixel rulers along the top and left edges. The numbers on the rulers
are the ORIGINAL picture's pixel positions, so you can read off where an edge,
hole or tip is and turn it into millimetres with a known size in the same view
(for example: frame is 20.5 mm long = 251 px, so 12.3 px per mm).

Needs:  python -m pip install opencv-python
Use:    python ruler.py <picture> <x0> <y0> <x1> <y1> <output.png> [zoom] [step]
        zoom 2.2 and a mark every 20 px (step) are the defaults.
-----------------------------------------------------------------------------
"""

import sys

import cv2

RED = (0, 0, 255)


def main():
    if len(sys.argv) < 7:
        print(__doc__)
        sys.exit(1)
    picture = cv2.imread(sys.argv[1])
    x0, y0, x1, y1 = (int(v) for v in sys.argv[2:6])
    out = sys.argv[6]
    zoom = float(sys.argv[7]) if len(sys.argv) > 7 else 2.2
    step = int(sys.argv[8]) if len(sys.argv) > 8 else 20

    piece = cv2.resize(picture[y0:y1, x0:x1], None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC)
    for y in range((y0 // step + 1) * step, y1, step):           # left ruler
        py = int((y - y0) * zoom)
        cv2.line(piece, (0, py), (10, py), RED, 1)
        cv2.putText(piece, str(y), (12, py + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, RED, 1)
    for x in range((x0 // step + 1) * step, x1, step):           # top ruler
        px = int((x - x0) * zoom)
        cv2.line(piece, (px, 0), (px, 10), RED, 1)
        cv2.putText(piece, str(x), (px - 10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.38, RED, 1)
    cv2.imwrite(out, piece)
    print("saved", out)


main()
