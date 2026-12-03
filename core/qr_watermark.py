"""
qr_watermark.py
Optional low-amplitude periodic QR watermark. A QR code encoding the
theatre ID is blended into a fixed region of the frame at very low
amplitude every N seconds, so it is not visible during normal playback
but can be recovered by boosting local contrast in that region.

This is a secondary, independent signal on top of the LSB watermark.
It is still NOT robust to camcording or heavy re-encoding — see the
"Limitations" section in README.md.
"""
import numpy as np

try:
    import qrcode
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    from pyzbar.pyzbar import decode as zbar_decode
    ZBAR_AVAILABLE = True
except ImportError:
    ZBAR_AVAILABLE = False


def generate_qr_array(data: str, size: int = 96) -> np.ndarray:
    """Returns an (size, size) float array, 0.0 = black .. 1.0 = white."""
    if not (QR_AVAILABLE and PIL_AVAILABLE):
        raise RuntimeError("qrcode/Pillow not installed; pip install qrcode[pil]")
    qr = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("L")
    img = img.resize((size, size), Image.NEAREST)
    return np.asarray(img, dtype=np.float32) / 255.0


def embed_visible_qr(frame: np.ndarray, qr_arr: np.ndarray, corner=(16, 16)) -> np.ndarray:
    """
    Paints a solid black-and-white QR (with its white quiet zone) into the
    corner. Readable by phone cameras and QR apps on the playing video.
    """
    out = frame.copy()
    y0, x0 = corner
    h, w = qr_arr.shape
    img = np.where(qr_arr < 0.5, 0, 255).astype(np.uint8)
    out[y0:y0 + h, x0:x0 + w, :] = img[:, :, None]
    return out


def decode_plain(region: np.ndarray):
    """Decodes a QR straight from a grey (uint8) region, no processing."""
    if not (ZBAR_AVAILABLE and PIL_AVAILABLE):
        raise RuntimeError("pyzbar/Pillow not installed; pip install pyzbar")
    results = zbar_decode(Image.fromarray(region.astype(np.uint8)))
    return [r.data.decode("utf-8", errors="replace") for r in results]


def embed_qr_in_frame(frame: np.ndarray, qr_arr: np.ndarray, corner=(16, 16),
                       amplitude: int = 4) -> np.ndarray:
    """
    Blends qr_arr into `frame` at `corner` (y, x) top-left, nudging pixel
    brightness by +/- `amplitude` (out of 255) depending on whether the QR
    pixel is black or white. Kept subtle so it isn't visually obvious.
    """
    out = frame.copy().astype(np.int16)
    y0, x0 = corner
    h, w = qr_arr.shape
    delta = np.where(qr_arr < 0.5, -amplitude, amplitude).astype(np.int16)
    region = out[y0:y0 + h, x0:x0 + w, :]
    for ch in range(3):
        region[:, :, ch] = np.clip(region[:, :, ch] + delta, 0, 255)
    out[y0:y0 + h, x0:x0 + w, :] = region
    return out.astype(np.uint8)


def try_decode_region(frame: np.ndarray, corner=(16, 16), size: int = 96,
                       amplification: float = 25.0):
    """
    Attempts to recover a QR code from the watermark region by boosting
    local contrast, then running a zbar decode. Returns a list of decoded
    strings (empty if nothing was found).
    """
    if not (ZBAR_AVAILABLE and PIL_AVAILABLE):
        raise RuntimeError("pyzbar/Pillow not installed; pip install pyzbar")
    y0, x0 = corner
    region = frame[y0:y0 + size, x0:x0 + size].astype(np.float32)
    gray = region.mean(axis=2)
    gray -= gray.mean()
    gray = np.clip(gray * amplification + 128, 0, 255).astype(np.uint8)
    results = zbar_decode(Image.fromarray(gray))
    return [r.data.decode("utf-8", errors="replace") for r in results]


def qr_detail(region: np.ndarray) -> np.ndarray:
    """
    Removes fine scene texture from ONE frame's QR corner (grey, float).
    Single frames of real footage are too busy for a plain contrast boost:
    natural texture saturates and hides the +/-amplitude QR pattern.
    Subtracting a light blur keeps the QR pattern and drops much of the scene.
    Apply this per frame, then average over the QR window with qr_average.
    """
    import cv2
    region = region.astype(np.float32)
    return region - cv2.GaussianBlur(region, (0, 0), sigmaX=1.5)


def decode_averaged_region(detail_mean: np.ndarray, size: int = 96,
                           amplification: float = 25.0):
    """
    Decodes a QR mark from the average of qr_detail() over a QR window.
    The QR pattern is static while the scene moves, so averaging cancels the
    scene and leaves the +/-amplitude QR pattern, which is then contrast-boosted.
    """
    if not (ZBAR_AVAILABLE and PIL_AVAILABLE):
        raise RuntimeError("pyzbar/Pillow not installed; pip install pyzbar")
    gray = np.clip(detail_mean * amplification + 128, 0, 255).astype(np.uint8)
    results = zbar_decode(Image.fromarray(gray))
    return [r.data.decode("utf-8", errors="replace") for r in results]


def qr_corner(position: str, frame_w: int, frame_h: int, size: int = 96, margin: int = 16):
    """Returns the (y, x) top-left corner for the QR region at the chosen position."""
    top = margin
    bottom = frame_h - size - margin
    left = margin
    right = frame_w - size - margin
    table = {
        "top-left": (top, left),
        "top-right": (top, right),
        "bottom-left": (bottom, left),
        "bottom-right": (bottom, right),
    }
    if position not in table:
        raise ValueError(f"unknown QR position: {position}")
    y, x = table[position]
    return max(0, y), max(0, x)
