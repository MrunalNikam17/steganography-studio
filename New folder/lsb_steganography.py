"""
lsb_steganography.py
====================
Least Significant Bit (LSB) Steganography using NumPy + OpenCV.

Supports:
  • encode_text()  – hide text inside a cover image
  • decode_text()  – extract hidden text from a stego image
  • encode_image() – hide a secret image inside a cover image
  • decode_image() – extract a hidden image from a stego image
  • get_capacity() – max bytes that can be hidden

Header format: b'STEG' + type(1B) + length(4B big-endian) + data

Usage (CLI):
    python lsb_steganography.py encode cover.png "Secret msg" stego.png 1
    python lsb_steganography.py decode stego.png 1
"""

import cv2
import numpy as np
import os
import struct
import sys

# ─────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────
MARKER     = b'STEG'
TYPE_TEXT  = 0x00
TYPE_IMAGE = 0x01


# ─────────────────────────────────────────────────────────
# Capacity helper
# ─────────────────────────────────────────────────────────

def get_capacity(image: np.ndarray, bits_per_channel: int = 1) -> int:
    """
    Return maximum bytes that can be hidden.

    Formula:  (H × W × 3 × bpc) / 8
    At 1 bpc, a 512×512 image holds ~98 KB of secret data.
    """
    h, w = image.shape[:2]
    return (h * w * 3 * bits_per_channel) // 8


# ─────────────────────────────────────────────────────────
# Core bit embedding / extraction  (NumPy-vectorised)
# ─────────────────────────────────────────────────────────

def _bytes_to_bitstr(data: bytes) -> str:
    """Convert a bytes object → binary string  e.g. b'\x41' → '01000001'"""
    return ''.join(format(b, '08b') for b in data)


def _bitstr_to_bytes(bits: str) -> bytes:
    """Convert binary string → bytes  (ignores trailing incomplete byte)"""
    return bytes(int(bits[i:i+8], 2)
                 for i in range(0, len(bits) - 7, 8))


def _embed(img: np.ndarray, bit_string: str, bpc: int) -> np.ndarray:
    """
    Vectorised LSB embedding.

    For each pixel channel value, the lowest `bpc` bits are replaced
    by the next `bpc` bits from `bit_string`.

    Parameters
    ----------
    img        : H×W×3 uint8 ndarray (RGB)
    bit_string : payload as a '0'/'1' string
    bpc        : bits per channel (1–4)
    """
    stego = img.copy()
    flat  = stego.reshape(-1)                         # 1-D view
    mask  = np.uint8((1 << bpc) - 1)                 # e.g. 0b00000001

    n_px      = min(len(flat), (len(bit_string) + bpc - 1) // bpc)
    padded    = (bit_string + '0' * (n_px * bpc))[:n_px * bpc]

    # Convert char array '0'/'1' → int array
    bit_arr   = np.frombuffer(padded.encode(), dtype=np.uint8) - ord('0')
    bit_mat   = bit_arr.reshape(n_px, bpc)           # (n_px, bpc)

    # Each row of bpc bits → single integer value
    powers    = (2 ** np.arange(bpc - 1, -1, -1)).astype(np.uint8)
    chunks    = (bit_mat * powers).sum(axis=1).astype(np.uint8)

    flat[:n_px] = (flat[:n_px] & ~mask) | chunks
    return stego


def _extract(img: np.ndarray, bpc: int) -> str:
    """Extract all LSBs (bpc bits per channel) → binary string."""
    flat = img.reshape(-1)
    mask = (1 << bpc) - 1
    return ''.join(format(int(v) & mask, f'0{bpc}b') for v in flat)


# ─────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────

def encode_text(cover_path: str,
                message: str,
                output_path: str,
                bits_per_channel: int = 1) -> np.ndarray:
    """
    Embed a secret text message into a cover image.

    Parameters
    ----------
    cover_path       : Path to cover image (PNG/JPG/BMP)
    message          : Text to hide
    output_path      : Destination for stego image (PNG preferred)
    bits_per_channel : 1 (most invisible) … 4 (largest capacity)

    Returns
    -------
    stego : RGB numpy array
    """
    img = cv2.imread(cover_path)
    if img is None:
        raise FileNotFoundError(f"Cannot open cover image: {cover_path}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    msg_bytes = message.encode('utf-8')
    payload   = (MARKER
                 + bytes([TYPE_TEXT])
                 + struct.pack('>I', len(msg_bytes))
                 + msg_bytes)

    cap = get_capacity(img, bits_per_channel)
    if len(payload) > cap:
        raise OverflowError(
            f"Message too large!\n"
            f"  Need    : {len(payload):,} bytes\n"
            f"  Capacity: {cap:,} bytes  (use more bits-per-channel or a larger image)"
        )

    stego = _embed(img, _bytes_to_bitstr(payload), bits_per_channel)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    cv2.imwrite(output_path, cv2.cvtColor(stego, cv2.COLOR_RGB2BGR))

    print(f"\n[✓] Text encoded successfully")
    print(f"    Cover  : {cover_path}  ({img.shape[1]}×{img.shape[0]})")
    print(f"    Message: {len(msg_bytes)} bytes / {len(msg_bytes)} chars")
    print(f"    BPC    : {bits_per_channel}")
    print(f"    Output : {output_path}")
    return stego


def decode_text(stego_path: str,
                bits_per_channel: int = 1) -> str:
    """
    Extract hidden text from a stego image.

    Returns
    -------
    message : str
    """
    img = cv2.imread(stego_path)
    if img is None:
        raise FileNotFoundError(f"Cannot open stego image: {stego_path}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    bits = _extract(img, bits_per_channel)
    raw  = _bitstr_to_bytes(bits)

    if raw[:4] != MARKER:
        raise ValueError(
            "STEG marker not found.\n"
            "  → Check that bits_per_channel matches the encoder setting."
        )

    dtype  = raw[4]
    length = struct.unpack('>I', raw[5:9])[0]

    if dtype != TYPE_TEXT:
        raise TypeError("Payload is an image, not text. Use decode_image().")
    if length > len(raw) - 9:
        raise ValueError("Corrupted data or wrong bits-per-channel setting.")

    message = raw[9:9 + length].decode('utf-8')
    print(f"\n[✓] Text decoded successfully")
    print(f"    Length: {length} chars")
    print(f"    First 80 chars: {message[:80]}{'...' if len(message)>80 else ''}")
    return message


def encode_image(cover_path: str,
                 secret_path: str,
                 output_path: str,
                 bits_per_channel: int = 2) -> np.ndarray:
    """
    Hide a secret image inside a cover image.
    The secret image is automatically resized to fit capacity.

    Header: STEG + 0x01 + width(2B) + height(2B) + RGB bytes
    """
    cover  = cv2.cvtColor(cv2.imread(cover_path),  cv2.COLOR_BGR2RGB)
    secret = cv2.cvtColor(cv2.imread(secret_path), cv2.COLOR_BGR2RGB)

    HEADER_BYTES = len(MARKER) + 1 + 2 + 2    # 9 bytes overhead
    cap_px       = (get_capacity(cover, bits_per_channel) - HEADER_BYTES) // 3

    sh, sw = secret.shape[:2]
    if sh * sw > cap_px:
        scale  = np.sqrt(cap_px / (sh * sw))
        sw     = max(1, int(sw * scale))
        sh     = max(1, int(sh * scale))
        secret = cv2.resize(secret, (sw, sh), interpolation=cv2.INTER_AREA)
        print(f"    [!] Secret resized to fit: {sw}×{sh}")

    payload = (MARKER
               + bytes([TYPE_IMAGE])
               + struct.pack('>HH', sw, sh)
               + secret.flatten().tobytes())

    stego = _embed(cover, _bytes_to_bitstr(payload), bits_per_channel)
    cv2.imwrite(output_path, cv2.cvtColor(stego, cv2.COLOR_RGB2BGR))

    print(f"\n[✓] Image encoded successfully")
    print(f"    Cover : {cover.shape[1]}×{cover.shape[0]}, BPC={bits_per_channel}")
    print(f"    Secret: {sw}×{sh} px → {output_path}")
    return stego


def decode_image(stego_path: str,
                 bits_per_channel: int = 2,
                 save_path: str = None) -> np.ndarray:
    """
    Extract a hidden image from a stego image.

    Returns
    -------
    secret : RGB numpy array
    """
    img  = cv2.cvtColor(cv2.imread(stego_path), cv2.COLOR_BGR2RGB)
    bits = _extract(img, bits_per_channel)
    raw  = _bitstr_to_bytes(bits)

    if raw[:4] != MARKER:
        raise ValueError("No STEG marker found.")

    dtype = raw[4]
    if dtype != TYPE_IMAGE:
        raise TypeError("Payload is text, not an image. Use decode_text().")

    sw, sh   = struct.unpack('>HH', raw[5:9])
    n_bytes  = sw * sh * 3
    px_bytes = raw[9:9 + n_bytes]
    secret   = np.frombuffer(px_bytes, dtype=np.uint8).reshape((sh, sw, 3)).copy()

    if save_path:
        cv2.imwrite(save_path, cv2.cvtColor(secret, cv2.COLOR_RGB2BGR))
        print(f"[✓] Secret image saved → {save_path}")

    print(f"\n[✓] Image decoded: {sw}×{sh} px")
    return secret


# ─────────────────────────────────────────────────────────
# CLI  (python lsb_steganography.py <cmd> ...)
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    def usage():
        print(__doc__)
        print("Examples:")
        print("  python lsb_steganography.py encode  cover.png  \"Hello!\"  stego.png  1")
        print("  python lsb_steganography.py decode  stego.png  1")
        print("  python lsb_steganography.py test")
        sys.exit(1)

    if len(sys.argv) < 2:
        usage()

    cmd = sys.argv[1].lower()

    if cmd == 'encode':
        if len(sys.argv) < 5:
            usage()
        bpc  = int(sys.argv[5]) if len(sys.argv) > 5 else 1
        stego = encode_text(sys.argv[2], sys.argv[3], sys.argv[4], bpc)

    elif cmd == 'decode':
        if len(sys.argv) < 3:
            usage()
        bpc = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        msg = decode_text(sys.argv[2], bpc)
        print(f"\nDecoded message:\n{'─'*40}\n{msg}\n{'─'*40}")

    elif cmd == 'test':
        # Self-test using a generated cover image
        print("Running self-test …")
        cover = np.random.randint(100, 200, (256, 256, 3), dtype=np.uint8)
        os.makedirs('output', exist_ok=True)
        cv2.imwrite('output/test_cover.png', cover)

        secret = "Steganography Studio — LSB self-test ✓"
        encode_text('output/test_cover.png', secret, 'output/test_stego.png', 1)
        decoded = decode_text('output/test_stego.png', 1)

        assert decoded == secret, f"MISMATCH!\n  In : {secret}\n  Out: {decoded}"
        print("\n[✓] Self-test PASSED — encode → decode roundtrip OK")

    else:
        usage()
