"""
lsb_watermark.py
Spatial-domain LSB watermarking: embeds/extracts single bits into the
least-significant bit of chosen (row, col, channel) pixel locations.

Pixel locations are derived deterministically from a secret key, so the
embedder and extractor agree on *where* to look without ever transmitting
coordinates. This is the "Key" in the architecture diagram: the same
studio-side secret is used for every print, while the payload bits
(theatre ID + session ID) are what changes per copy.
"""
import hashlib
import numpy as np


def _seed_from_key(key: str, salt: str = "") -> int:
    digest = hashlib.sha256((key + salt).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def derive_positions(key: str, frame_shape, n_bits: int, margin: int = 8):
    """
    Deterministically pick n_bits unique (y, x, channel) pixel locations
    inside a frame of `frame_shape`, seeded by `key`. `margin` keeps the
    watermark away from the extreme frame edges (a common crop / letterbox
    region on pirated copies).
    """
    h, w = frame_shape[0], frame_shape[1]
    rng = np.random.default_rng(_seed_from_key(key, "positions"))

    y_lo, y_hi = margin, h - margin
    x_lo, x_hi = margin, w - margin
    if y_hi <= y_lo or x_hi <= x_lo:
        raise ValueError("frame too small for requested margin")

    positions = []
    seen = set()
    while len(positions) < n_bits:
        y = int(rng.integers(y_lo, y_hi))
        x = int(rng.integers(x_lo, x_hi))
        c = int(rng.integers(0, 3))
        key_ = (y, x, c)
        if key_ in seen:
            continue
        seen.add(key_)
        positions.append(key_)
    return positions


def embed_frame(frame: np.ndarray, bits, positions) -> np.ndarray:
    """Returns a new frame with `bits` written into the LSBs at `positions`."""
    out = frame.copy()
    for (y, x, c), bit in zip(positions, bits):
        out[y, x, c] = (out[y, x, c] & 0xFE) | (1 if bit else 0)
    return out


def read_bits(frame: np.ndarray, positions):
    """Reads the LSB at each position; returns a list of 0/1 ints."""
    return [int(frame[y, x, c] & 1) for (y, x, c) in positions]
