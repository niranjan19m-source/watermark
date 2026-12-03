"""
payload.py
Builds and parses the forensic watermark payload embedded in video frames.

Payload layout (all fixed-width, big-endian):
    magic      : 4 bytes   b'WMK1'
    theatre_id : 16 bytes  UTF-8, NUL-padded/truncated
    session_id : 16 bytes  UTF-8, NUL-padded/truncated
    crc32      : 4 bytes   CRC32 of (magic + theatre_id + session_id)

Total: 40 bytes = 320 bits
"""
import struct
import zlib

MAGIC = b"WMK1"
FIELD_LEN = 16          # bytes reserved for theatre_id / session_id
PAYLOAD_LEN = len(MAGIC) + FIELD_LEN * 2 + 4    # 40 bytes
PAYLOAD_BITS = PAYLOAD_LEN * 8                  # 320 bits


class PayloadError(Exception):
    pass


def _pack_field(value: str) -> bytes:
    raw = value.encode("utf-8")[:FIELD_LEN]
    return raw.ljust(FIELD_LEN, b"\x00")


def build_payload(theatre_id: str, session_id: str = "") -> bytes:
    """Pack theatre_id + session_id + CRC32 into a fixed 40-byte payload."""
    body = MAGIC + _pack_field(theatre_id) + _pack_field(session_id)
    crc = zlib.crc32(body) & 0xFFFFFFFF
    payload = body + struct.pack(">I", crc)
    assert len(payload) == PAYLOAD_LEN
    return payload


def bytes_to_bits(data: bytes) -> list:
    bits = []
    for byte in data:
        for i in range(7, -1, -1):
            bits.append((byte >> i) & 1)
    return bits


def bits_to_bytes(bits: list) -> bytes:
    assert len(bits) % 8 == 0
    out = bytearray()
    for i in range(0, len(bits), 8):
        byte = 0
        for b in bits[i:i + 8]:
            byte = (byte << 1) | (1 if b else 0)
        out.append(byte)
    return bytes(out)


def parse_payload(data: bytes):
    """Returns (theatre_id, session_id, crc_ok: bool)."""
    if len(data) != PAYLOAD_LEN:
        raise PayloadError(f"expected {PAYLOAD_LEN} bytes, got {len(data)}")

    magic = data[0:4]
    theatre_raw = data[4:4 + FIELD_LEN]
    session_raw = data[4 + FIELD_LEN:4 + FIELD_LEN * 2]
    crc_stored = struct.unpack(">I", data[4 + FIELD_LEN * 2:])[0]
    crc_calc = zlib.crc32(data[:4 + FIELD_LEN * 2]) & 0xFFFFFFFF

    def clean(raw: bytes) -> str:
        return raw.split(b"\x00", 1)[0].decode("utf-8", errors="replace")

    magic_ok = magic == MAGIC
    crc_ok = magic_ok and (crc_stored == crc_calc)
    return clean(theatre_raw), clean(session_raw), crc_ok
