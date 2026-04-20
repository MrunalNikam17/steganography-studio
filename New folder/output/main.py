"""
main.py — Steganography Studio
================================
Interactive menu-driven demo that ties all modules together.

Run:  python main.py
"""

import os
import sys
import cv2
import numpy as np

# ── auto-create output + sample directories ──────────────
os.makedirs('output',  exist_ok=True)
os.makedirs('samples', exist_ok=True)

from lsb_steganography import encode_text, decode_text, encode_image, decode_image, get_capacity
from dct_steganography  import encode as dct_encode, decode as dct_decode, compare_lsb_vs_dct
from visual_tools       import full_analysis
from metrics            import evaluate, generate_report
from steganalysis       import analyze as steg_analyze, compare as steg_compare

# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

_SEP  = '═' * 55
_SEP2 = '─' * 55

def banner():
    print(f"\n{_SEP}")
    print("  🔐  STEGANOGRAPHY STUDIO")
    print("  LSB + DCT  ·  Visualization  ·  Metrics")
    print(_SEP)

def menu():
    print(f"\n{_SEP2}")
    print("  MAIN MENU")
    print(_SEP2)
    print("  [1]  LSB Encode — hide text in image")
    print("  [2]  LSB Decode — extract hidden text")
    print("  [3]  LSB Encode — hide image-in-image")
    print("  [4]  LSB Decode — extract hidden image")
    print("  [5]  DCT Encode — frequency domain hide")
    print("  [6]  DCT Decode — frequency domain extract")
    print("  [7]  Visual Analysis (bit planes, histogram, diff, inspector)")
    print("  [8]  Quality Metrics (PSNR / MSE / SSIM)")
    print("  [9]  LSB vs DCT Comparison")
    print("  [10] Run full demo (generates all outputs automatically)")
    print("  [11] Steganalysis — detect hidden data in an image")
    print("  [12] Steganalysis — compare clean vs stego")
    print("  [0]  Exit")
    print(_SEP2)
    return input("  Choice: ").strip()


def ask(prompt: str, default: str = '') -> str:
    val = input(f"  {prompt} [{default}]: ").strip()
    return val if val else default


def check_file(path: str) -> bool:
    if not os.path.isfile(path):
        print(f"  ❌  File not found: {path}")
        return False
    return True


# ─────────────────────────────────────────────────────────
# Handlers
# ─────────────────────────────────────────────────────────

def do_lsb_encode_text():
    print(f"\n  {'─'*40}\n  LSB — Encode Text\n  {'─'*40}")
    cover  = ask("Cover image path", "samples/cover.png")
    if not check_file(cover): return
    msg    = ask("Secret message", "Hello from Steganography Studio!")
    output = ask("Output (stego) path", "output/stego_lsb.png")
    bpc    = int(ask("Bits per channel (1-4)", "1"))
    try:
        stego = encode_text(cover, msg, output, bpc)
        print(f"\n  ✅  Done! Stego saved to '{output}'")
        print(f"  Capacity used: {len(msg.encode())} / {get_capacity(stego, bpc)} bytes")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_lsb_decode_text():
    print(f"\n  {'─'*40}\n  LSB — Decode Text\n  {'─'*40}")
    stego = ask("Stego image path", "output/stego_lsb.png")
    if not check_file(stego): return
    bpc   = int(ask("Bits per channel (must match encoder)", "1"))
    try:
        msg = decode_text(stego, bpc)
        print(f"\n  ✅  Decoded message:\n  {'─'*40}\n  {msg}\n  {'─'*40}")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_lsb_encode_image():
    print(f"\n  {'─'*40}\n  LSB — Encode Image-in-Image\n  {'─'*40}")
    cover  = ask("Cover image path",  "samples/cover.png")
    secret = ask("Secret image path", "samples/secret.png")
    if not check_file(cover) or not check_file(secret): return
    output = ask("Output path", "output/stego_img_lsb.png")
    bpc    = int(ask("Bits per channel (2 recommended)", "2"))
    try:
        encode_image(cover, secret, output, bpc)
        print(f"\n  ✅  Done! Stego saved to '{output}'")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_lsb_decode_image():
    print(f"\n  {'─'*40}\n  LSB — Decode Hidden Image\n  {'─'*40}")
    stego  = ask("Stego image path", "output/stego_img_lsb.png")
    if not check_file(stego): return
    output = ask("Save decoded image to", "output/decoded_image.png")
    bpc    = int(ask("Bits per channel", "2"))
    try:
        secret = decode_image(stego, bpc, save_path=output)
        print(f"\n  ✅  Decoded image saved to '{output}'  ({secret.shape[1]}×{secret.shape[0]} px)")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_dct_encode():
    print(f"\n  {'─'*40}\n  DCT — Encode Text (Frequency Domain)\n  {'─'*40}")
    cover  = ask("Cover image path", "samples/cover.png")
    if not check_file(cover): return
    msg    = ask("Secret message", "DCT steganography — frequency domain!")
    output = ask("Output path", "output/stego_dct.png")
    strength = int(ask("Quantisation strength (10-30)", "20"))
    try:
        dct_encode(cover, msg, output, strength)
        print(f"\n  ✅  Done! DCT stego saved to '{output}'")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_dct_decode():
    print(f"\n  {'─'*40}\n  DCT — Decode Text\n  {'─'*40}")
    stego    = ask("Stego image path", "output/stego_dct.png")
    if not check_file(stego): return
    strength = int(ask("Quantisation strength (must match encoder)", "20"))
    try:
        msg = dct_decode(stego, strength)
        print(f"\n  ✅  Decoded:\n  {'─'*40}\n  {msg}\n  {'─'*40}")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_visual_analysis():
    print(f"\n  {'─'*40}\n  Visual Analysis\n  {'─'*40}")
    orig  = ask("Original image path", "samples/cover.png")
    stego = ask("Stego image path",    "output/stego_lsb.png")
    if not check_file(orig) or not check_file(stego): return
    ch    = ask("Channel for bit-plane (R/G/B)", "R").upper()
    full_analysis(orig, stego, channel=ch, save_dir='output')


def do_metrics():
    print(f"\n  {'─'*40}\n  Quality Metrics\n  {'─'*40}")
    orig  = ask("Original image path", "samples/cover.png")
    stego = ask("Stego image path",    "output/stego_lsb.png")
    if not check_file(orig) or not check_file(stego): return
    save  = ask("Save figure to", "output/metrics_report.png")
    try:
        evaluate(orig, stego, save_path=save or None)
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_compare():
    print(f"\n  {'─'*40}\n  LSB vs DCT Comparison\n  {'─'*40}")
    cover = ask("Cover image path", "samples/cover.png")
    if not check_file(cover): return
    msg   = ask("Message to hide", "Steganography comparison test message!")
    try:
        compare_lsb_vs_dct(cover, msg, output_dir='output')
        print(f"\n  ✅  Comparison complete. Check output/ for figures.")
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_steganalysis():
    print(f"\n  {'─'*40}\n  Steganalysis — Detect Hidden Data\n  {'─'*40}")
    print("  Upload any image. The system will statistically test")
    print("  whether it contains hidden data using 3 methods:\n")
    print("    • Chi-Square Attack (pixel pair frequency)")
    print("    • RS Analysis      (regular-singular ratio)")
    print("    • LSB Entropy      (randomness of LSB plane)\n")
    path = ask("Image to analyze", "output/stego_lsb_demo.png")
    if not check_file(path): return
    save = os.path.join('output', 'steganalysis_report.png')
    try:
        steg_analyze(path, save_path=save)
    except Exception as e:
        print(f"\n  ❌  {e}")


def do_steganalysis_compare():
    print(f"\n  {'─'*40}\n  Steganalysis — Clean vs Stego\n  {'─'*40}")
    print("  Compares a clean image and a stego image side-by-side.")
    print("  Shows that all 3 tests correctly identify the stego image.\n")
    clean = ask("Clean (original) image", "samples/cover.png")
    stego = ask("Stego image",            "output/stego_lsb_demo.png")
    if not check_file(clean) or not check_file(stego): return
    save = os.path.join('output', 'steganalysis_compare.png')
    try:
        steg_compare(clean, stego, save_path=save)
    except Exception as e:
        print(f"\n  ❌  {e}")


# ─────────────────────────────────────────────────────────
# Full Demo
# ─────────────────────────────────────────────────────────

def run_full_demo():
    """
    Automated demo:
    1. Generate synthetic cover image (or use existing)
    2. LSB encode text
    3. DCT encode text
    4. Run all visualizations
    5. Compute and compare metrics
    """
    print(f"\n{_SEP}")
    print("  FULL DEMO — running all features automatically")
    print(_SEP)

    # ── Step 1: create sample image if not present ──
    cover_path = 'samples/cover.png'
    if not os.path.isfile(cover_path):
        print("\n  [1/6] Generating sample cover image (512×512 textured) …")
        # Create a realistic-looking textured image (not a plain gradient)
        rng = np.random.default_rng(42)
        # Base: random noise at multiple scales (simulates a natural image)
        base = rng.integers(60, 200, (512, 512, 3), dtype=np.uint8)
        # Add large blobs of color (simulate objects)
        for _ in range(12):
            cx, cy = rng.integers(50, 462, 2)
            r_blob = rng.integers(30, 120)
            color  = rng.integers(40, 240, 3).tolist()
            cv2.circle(base, (int(cx), int(cy)), int(r_blob), color, -1)
        # Smooth to look natural
        cover = cv2.GaussianBlur(base, (15, 15), 5)
        # Add fine texture back so bit planes look natural
        noise = rng.integers(-12, 13, cover.shape, dtype=np.int16)
        cover = np.clip(cover.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        cv2.imwrite(cover_path, cv2.cvtColor(cover, cv2.COLOR_RGB2BGR))
        print(f"     Saved → {cover_path}  (textured, natural-looking)")
    else:
        print(f"\n  [1/6] Using existing cover image: {cover_path}")

    message = (
        "SECRET MESSAGE — Steganography Studio Demo\n"
        "This text is invisibly hidden inside the image using LSB steganography.\n"
        "No visible change to the human eye.\n"
        "PSNR should be > 50 dB for 1-bit LSB.\n"
    )

    # ── Step 2: LSB encode ──
    print("\n  [2/6] LSB encoding text (1 bit per channel) …")
    lsb_stego = 'output/stego_lsb_demo.png'
    encode_text(cover_path, message, lsb_stego, bits_per_channel=1)

    # ── Step 3: DCT encode ──
    print("\n  [3/6] DCT encoding text …")
    dct_stego = 'output/stego_dct_demo.png'
    short_msg = "DCT encoded: " + message[:80]
    dct_encode(cover_path, short_msg, dct_stego)

    # ── Step 4: Verify decode ──
    print("\n  [4/6] Verifying decode …")
    dec_lsb = decode_text(lsb_stego, bits_per_channel=1)
    assert dec_lsb == message, "LSB decode mismatch!"
    print("     ✅ LSB decode OK")

    dec_dct = dct_decode(dct_stego)
    assert dec_dct == short_msg, "DCT decode mismatch!"
    print("     ✅ DCT decode OK")

    # ── Step 5: Metrics ──
    print("\n  [5/6] Computing quality metrics …")
    from metrics import calculate_psnr, calculate_mse, calculate_ssim

    orig_img  = cv2.imread(cover_path)
    lsb_img   = cv2.imread(lsb_stego)
    dct_img   = cv2.imread(dct_stego)

    orig_f = orig_img.astype(np.float64)
    lsb_f  = lsb_img.astype(np.float64)
    dct_f  = dct_img.astype(np.float64)

    results = {
        'LSB (1-bit)': (
            calculate_psnr(orig_f, lsb_f),
            calculate_mse(orig_f,  lsb_f),
            calculate_ssim(orig_f, lsb_f),
        ),
        'DCT': (
            calculate_psnr(orig_f, dct_f),
            calculate_mse(orig_f,  dct_f),
            calculate_ssim(orig_f, dct_f),
        ),
    }

    generate_report(cover_path, results, save_dir='output')

    # ── Step 6: Visualizations ──
    print("\n  [6/6] Running visual analysis on LSB stego …")
    print("        (close each plot window to continue)")
    full_analysis(cover_path, lsb_stego, channel='R', save_dir='output')

    print(f"\n{_SEP}")
    print("  ✅  Full demo complete!")
    print("  All output files saved in 'output/'")
    print(_SEP)
    for f in sorted(os.listdir('output')):
        print(f"     output/{f}")
    print()


# ─────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    banner()

    dispatch = {
        '1':  do_lsb_encode_text,
        '2':  do_lsb_decode_text,
        '3':  do_lsb_encode_image,
        '4':  do_lsb_decode_image,
        '5':  do_dct_encode,
        '6':  do_dct_decode,
        '7':  do_visual_analysis,
        '8':  do_metrics,
        '9':  do_compare,
        '10': run_full_demo,
        '11': do_steganalysis,
        '12': do_steganalysis_compare,
        '0':  lambda: sys.exit(0),
    }

    while True:
        choice = menu()
        handler = dispatch.get(choice)
        if handler:
            try:
                handler()
            except KeyboardInterrupt:
                print("\n  Cancelled.")
        else:
            print("  Invalid choice. Try again.")
