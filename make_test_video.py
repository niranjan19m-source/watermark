#!/usr/bin/env python3
"""
make_test_video.py — Generates a small synthetic test video so the
embed/extract pipeline can be demoed end-to-end without a real movie file.

Usage:
    python make_test_video.py --output sample_original.mkv --seconds 5 --fps 24
"""
import argparse

import cv2
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="sample_original.mkv")
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=360)
    ap.add_argument("--codec", default="FFV1")
    args = ap.parse_args()

    fourcc = cv2.VideoWriter_fourcc(*args.codec)
    writer = cv2.VideoWriter(args.output, fourcc, args.fps, (args.width, args.height))
    if not writer.isOpened():
        raise SystemExit(f"Could not open writer with codec '{args.codec}'.")

    n_frames = max(1, int(args.seconds * args.fps))
    for i in range(n_frames):
        frame = np.zeros((args.height, args.width, 3), dtype=np.uint8)
        grad = np.linspace(0, 255, args.width, dtype=np.uint8)
        frame[:, :, 0] = grad
        frame[:, :, 1] = 255 - grad
        cx = int((i / n_frames) * args.width)
        cy = args.height // 2 + int(50 * np.sin(i / 5))
        cv2.circle(frame, (cx, cy), 30, (255, 255, 255), -1)
        cv2.putText(frame, f"frame {i}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 0, 0), 2)
        writer.write(frame)
    writer.release()
    print(f"Wrote {n_frames} frames to {args.output}")


if __name__ == "__main__":
    main()
