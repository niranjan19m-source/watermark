#!/usr/bin/env python3
"""
view_qr_mark.py ? Pulls one frame from a watermarked video, crops the
QR watermark corner, and boosts contrast so the normally-invisible QR
pattern becomes visible as a PNG image you can open and look at.

Usage:
    python3 view_qr_mark.py --input protected_qr.mkv --frame 0 --output qr_check.png
"""
import argparse
import cv2
import numpy as np

from core.qr_watermark import qr_detail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--frame", type=int, default=0, help="Which frame number to grab")
    ap.add_argument("--output", default="qr_check.png")
    ap.add_argument("--position", default="top-left",
                    choices=["top-left", "top-right", "bottom-left", "bottom-right"])
    ap.add_argument("--size", type=int, default=200, help="Must match the embed --qr-size")
    ap.add_argument("--amplification", type=float, default=25.0)
    ap.add_argument("--avg-frames", type=int, default=60,
                    help="Average this many consecutive frames starting at --frame. "
                         "The QR is static while the scene moves, so averaging reveals it. "
                         "Use 1 to look at a single frame (much noisier).")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.input)
    if not cap.isOpened():
        raise SystemExit(f"Could not open {args.input}")

    s = args.size
    m = 16
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.frame)
    acc = None
    n = 0
    while n < max(1, args.avg_frames):
        ok, frame = cap.read()
        if not ok:
            break
        if acc is None:
            fh, fw = frame.shape[:2]
            ys = {"top": m, "bottom": max(0, fh - s - m)}
            xs = {"left": m, "right": max(0, fw - s - m)}
            vert, horiz = args.position.split("-")
            y0, x0 = ys[vert], xs[horiz]
            acc = np.zeros((s, s), dtype=np.float64)
        acc += qr_detail(frame[y0:y0 + s, x0:x0 + s].mean(axis=2))
        n += 1
    cap.release()
    if n == 0:
        raise SystemExit(f"Could not read frame {args.frame}")

    # Average the per-frame detail (scene cancels, QR stays), then boost contrast.
    boosted = np.clip((acc / n) * args.amplification + 128, 0, 255).astype(np.uint8)

    # Upscale so it's easy to see on screen (each QR "pixel" becomes a visible block)
    boosted_big = cv2.resize(boosted, (s * 4, s * 4), interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(args.output, boosted_big)
    print(f"Saved contrast-boosted watermark region to {args.output}")
    print("Open it with: open " + args.output)


if __name__ == "__main__":
    main()
