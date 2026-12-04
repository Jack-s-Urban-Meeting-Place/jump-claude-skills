"""
frames_from_video.py
-----------------------------------------------------------------------------
Step 2, video version: turns videos of the object (on the photo mat, turning on
a lazy Susan) into photos the scan can use.

Filming is quicker than taking 45 photos: put the phone on a stand, start
recording, and turn the lazy Susan slowly once round. Do that three times, with
the phone low, in the middle and high (the same three rings as the photos).

How it picks the photos, in plain words:
  1. It splits each video into equal stretches of time, one per photo wanted.
  2. In each stretch it keeps the SHARPEST frame (moving video is often a little
     blurred; there are about 30 frames a second to choose from).
  3. It skips a frame that's almost the same as the one before (the turntable
     stopped for a moment).
  4. It saves them as JPEG photos, named after the video, into the photos folder.

Run it with:
    python frames_from_video.py "<video or folder of videos>" scan/photos
    python frames_from_video.py "<folder>" scan/photos --per-video 40
Options:
    --per-video 40   photos from each video (40 per ring is plenty; 60+ for big or detailed things)
Then check them as usual:  python check_photos.py scan/photos

Videos: .mp4/.mov/.m4v/.avi. 4K gives the best detail; 1080p works but softer.
Needs: numpy, opencv-python.
-----------------------------------------------------------------------------
"""

import argparse
import os
import sys

import cv2
import numpy as np

# ----- Settings ----------------------------------------------------------------
VIDEO_TYPES = (".mp4", ".mov", ".m4v", ".avi", ".mkv")
CHECK_WIDTH = 960            # frames are shrunk to this width to judge sharpness (much faster)
SAME_AS_LAST = 0.985         # frames this alike (0-1) count as the same view: skip
JPEG_QUALITY = 95


def sharpness(gray):
    """How crisp a frame is: the amount of fine detail (variance of the Laplacian)."""
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def likeness(a, b):
    a, b = cv2.resize(a, (64, 36)).astype(float).ravel(), cv2.resize(b, (64, 36)).astype(float).ravel()
    a, b = a - a.mean(), b - b.mean()
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def frames_from_video(video, output, per_video):
    capture = cv2.VideoCapture(video)
    if not capture.isOpened():
        print(f"  can't open {video}")
        return 0
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fps = capture.get(cv2.CAP_PROP_FPS) or 30
    name = os.path.splitext(os.path.basename(video))[0].replace(" ", "_")
    print(f"{os.path.basename(video)}: {total / fps:.0f} s, {total} frames -> about {per_video} photos")

    best, window, saved, kept_gray, scores = None, 0, 0, None, []
    index = 0
    while True:
        ok, frame = capture.read()
        last = not ok
        this_window = min(index * per_video // total, per_video - 1) if ok else per_video
        if this_window != window or last:
            # The stretch is over: save its sharpest frame, unless it repeats the last one kept.
            if best is not None:
                score, frame_index, image, gray = best
                if kept_gray is None or likeness(gray, kept_gray) < SAME_AS_LAST:
                    path = os.path.join(output, f"{name}_{frame_index:05d}.jpg")
                    cv2.imwrite(path, image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
                    kept_gray, saved = gray, saved + 1
                    scores.append(score)
            best, window = None, this_window
        if last:
            break
        h, w = frame.shape[:2]
        gray = cv2.cvtColor(cv2.resize(frame, (CHECK_WIDTH, int(h * CHECK_WIDTH / w))), cv2.COLOR_BGR2GRAY)
        score = sharpness(gray)
        if best is None or score > best[0]:
            best = (score, index, frame, gray)
        index += 1
    capture.release()
    print(f"  saved {saved} photos (sharpness {np.min(scores):.0f}-{np.max(scores):.0f})" if scores else "  saved none")
    return saved


def main():
    parser = argparse.ArgumentParser(description="Pick sharp photos out of videos, for the photo scan.")
    parser.add_argument("videos", help="a video, or a folder of videos")
    parser.add_argument("output", help="the photos folder (e.g. scan/photos)")
    parser.add_argument("--per-video", type=int, default=40, help="photos from each video (default 40)")
    args = parser.parse_args()

    if os.path.isdir(args.videos):
        videos = sorted(os.path.join(args.videos, n) for n in os.listdir(args.videos) if n.lower().endswith(VIDEO_TYPES))
    else:
        videos = [args.videos]
    if not videos:
        sys.exit(f"No videos in {args.videos}")
    os.makedirs(args.output, exist_ok=True)
    total = sum(frames_from_video(v, args.output, args.per_video) for v in videos)
    print(f"\n{total} photos in {os.path.abspath(args.output)}. Next: python check_photos.py \"{args.output}\"")


if __name__ == "__main__":
    main()
