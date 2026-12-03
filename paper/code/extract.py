#!/usr/bin/env python3
"""
extract.py ? Extract the forensic watermark from a suspected pirated copy
and identify the source theatre:

    Suspected Copy -> Watermark Extractor -> Theatre ID / Key -> Source Identification

Usage:
    python extract.py --input suspected_copy.mkv --key "studio-secret-key" \
        [--max-frames 500] [--qr] [--qr-interval-sec 30]
"""
import argparse
import sys

import cv2
import numpy as np

from core.payload import parse_payload, bits_to_bytes, PAYLOAD_BITS, PayloadError
from core.lsb_watermark import derive_positions, read_bits
from core.qr_watermark import (decode_averaged_region, decode_plain, qr_detail,
                               qr_corner, ZBAR_AVAILABLE)
from core.progress import progress_bar


def sample_frame_indices(total_frames: int, max_frames: int):
    """Evenly spaced frame indices to sample, or None to read every frame."""
    if total_frames <= 0 or total_frames <= max_frames:
        return None
    step = total_frames / max_frames
    return set(int(i * step) for i in range(max_frames))


def main():
    ap = argparse.ArgumentParser(description="Extract forensic watermark from a video.")
    ap.add_argument("--input", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--max-frames", type=int, default=500,
                     help="Cap on frames sampled for the LSB majority vote (speed vs. accuracy)")
    ap.add_argument("--qr", action="store_true", help="Also scan for the periodic QR mark")
    ap.add_argument("--qr-interval-sec", type=float, default=30.0)
    ap.add_argument("--qr-duration-sec", type=float, default=1.0,
                     help="Must match the --qr-duration-sec used when embedding")
    ap.add_argument("--qr-position", default="top-left",
                     choices=["top-left", "top-right", "bottom-left", "bottom-right"])
    ap.add_argument("--qr-size", type=int, default=200, help="Must match the embed --qr-size")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.input)
    if not cap.isOpened():
        sys.exit(f"Could not open input video: {args.input}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    positions = derive_positions(args.key, (height, width), PAYLOAD_BITS)
    qr_size = args.qr_size
    qr_pos = qr_corner(args.qr_position, width, height, size=qr_size)
    wanted = sample_frame_indices(total_frames, args.max_frames)

    vote_ones = np.zeros(PAYLOAD_BITS, dtype=np.int64)
    vote_total = np.zeros(PAYLOAD_BITS, dtype=np.int64)

    qr_hits = {}
    qr_interval_frames = max(1, int(round(fps * args.qr_interval_sec))) if args.qr else None
    qr_duration_frames = max(1, int(round(fps * args.qr_duration_sec))) if args.qr else None
    if args.qr and not ZBAR_AVAILABLE:
        print("Warning: --qr requested but 'pyzbar' is not installed; skipping QR scan.", file=sys.stderr)
        args.qr = False

    # window index -> [sum of QR-corner detail, number of frames, first raw frame region]
    qr_windows = {}

    frame_idx = 0
    frames_used = 0
    bar = progress_bar(total=total_frames if total_frames > 0 else None, desc="Scanning")
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if wanted is None or frame_idx in wanted:
            bits = read_bits(frame, positions)
            vote_ones += np.array(bits, dtype=np.int64)
            vote_total += 1
            frames_used += 1
        if args.qr and (frame_idx % qr_interval_frames) < qr_duration_frames:
            # Every frame of each QR window is accumulated, not just samples,
            # so the averaging cancels the moving scene behind the QR.
            y0, x0 = qr_pos
            raw = frame[y0:y0 + qr_size, x0:x0 + qr_size].mean(axis=2)
            win = frame_idx // qr_interval_frames
            if win not in qr_windows:
                qr_windows[win] = [np.zeros(raw.shape, np.float32), 0, raw.astype(np.uint8)]
            qr_windows[win][0] += qr_detail(raw)
            qr_windows[win][1] += 1
        frame_idx += 1
        bar.update(1)
    bar.close()
    cap.release()

    if args.qr:
        for win, (acc, n, first_raw) in sorted(qr_windows.items()):
            # Visible QR: a plain scan of one frame works. Faint QR: averaged decode.
            hits = decode_plain(first_raw) or decode_averaged_region(acc / n, size=qr_size)
            for hit in hits:
                qr_hits[hit] = qr_hits.get(hit, 0) + 1

    if frames_used == 0:
        sys.exit("No frames were read from the input; cannot extract.")

    decoded_bits = (vote_ones * 2 >= vote_total).astype(int).tolist()
    payload_bytes = bits_to_bytes(decoded_bits)
    agreement = np.maximum(vote_ones, vote_total - vote_ones) / vote_total
    confidence = float(agreement.mean())

    print(f"\nSampled {frames_used} frame(s) for the LSB majority vote.")
    print("=== LSB Watermark ===")
    try:
        theatre_id, session_id, crc_ok = parse_payload(payload_bytes)
        print(f"  Theatre ID : {theatre_id!r}")
        print(f"  Session ID : {session_id!r}")
        print(f"  Checksum   : {'OK' if crc_ok else 'FAILED (result may be unreliable)'}")
        print(f"  Bit agreement confidence: {confidence:.1%}")
    except PayloadError as e:
        print(f"  Could not parse payload: {e}")
        print(f"  Bit agreement confidence: {confidence:.1%}")

    if args.qr:
        print("=== Periodic QR Watermark ===")
        if qr_hits:
            for data, count in sorted(qr_hits.items(), key=lambda kv: -kv[1]):
                print(f"  {data!r}  (decoded from {count} QR window(s))")
        else:
            print("  No QR mark recovered.")


if __name__ == "__main__":
    main()
