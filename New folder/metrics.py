"""
metrics.py
==========
Image quality metrics for evaluating steganography imperceptibility.

Metrics:
  • MSE   – Mean Squared Error (lower = better)
  • PSNR  – Peak Signal-to-Noise Ratio (higher = better, dB)
  • SSIM  – Structural Similarity Index (closer to 1 = better)
  • BER   – Bit Error Rate (0 = perfect decode)
  • Capacity Stats

Interpretation thresholds:
  PSNR > 40 dB  → Excellent (imperceptible)
  PSNR > 30 dB  → Good
  PSNR < 30 dB  → Visible degradation

Usage:
    from metrics import evaluate, compare_methods
    evaluate('cover.png', 'stego.png')
    compare_methods(results_dict)    # from main.py
"""

import cv2
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from skimage.metrics import structural_similarity as sk_ssim
import os

matplotlib.rcParams.update({
    'figure.facecolor': '#0d0d1a',
    'axes.facecolor':   '#13132a',
    'axes.edgecolor':   '#3a3a6a',
    'axes.labelcolor':  '#94a3b8',
    'xtick.color':      '#64748b',
    'ytick.color':      '#64748b',
    'text.color':       '#e2e8f0',
    'grid.color':       '#2a2a5a',
    'grid.alpha':       0.5,
})

_ACCENT = '#7c3aed'
_CYAN   = '#06b6d4'
_GREEN  = '#10b981'
_RED    = '#ef4444'
_YELLOW = '#f59e0b'


# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

def _load_rgb(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Cannot open: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float64)


def _save_fig(fig, path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(path, dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
    print(f"[✓] Saved → {path}")


# ─────────────────────────────────────────────────────────
# Core metric functions
# ─────────────────────────────────────────────────────────

def calculate_mse(orig: np.ndarray, stego: np.ndarray) -> float:
    """
    Mean Squared Error.

    MSE = (1 / N) × Σ (orig_i − stego_i)²
    Lower is better. 0 = identical images.
    """
    orig  = orig.astype(np.float64)
    stego = stego.astype(np.float64)
    return float(np.mean((orig - stego) ** 2))


def calculate_psnr(orig: np.ndarray, stego: np.ndarray) -> float:
    """
    Peak Signal-to-Noise Ratio (dB).

    PSNR = 20 × log₁₀(255 / √MSE)

    Thresholds:
      > 50 dB  → Excellent / Imperceptible
      > 40 dB  → Very good
      > 30 dB  → Acceptable
      < 30 dB  → Visible degradation
    """
    mse = calculate_mse(orig, stego)
    if mse == 0:
        return float('inf')
    return float(20 * np.log10(255.0 / np.sqrt(mse)))


def calculate_ssim(orig: np.ndarray, stego: np.ndarray) -> float:
    """
    Structural Similarity Index (SSIM) using scikit-image.

    Range: [-1, 1], where 1 = identical images.
    Captures luminance, contrast, and structure similarity.
    """
    orig_u8  = np.clip(orig,  0, 255).astype(np.uint8)
    stego_u8 = np.clip(stego, 0, 255).astype(np.uint8)

    # Convert to grayscale for SSIM
    orig_gray  = cv2.cvtColor(orig_u8,  cv2.COLOR_RGB2GRAY)
    stego_gray = cv2.cvtColor(stego_u8, cv2.COLOR_RGB2GRAY)

    score = sk_ssim(orig_gray, stego_gray, data_range=255)
    return float(score)


def calculate_channel_metrics(orig: np.ndarray,
                               stego: np.ndarray) -> dict:
    """Per-channel MSE and PSNR for R, G, B."""
    result = {}
    for i, ch in enumerate(['R', 'G', 'B']):
        mse  = float(np.mean((orig[:, :, i].astype(float) - stego[:, :, i].astype(float)) ** 2))
        psnr = float(20 * np.log10(255 / np.sqrt(mse))) if mse > 0 else float('inf')
        result[ch] = {'mse': mse, 'psnr': psnr}
    return result


def calculate_ber(orig_bits: str, decoded_bits: str) -> float:
    """
    Bit Error Rate.

    BER = (number of bit errors) / (total bits)
    0 = perfect, 1 = all bits wrong.
    """
    min_len = min(len(orig_bits), len(decoded_bits))
    errors  = sum(a != b for a, b in zip(orig_bits[:min_len], decoded_bits[:min_len]))
    return errors / min_len if min_len > 0 else 1.0


def _quality_label(psnr: float) -> tuple:
    """(label, color) based on PSNR."""
    if psnr == float('inf') or psnr > 50:
        return 'Excellent (imperceptible)', _GREEN
    elif psnr > 40:
        return 'Very Good',                  _CYAN
    elif psnr > 30:
        return 'Acceptable',                 _YELLOW
    else:
        return 'Visible degradation',        _RED


# ─────────────────────────────────────────────────────────
# Main evaluation function
# ─────────────────────────────────────────────────────────

def evaluate(orig_path: str,
             stego_path: str,
             save_path: str = None,
             print_report: bool = True) -> dict:
    """
    Compute all quality metrics and display a report figure.

    Returns
    -------
    results : dict with keys mse, psnr, ssim, per_channel, quality
    """
    orig  = _load_rgb(orig_path)
    stego = _load_rgb(stego_path)

    if orig.shape != stego.shape:
        raise ValueError(f"Shape mismatch: {orig.shape} vs {stego.shape}")

    mse   = calculate_mse(orig, stego)
    psnr  = calculate_psnr(orig, stego)
    ssim  = calculate_ssim(orig, stego)
    ch_m  = calculate_channel_metrics(orig, stego)
    label, _ = _quality_label(psnr)

    results = {
        'mse':         mse,
        'psnr':        psnr,
        'ssim':        ssim,
        'per_channel': ch_m,
        'quality':     label,
        'image_size':  f"{int(orig.shape[1])}×{int(orig.shape[0])}",
    }

    if print_report:
        _print_report(orig_path, stego_path, results)

    _plot_metrics(orig.astype(np.uint8), stego.astype(np.uint8),
                  results, orig_path, stego_path, save_path)

    return results


def _print_report(orig_path, stego_path, r):
    ql, qc = _quality_label(r['psnr'])
    sep = '═' * 52

    print(f"\n{sep}")
    print("  STEGANOGRAPHY QUALITY METRICS REPORT")
    print(sep)
    print(f"  Original : {os.path.basename(orig_path)}")
    print(f"  Stego    : {os.path.basename(stego_path)}")
    print(f"  Size     : {r['image_size']} pixels")
    print(f"  {'─'*48}")
    print(f"  {'Metric':<28} {'Value':>15}")
    print(f"  {'─'*48}")

    psnr_str = f"{r['psnr']:.4f} dB" if r['psnr'] != float('inf') else "∞  (images identical)"
    print(f"  {'MSE  (lower = better)':<28} {r['mse']:>15.6f}")
    print(f"  {'PSNR (higher = better)':<28} {psnr_str:>15}")
    print(f"  {'SSIM (closer to 1 = better)':<28} {r['ssim']:>15.6f}")
    print(f"  {'─'*48}")
    print(f"  Per-channel PSNR:")
    for ch, v in r['per_channel'].items():
        p = f"{v['psnr']:.2f} dB" if v['psnr'] != float('inf') else "∞"
        print(f"    {ch} channel: MSE={v['mse']:.4f}  PSNR={p}")
    print(f"  {'─'*48}")
    print(f"  Quality: {ql}")
    print(sep)


def _plot_metrics(orig, stego, results, orig_path, stego_path, save_path):
    diff = np.abs(orig.astype(int) - stego.astype(int))

    fig = plt.figure(figsize=(17, 10))
    fig.suptitle(
        'Quality Metrics Report\n'
        f'{os.path.basename(orig_path)}  vs  {os.path.basename(stego_path)}',
        fontsize=13, fontweight='bold', color='#e2e8f0'
    )

    gs = gridspec.GridSpec(2, 4, figure=fig, hspace=0.4, wspace=0.35)

    # Images
    ax1 = fig.add_subplot(gs[0, 0]); ax1.imshow(orig);              ax1.set_title('Original',         color='#94a3b8'); ax1.axis('off')
    ax2 = fig.add_subplot(gs[0, 1]); ax2.imshow(stego);             ax2.set_title('Stego',            color='#9d65ff'); ax2.axis('off')
    ax3 = fig.add_subplot(gs[0, 2]); ax3.imshow(np.clip(diff*20, 0, 255).astype(np.uint8)); ax3.set_title('Diff ×20',  color=_CYAN);  ax3.axis('off')

    # Metrics panel
    ax4 = fig.add_subplot(gs[0, 3]); ax4.axis('off')
    ql, qc = _quality_label(results['psnr'])
    psnr_str = f"{results['psnr']:.2f} dB" if results['psnr'] != float('inf') else "∞"
    metrics_txt = (
        f"QUALITY METRICS\n"
        f"{'─'*22}\n\n"
        f"  MSE  = {results['mse']:.4f}\n\n"
        f"  PSNR = {psnr_str}\n\n"
        f"  SSIM = {results['ssim']:.4f}\n\n"
        f"{'─'*22}\n"
        f"  {ql}"
    )
    ax4.text(0.08, 0.92, metrics_txt,
             transform=ax4.transAxes, va='top',
             fontsize=10, fontfamily='monospace',
             color='#e2e8f0',
             bbox=dict(boxstyle='round', facecolor='#1a1a44', edgecolor=qc, linewidth=2))

    # PSNR bar chart per channel
    ax5 = fig.add_subplot(gs[1, 0:2])
    chs    = list(results['per_channel'].keys())
    psnrs  = [min(results['per_channel'][c]['psnr'], 60) for c in chs]
    colors = ['#f87171', '#4ade80', '#60a5fa']
    bars   = ax5.bar(chs, psnrs, color=colors, width=0.5, edgecolor='#3a3a6a')
    ax5.axhline(40, color=_GREEN,  linestyle='--', linewidth=1.2, label='Good (40 dB)')
    ax5.axhline(30, color=_YELLOW, linestyle='--', linewidth=1.2, label='Acceptable (30 dB)')
    ax5.set_title('PSNR per Channel (dB)', fontweight='bold')
    ax5.set_ylabel('PSNR (dB)')
    ax5.legend(fontsize=8)
    ax5.set_ylim(0, 65)
    ax5.grid(True, axis='y', alpha=0.4)
    for bar, val in zip(bars, psnrs):
        ax5.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                 f'{val:.1f}', ha='center', va='bottom', fontsize=9, color='#e2e8f0')

    # MSE bar per channel
    ax6 = fig.add_subplot(gs[1, 2:4])
    mses = [results['per_channel'][c]['mse'] for c in chs]
    bars2 = ax6.bar(chs, mses, color=colors, width=0.5, edgecolor='#3a3a6a')
    ax6.set_title('MSE per Channel', fontweight='bold')
    ax6.set_ylabel('MSE')
    ax6.grid(True, axis='y', alpha=0.4)
    for bar, val in zip(bars2, mses):
        ax6.text(bar.get_x() + bar.get_width()/2, bar.get_height() * 1.02,
                 f'{val:.4f}', ha='center', va='bottom', fontsize=9, color='#e2e8f0')

    if save_path:
        _save_fig(fig, save_path)
    plt.show()
    return fig


# ─────────────────────────────────────────────────────────
# Compare multiple methods
# ─────────────────────────────────────────────────────────

def compare_methods(results: dict, save_path: str = None):
    """
    Bar chart comparing multiple encoding methods.

    Parameters
    ----------
    results : {method_name: {'psnr': float, 'mse': float, 'ssim': float}}
    """
    methods = list(results.keys())
    psnrs   = [results[m]['psnr']  for m in methods]
    mses    = [results[m]['mse']   for m in methods]
    ssims   = [results[m]['ssim']  for m in methods]

    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    fig.suptitle('Method Comparison — LSB vs DCT',
                 fontsize=14, fontweight='bold', color='#e2e8f0')

    palette = [_ACCENT, _CYAN, _GREEN, _YELLOW, _RED]

    for ax, values, metric, note in [
        (axes[0], psnrs, 'PSNR (dB)',    'Higher = better'),
        (axes[1], mses,  'MSE',          'Lower = better'),
        (axes[2], ssims, 'SSIM',         'Closer to 1 = better'),
    ]:
        bars = ax.bar(methods, values,
                      color=palette[:len(methods)],
                      edgecolor='#3a3a6a', width=0.5)
        ax.set_title(f'{metric}\n({note})', fontweight='bold')
        ax.set_ylabel(metric)
        ax.grid(True, axis='y', alpha=0.4)
        for bar, val in zip(bars, values):
            label = f'{val:.2f}' if metric != 'PSNR (dB)' else f'{val:.1f} dB'
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() * 1.01,
                    label, ha='center', va='bottom', fontsize=10, color='#e2e8f0')

    plt.tight_layout()
    if save_path:
        _save_fig(fig, save_path)
    plt.show()
    return fig


def generate_report(orig_path: str,
                    results_by_method: dict,
                    save_dir: str = 'output') -> str:
    """
    Print a formatted comparison table for the project report.

    Parameters
    ----------
    orig_path          : Original image path (for reference)
    results_by_method  : {'LSB 1-bit': (psnr, mse, ssim), 'DCT': ...}
    save_dir           : Where to save the text report

    Returns
    -------
    report_text : str
    """
    sep  = '═' * 62
    sep2 = '─' * 62

    lines = [
        sep,
        '  STEGANOGRAPHY QUALITY COMPARISON REPORT',
        f'  Original image : {os.path.basename(orig_path)}',
        sep,
        f"  {'Method':<20} {'PSNR (dB)':>12} {'MSE':>12} {'SSIM':>10} {'Quality'}",
        sep2,
    ]

    for method, vals in results_by_method.items():
        psnr, mse, ssim = vals
        ql, _ = _quality_label(psnr)
        psnr_str = f'{psnr:.2f}' if psnr != float('inf') else '∞'
        lines.append(f"  {method:<20} {psnr_str:>12} {mse:>12.4f} {ssim:>10.4f}  {ql}")

    lines += [sep2,
              '',
              '  Metric interpretation:',
              '  PSNR > 40 dB   → Excellent (imperceptible to human eye)',
              '  PSNR 30–40 dB  → Good (minor artifacts)',
              '  PSNR < 30 dB   → Visible degradation',
              '  SSIM → 1.0     → Structurally identical',
              sep]

    report = '\n'.join(lines)
    print(report)

    os.makedirs(save_dir, exist_ok=True)
    out_path = os.path.join(save_dir, 'quality_report.txt')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"\n[✓] Report saved → {out_path}")
    return report


# ─────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    import sys

    def usage():
        print(__doc__)
        print("Examples:")
        print("  python metrics.py  cover.png  stego.png")
        print("  python metrics.py  cover.png  stego.png  output/metrics.png")
        sys.exit(1)

    if len(sys.argv) < 3:
        usage()

    save = sys.argv[3] if len(sys.argv) > 3 else os.path.join('output', 'metrics_report.png')
    evaluate(sys.argv[1], sys.argv[2], save_path=save)
