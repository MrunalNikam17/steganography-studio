"""
dct_steganography.py
====================
DCT (Discrete Cosine Transform) Steganography using SciPy + OpenCV.

Method:
  1. Split image into 8×8 blocks
  2. Apply 2-D DCT to each block (JPEG-style)
  3. Embed bits in mid-frequency coefficients (imperceptible changes)
  4. Inverse DCT to reconstruct the stego image

Why mid-frequency?
  • DC (0,0) controls overall brightness — don't touch
  • High-frequency (7,7) is removed by JPEG compression — not robust
  • Mid-frequency (diagonal of zigzag) survives compression and is subtle

Header format: b'DCTS' + length(4B big-endian) + text data

Usage (CLI):
    python dct_steganography.py encode cover.png "Secret msg" stego.png
    python dct_steganography.py decode stego.png
"""

import cv2
import numpy as np
import os
import struct
import sys
import matplotlib
import matplotlib.pyplot as plt
from scipy.fft import dctn, idctn

matplotlib.rcParams.update({
    'figure.facecolor': '#0d0d1a',
    'axes.facecolor':   '#13132a',
    'axes.edgecolor':   '#3a3a6a',
    'axes.labelcolor':  '#94a3b8',
    'xtick.color':      '#64748b',
    'ytick.color':      '#64748b',
    'text.color':       '#e2e8f0',
    'grid.color':       '#2a2a5a',
})

# ─────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────
MARKER    = b'DCTS'
BLOCK     = 8
STRENGTH  = 20      # Quantisation step — higher = less visual change

# Mid-frequency DCT coefficient positions (zigzag order)
# Skip DC (0,0); target positions that JPEG also uses
MID_FREQ  = [(0,3),(1,2),(2,1),(3,0),
             (0,4),(1,3),(2,2),(3,1),(4,0),
             (0,5),(1,4),(2,3),(3,2),(4,1)]


# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

def _load_rgb(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Cannot open: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def _bytes_to_bitstr(data: bytes) -> str:
    return ''.join(format(b, '08b') for b in data)


def _bitstr_to_bytes(bits: str) -> bytes:
    return bytes(int(bits[i:i+8], 2)
                 for i in range(0, len(bits) - 7, 8))


def get_capacity(w: int, h: int) -> int:
    """
    Max bytes that can be hidden via DCT.
    Each 8×8 block carries len(MID_FREQ) bits.
    """
    bx = w // BLOCK
    by = h // BLOCK
    total_bits = bx * by * len(MID_FREQ)
    return max(0, total_bits // 8 - len(MARKER) - 4)   # minus header


# ─────────────────────────────────────────────────────────
# 2-D DCT / IDCT  (via SciPy — 'ortho' normalisation)
# ─────────────────────────────────────────────────────────

def _dct2(block: np.ndarray) -> np.ndarray:
    """2-D DCT-II on an 8×8 block (orthonormal)."""
    return dctn(block.astype(np.float64), norm='ortho')


def _idct2(coeffs: np.ndarray) -> np.ndarray:
    """2-D inverse DCT-II (orthonormal)."""
    return idctn(coeffs, norm='ortho')


# ─────────────────────────────────────────────────────────
# Core encode / decode
# ─────────────────────────────────────────────────────────

def encode(cover_path: str,
           message: str,
           output_path: str,
           strength: int = STRENGTH) -> np.ndarray:
    """
    Embed a secret text message using DCT steganography.

    Algorithm
    ---------
    For each 8×8 block in the Red channel:
      1. Apply 2-D DCT
      2. For each mid-freq position, quantise the coefficient
      3. Make quantised value ODD for bit=1, EVEN for bit=0
      4. Dequantise and apply IDCT
      5. Write back to image

    Parameters
    ----------
    cover_path : Path to cover image (PNG/BMP best)
    message    : Secret text
    output_path: Destination for stego image
    strength   : Quantisation step (10–30 is a good range)
    """
    img  = _load_rgb(cover_path).astype(np.float64)
    h, w = img.shape[:2]

    msg_bytes = message.encode('utf-8')
    payload   = MARKER + struct.pack('>I', len(msg_bytes)) + msg_bytes
    bit_str   = _bytes_to_bitstr(payload)

    cap = get_capacity(w, h)
    if len(payload) > cap:
        raise OverflowError(
            f"Message too large for DCT encoding!\n"
            f"  Need    : {len(payload)} bytes\n"
            f"  Capacity: {cap} bytes\n"
            f"  Tip     : Use LSB for larger messages or a bigger image."
        )

    stego = img.copy()
    bx    = w // BLOCK
    by    = h // BLOCK
    bi    = 0                    # global bit index

    for row in range(by):
        if bi >= len(bit_str):
            break
        for col in range(bx):
            if bi >= len(bit_str):
                break

            y0, x0 = row * BLOCK, col * BLOCK
            block   = stego[y0:y0+BLOCK, x0:x0+BLOCK, 0]  # Red channel
            D       = _dct2(block)

            for (r, c) in MID_FREQ:
                if bi >= len(bit_str):
                    break
                bit = int(bit_str[bi]); bi += 1

                q = round(D[r, c] / strength)
                # Enforce parity: even for 0, odd for 1
                if (abs(q) % 2) != bit:
                    q += 1 if q >= 0 else -1
                D[r, c] = q * strength

            restored = _idct2(D)
            stego[y0:y0+BLOCK, x0:x0+BLOCK, 0] = restored

    stego = np.clip(stego, 0, 255).astype(np.uint8)
    cv2.imwrite(output_path, cv2.cvtColor(stego, cv2.COLOR_RGB2BGR))

    print(f"\n[✓] DCT encode complete")
    print(f"    Cover    : {cover_path}  ({w}×{h})")
    print(f"    Message  : {len(msg_bytes)} bytes")
    print(f"    Strength : {strength}")
    print(f"    Output   : {output_path}")
    return stego


def decode(stego_path: str,
           strength: int = STRENGTH) -> str:
    """
    Extract hidden text from a DCT-stego image.
    """
    img  = _load_rgb(stego_path).astype(np.float64)
    h, w = img.shape[:2]

    bx      = w // BLOCK
    by      = h // BLOCK
    max_bits = (len(MARKER) + 4 + 65536) * 8
    bits     = []

    for row in range(by):
        if len(bits) >= max_bits:
            break
        for col in range(bx):
            if len(bits) >= max_bits:
                break

            y0, x0 = row * BLOCK, col * BLOCK
            block   = img[y0:y0+BLOCK, x0:x0+BLOCK, 0]
            D       = _dct2(block)

            for (r, c) in MID_FREQ:
                q    = round(D[r, c] / strength)
                bits.append('1' if abs(q) % 2 == 1 else '0')

    bit_str = ''.join(bits)
    raw     = _bitstr_to_bytes(bit_str)

    if raw[:4] != MARKER:
        raise ValueError(
            "DCT marker 'DCTS' not found.\n"
            "  → Ensure the stego image was encoded with DCT method\n"
            "    and the same strength value."
        )

    length = struct.unpack('>I', raw[4:8])[0]
    if length > len(raw) - 8:
        raise ValueError("Corrupted DCT data or wrong strength value.")

    message = raw[8:8 + length].decode('utf-8')
    print(f"\n[✓] DCT decode complete — {length} chars extracted")
    return message


# ─────────────────────────────────────────────────────────
# Visualize DCT blocks
# ─────────────────────────────────────────────────────────

def visualize_dct_blocks(image_path: str,
                         n_blocks: int = 3,
                         save_path: str = None):
    """
    Show the DCT coefficient matrix for sample 8×8 blocks.
    Demonstrates which coefficients carry the hidden data.
    """
    img = _load_rgb(image_path).astype(np.float64)
    h, w = img.shape[:2]

    fig, axes = plt.subplots(n_blocks, 3, figsize=(14, 4 * n_blocks))
    fig.suptitle(
        'DCT Block Visualization\n'
        'Left: original block | Middle: DCT coefficients (log scale) | Right: mid-freq positions',
        fontsize=12, fontweight='bold', color='#e2e8f0'
    )

    rng = np.random.default_rng(42)
    positions = [(rng.integers(0, h//BLOCK)*BLOCK, rng.integers(0, w//BLOCK)*BLOCK)
                 for _ in range(n_blocks)]

    for idx, (y0, x0) in enumerate(positions):
        row = axes[idx] if n_blocks > 1 else axes
        block = img[y0:y0+BLOCK, x0:x0+BLOCK, 0]
        D     = _dct2(block)

        # Original block
        row[0].imshow(block, cmap='gray', vmin=0, vmax=255)
        row[0].set_title(f'Block ({x0},{y0})  Red channel', fontsize=9, color='#94a3b8')
        row[0].axis('off')

        # DCT coefficients (log-magnitude)
        logD = np.log1p(np.abs(D))
        im1 = row[1].imshow(logD, cmap='plasma')
        row[1].set_title('DCT Coefficients (log₁₀|D|)', fontsize=9, color='#9d65ff')
        plt.colorbar(im1, ax=row[1], fraction=0.046)
        row[1].axis('off')

        # Highlight mid-frequency positions
        mask = np.zeros((BLOCK, BLOCK))
        for (r, c) in MID_FREQ:
            mask[r, c] = 1
        row[2].imshow(mask, cmap='Blues', vmin=0, vmax=1)
        row[2].set_title('Data-bearing coefficients (blue)', fontsize=9, color='#60a5fa')
        for (r, c) in MID_FREQ:
            row[2].text(c, r, f'{D[r,c]:.0f}', ha='center', va='center',
                        fontsize=6, color='white')
        row[2].axis('off')

    plt.tight_layout()
    if save_path:
        os.makedirs(os.path.dirname(os.path.abspath(save_path)), exist_ok=True)
        fig.savefig(save_path, dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
        print(f"[✓] Saved → {save_path}")
    plt.show()
    return fig


def compare_lsb_vs_dct(cover_path: str,
                        message: str,
                        output_dir: str = 'output'):
    """
    Encode the same message with both LSB and DCT, then compare results.
    Shows PSNR, MSE, and visual differences.
    """
    from lsb_steganography import encode_text as lsb_encode
    from metrics import calculate_psnr, calculate_mse, calculate_ssim

    os.makedirs(output_dir, exist_ok=True)

    orig  = _load_rgb(cover_path).astype(np.float64)

    # LSB encode
    lsb_path = os.path.join(output_dir, 'stego_lsb_1bit.png')
    lsb_encode(cover_path, message, lsb_path, bits_per_channel=1)

    # DCT encode
    dct_path = os.path.join(output_dir, 'stego_dct.png')
    encode(cover_path, message, dct_path)

    lsb_img = _load_rgb(lsb_path).astype(np.float64)
    dct_img = _load_rgb(dct_path).astype(np.float64)

    results = {
        'LSB (1-bit)': {
            'psnr': calculate_psnr(orig, lsb_img),
            'mse':  calculate_mse(orig, lsb_img),
            'ssim': calculate_ssim(orig, lsb_img),
        },
        'DCT': {
            'psnr': calculate_psnr(orig, dct_img),
            'mse':  calculate_mse(orig, dct_img),
            'ssim': calculate_ssim(orig, dct_img),
        },
    }

    # Visual comparison
    fig, axes = plt.subplots(2, 4, figsize=(18, 9))
    fig.suptitle(
        'LSB vs DCT Steganography Comparison\n'
        'Both methods hide the same message — compare visual quality',
        fontsize=13, fontweight='bold', color='#e2e8f0'
    )

    orig_u8 = orig.astype(np.uint8)
    lsb_u8  = lsb_img.astype(np.uint8)
    dct_u8  = dct_img.astype(np.uint8)
    diff_lsb = np.clip(np.abs(orig - lsb_img) * 20, 0, 255).astype(np.uint8)
    diff_dct = np.clip(np.abs(orig - dct_img) * 20, 0, 255).astype(np.uint8)

    for ax, img_data, title, color in [
        (axes[0][0], orig_u8,  'Original',          '#94a3b8'),
        (axes[0][1], lsb_u8,   'LSB Stego (1-bit)', '#9d65ff'),
        (axes[0][2], diff_lsb, 'LSB Diff ×20',      '#06b6d4'),
        (axes[1][0], orig_u8,  'Original',           '#94a3b8'),
        (axes[1][1], dct_u8,   'DCT Stego',          '#f59e0b'),
        (axes[1][2], diff_dct, 'DCT Diff ×20',       '#10b981'),
    ]:
        pass  # handled below

    data_list = [
        (axes[0], [orig_u8, lsb_u8, diff_lsb], 'LSB', results['LSB (1-bit)'], '#9d65ff'),
        (axes[1], [orig_u8, dct_u8, diff_dct],  'DCT', results['DCT'],          '#f59e0b'),
    ]

    for (row_axes, imgs, method, res, color) in data_list:
        titles = ['Original', f'{method} Stego', f'{method} Diff ×20']
        for ax, img_data, t in zip(row_axes[:3], imgs, titles):
            ax.imshow(img_data)
            ax.set_title(t, color=color if 'Stego' in t else '#94a3b8', fontsize=10)
            ax.axis('off')

        stat_ax = row_axes[3]
        stat_ax.axis('off')
        p_str = f"{res['psnr']:.2f} dB"
        stat_ax.text(0.08, 0.9,
            f"{method} METRICS\n{'─'*20}\n\n"
            f"PSNR = {p_str}\n"
            f"MSE  = {res['mse']:.4f}\n"
            f"SSIM = {res['ssim']:.4f}",
            transform=stat_ax.transAxes, va='top',
            fontsize=11, fontfamily='monospace', color='#e2e8f0',
            bbox=dict(boxstyle='round', facecolor='#1a1a44', edgecolor=color, linewidth=2))

    plt.tight_layout()
    save = os.path.join(output_dir, 'lsb_vs_dct_comparison.png')
    fig.savefig(save, dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
    print(f"[✓] Comparison saved → {save}")
    plt.show()

    from metrics import generate_report
    generate_report(cover_path,
                    {k: (v['psnr'], v['mse'], v['ssim']) for k, v in results.items()},
                    save_dir=output_dir)

    return results


# ─────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    def usage():
        print(__doc__)
        print("Examples:")
        print("  python dct_steganography.py encode  cover.png  \"Secret!\"  stego.png")
        print("  python dct_steganography.py decode  stego.png")
        print("  python dct_steganography.py viz     image.png")
        print("  python dct_steganography.py compare cover.png  \"Secret!\"")
        sys.exit(1)

    if len(sys.argv) < 2:
        usage()

    cmd = sys.argv[1].lower()

    if cmd == 'encode':
        if len(sys.argv) < 5: usage()
        encode(sys.argv[2], sys.argv[3], sys.argv[4])

    elif cmd == 'decode':
        if len(sys.argv) < 3: usage()
        msg = decode(sys.argv[2])
        print(f"\nDecoded:\n{'─'*40}\n{msg}\n{'─'*40}")

    elif cmd == 'viz':
        if len(sys.argv) < 3: usage()
        visualize_dct_blocks(sys.argv[2], save_path='output/dct_blocks.png')

    elif cmd == 'compare':
        if len(sys.argv) < 4: usage()
        compare_lsb_vs_dct(sys.argv[2], sys.argv[3])

    else:
        usage()
