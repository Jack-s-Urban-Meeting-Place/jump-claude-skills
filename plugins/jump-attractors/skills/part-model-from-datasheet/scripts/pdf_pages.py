"""
pdf_pages.py
-----------------------------------------------------------------------------
Turns every page of a PDF (usually a part's datasheet) into a PNG picture, so
Claude can look at the drawings. Many datasheets are scanned images with no
text inside, so reading the picture is the only way to get the numbers.

Needs:  python -m pip install pypdfium2 opencv-python
Use:    python pdf_pages.py "<datasheet.pdf>" <output folder> [scale]
        scale 3 (default) is about 216 dpi: enough to read small dimension text.
Makes:  page1.png, page2.png, ... in the output folder.
-----------------------------------------------------------------------------
"""

import os
import sys

import cv2               # saves the pictures (no Pillow needed)
import pypdfium2 as pdfium


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    pdf_path, out_folder = sys.argv[1], sys.argv[2]
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    os.makedirs(out_folder, exist_ok=True)
    pdf = pdfium.PdfDocument(pdf_path)
    for n in range(len(pdf)):
        picture = pdf[n].render(scale=scale).to_numpy()   # colour order is already what OpenCV expects
        path = os.path.join(out_folder, f"page{n + 1}.png")
        cv2.imwrite(path, picture)
        print(f"page {n + 1}: {picture.shape[1]} x {picture.shape[0]} px -> {path}")


main()
