#!/usr/bin/env python3
"""
embed.py — Embed an invisible forensic watermark (Theatre ID + secret Key)
into a movie file:

    Original Movie -> Invisible Watermark (Theatre ID + Key) -> Protected Movie
                    -> [optional] Periodic QR Mark

Usage:
    python embed.py --input original.mp4 --output protected.mkv \
        --theatre-id "TH-0472" --key "studio-secret-key" \
        [--session-id "SCR-2026-09-24-01"] [--qr] [--qr-interval-sec 30]

IMPORTANT: the output must use a LOSSLESS (or near-lossless) codec, or the
LSB watermark will be destroyed by compression. Default is FFV1 (lossless,
put it in a .mkv container). See README.md > Limitations.
"""
import argparse
import sys

import cv2

from core.payload import build_payload, bytes_to_bits, PAYLOAD_BITS
from core.lsb_watermark import derive_positions, embed_frame
from core.qr_watermark import (generate_qr_array, embed_qr_in_frame, embed_visible_qr,
                               qr_corner, QR_AVAILABLE)
from core.progress import progress_bar


def main():
    ap = argparse.ArgumentParser(description="Embed a forensic watermark into a video.")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--theatre-id", required=True)
    ap.add_argument("--key", required=True, help="Secret embedding key (keep private!)")
    ap.add_argument("--session-id", default="", help="Optional screening/session identifier")
    ap.add_argument("--codec", default="FFV1",
                     help="FourCC for the output codec. Lossless recommended (e.g. FFV1 -> .mkv).")
    ap.add_argument("--qr", action="store_true", help="Also embed a periodic low-amplitude QR mark")
    ap.add_argument("--qr-interval-sec", type=float, default=30.0)
    ap.add_argument("--qr-duration-sec", type=float, default=1.0,
                     help="How long the QR mark stays embedded at each interval (default 1s, "
                          "so any frame in that window carries it)")
    ap.add_argument("--qr-amplitude", type=int, default=4,
                     help="Hidden style only: brightness change of the QR pattern")
    ap.add_argument("--qr-style", default="visible", choices=["visible", "hidden"],
                     help="visible: solid black/white QR a phone can scan (default). "
                          "hidden: faint +/-amplitude pattern, only readable with view/extract tools.")
    ap.add_argument("--qr-size", type=int, default=200, help="QR width/height in pixels")
    ap.add_argument("--qr-position", default="top-left",
                     choices=["top-left", "top-right", "bottom-left", "bottom-right"],
                     help="Which corner of the frame holds the QR mark")
    ap.add_argument("--qr-data", default=None,
                     help="Exact text to encode in the QR mark, e.g. "
                          "\"id=5432,usn1=nnm24cb041,usn2=nnm24cb071\". "
                          "If omitted, the QR encodes THEATRE:<theatre-id>|SESSION:<session-id>.")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.input)
    if not cap.isOpened():
        sys.exit(f"Could not open input video: {args.input}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    payload = build_payload(args.theatre_id, args.session_id)
    bits = bytes_to_bits(payload)
    positions = derive_positions(args.key, (height, width), PAYLOAD_BITS)

    qr_arr = None
    qr_interval_frames = None
    qr_duration_frames = None
    if args.qr:
        if not QR_AVAILABLE:
            sys.exit("--qr requested but 'qrcode' is not installed (pip install qrcode[pil]).")
        if args.qr_data is not None:
            qr_data = args.qr_data
        else:
            qr_data = f"THEATRE:{args.theatre_id}|SESSION:{args.session_id}"
        qr_arr = generate_qr_array(qr_data, size=args.qr_size)
        qr_interval_frames = max(1, int(round(fps * args.qr_interval_sec)))
        qr_duration_frames = max(1, int(round(fps * args.qr_duration_sec)))
        qr_pos = qr_corner(args.qr_position, width, height, size=args.qr_size)

    fourcc = cv2.VideoWriter_fourcc(*args.codec)
    writer = cv2.VideoWriter(args.output, fourcc, fps, (width, height))
    if not writer.isOpened():
        sys.exit(f"Could not open writer with codec '{args.codec}'. Try --codec FFV1 (mkv) or mp4v (demo only).")

    frame_idx = 0
    bar = progress_bar(total=total_frames if total_frames > 0 else None, desc="Embedding")
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        qr_on = qr_arr is not None and (frame_idx % qr_interval_frames) < qr_duration_frames
        if qr_on and args.qr_style == "visible":
            # Paint the QR first, then write the LSB bits, so the bits land on the
            # final pixels inside the QR box (the QR changes each pixel by at most 1 level).
            frame = embed_visible_qr(frame, qr_arr, corner=qr_pos)
        watermarked = embed_frame(frame, bits, positions)
        if qr_on and args.qr_style == "hidden":
            watermarked = embed_qr_in_frame(watermarked, qr_arr, corner=qr_pos,
                                             amplitude=args.qr_amplitude)
        writer.write(watermarked)
        frame_idx += 1
        bar.update(1)
    bar.close()
    cap.release()
    writer.release()

    print(f"Done. Embedded theatre_id={args.theatre_id!r} session_id={args.session_id!r}")
    print(f"Wrote {frame_idx} frames to {args.output}")
    if args.qr:
        print(f"QR text: {qr_data!r}")
        print(f"Periodic QR mark embedded every {args.qr_interval_sec}s, "
              f"held for {args.qr_duration_sec}s each time "
              f"({qr_duration_frames} of every {qr_interval_frames} frames)")


if __name__ == "__main__":
    main()
