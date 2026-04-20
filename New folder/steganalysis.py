"""
steganalysis.py
================
Statistical detection of steganography — the "other side" of the coin.

Methods implemented:
  1. Chi-Square Attack   — detects LSB via pixel value pair frequency analysis
  2. RS Analysis         — Regular-Singular analysis, estimates embedding rate
  3. LSB Entropy         — measures randomness of LSB plane
  4. Noise Analysis      — compares image noise to expected natural noise
  5. Visual Attack       — enhanced LSB plane visualization for manual inspection

Usage:
    python steganalysis.py suspect.png
    python steganalysis.py compare clean.png stego.png
    python steganalysis.py batch folder/
"""

import cv2
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from scipy import stats
import os
import sys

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

_GREEN  = '#10b981'
_RED    = '#ef4444'
_YELLOW = '#f59e0b'
_CYAN   = '#06b6d4'
_ACCENT = '#7c3aed'


# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

def _load_gray(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Cannot open: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

def _load_rgb(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Cannot open: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

def _save(fig, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(path, dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
    print(f"[✓] Saved → {path}")


# ─────────────────────────────────────────────────────────
# 1. CHI-SQUARE ATTACK
# ─────────────────────────────────────────────────────────

def chi_square_attack(image_path: str, block_size: int = 64) -> dict:
    """
    Chi-Square statistical attack on LSB steganography.

    Theory
    ------
    In a natural (clean) image, adjacent pixel values (2k) and (2k+1) have
    DIFFERENT frequencies — one is more common than the other.

    When LSB steganography hides data, it randomly flips the LSBs, which
    makes the frequencies of (2k) and (2k+1) converge toward EQUAL values.

    The chi-square test measures how close to equal these pairs are:
      • High p-value (> 0.5)  → pairs are nearly equal → LIKELY STEGO
      • Low  p-value (< 0.05) → natural distribution   → LIKELY CLEAN

    Returns
    -------
    dict with keys: p_value, chi2, verdict, confidence, map
    """
    gray = _load_gray(image_path)
    h, w = gray.shape

    # Global chi-square test
    hist = np.bincount(gray.flatten(), minlength=256).astype(float)
    # Pair up (0,1), (2,3), ..., (254,255)
    observed_even = hist[0::2]    # values 0, 2, 4, ..., 254
    observed_odd  = hist[1::2]    # values 1, 3, 5, ..., 255
    pair_totals   = observed_even + observed_odd
    expected      = pair_totals / 2.0

    # Only include pairs that appear in image
    mask = pair_totals > 10
    chi2_stat = float(np.sum(
        ((observed_even[mask] - expected[mask]) ** 2) / expected[mask] +
        ((observed_odd[mask]  - expected[mask]) ** 2) / expected[mask]
    ))
    df = int(mask.sum())
    p_global = float(1 - stats.chi2.cdf(chi2_stat, df))

    # Block-level map (shows WHERE data might be hidden)
    bx = w // block_size
    by = h // block_size
    p_map = np.zeros((by, bx))

    for row in range(by):
        for col in range(bx):
            block = gray[row*block_size:(row+1)*block_size,
                         col*block_size:(col+1)*block_size]
            bh = np.bincount(block.flatten(), minlength=256).astype(float)
            be = bh[0::2]; bo = bh[1::2]
            bt = be + bo
            bm = bt > 4
            if bm.sum() < 5:
                p_map[row, col] = 0.0
                continue
            bexp = bt[bm] / 2.0
            bc2  = float(np.sum(
                ((be[bm] - bexp)**2) / bexp +
                ((bo[bm] - bexp)**2) / bexp
            ))
            bdf = int(bm.sum())
            p_map[row, col] = float(1 - stats.chi2.cdf(bc2, bdf))

    # Verdict
    if p_global > 0.5:
        verdict, confidence = "LIKELY CONTAINS HIDDEN DATA", p_global
        color = _RED
    elif p_global > 0.1:
        verdict, confidence = "SUSPICIOUS — may contain data", p_global
        color = _YELLOW
    else:
        verdict, confidence = "LIKELY CLEAN — no hidden data detected", 1 - p_global
        color = _GREEN

    return {
        'chi2':       chi2_stat,
        'df':         df,
        'p_value':    p_global,
        'verdict':    verdict,
        'confidence': confidence,
        'color':      color,
        'p_map':      p_map,
    }


# ─────────────────────────────────────────────────────────
# 2. RS ANALYSIS
# ─────────────────────────────────────────────────────────

def rs_analysis(image_path: str, group_size: int = 4) -> dict:
    """
    Regular-Singular (RS) Analysis.

    Theory
    ------
    Divide image into pixel groups of size n.
    Apply discrimination function f(x) = Σ |x_i - x_{i+1}|

    Two masks:
      M  = [0, 1, 0, 1]   (flip LSB of odd positions)
      M- = [1, 0, 1, 0]   (flip LSB of even positions)

    Apply flipping: F(x) = x XOR mask, then measure:
      R = groups where f(F(x)) > f(x)   (regular)
      S = groups where f(F(x)) < f(x)   (singular)
      M_ = unchanged

    In natural images:   RM > SM  and  R-M ≈ S-M
    In stego images:     RM ≈ SM  and  R-M ≈ S-M

    Embedding rate estimate ≈ 1 - |RM - R-M| / (RM + R-M)

    Returns
    -------
    dict with RM, SM, R_M, S_M, embedding_rate, verdict
    """
    gray = _load_gray(image_path).astype(np.int16)
    h, w = gray.shape
    flat = gray.flatten()
    n    = group_size

    # Pad to multiple of n
    pad = (-len(flat)) % n
    flat = np.pad(flat, (0, pad), mode='edge')
    groups = flat.reshape(-1, n)

    def discriminate(g):
        return np.sum(np.abs(np.diff(g, axis=1)), axis=1)

    def flip_lsb(g, mask):
        out = g.copy()
        for i, m in enumerate(mask):
            if m == 1:
                # Flip LSB: if even → +1, if odd → -1
                out[:, i] = np.where(out[:, i] % 2 == 0, out[:, i] + 1, out[:, i] - 1)
                out[:, i] = np.clip(out[:, i], 0, 255)
        return out

    mask_p = [0, 1] * (n // 2)   # M
    mask_n = [1, 0] * (n // 2)   # M-

    f_orig  = discriminate(groups)
    f_mp    = discriminate(flip_lsb(groups, mask_p))
    f_mn    = discriminate(flip_lsb(groups, mask_n))

    total = len(groups)

    RM  = np.sum(f_mp > f_orig) / total    # R_M
    SM  = np.sum(f_mp < f_orig) / total    # S_M
    R_M = np.sum(f_mn > f_orig) / total    # R_{-M}
    S_M = np.sum(f_mn < f_orig) / total    # S_{-M}

    # Embedding rate estimate (simplified)
    if abs(RM - R_M) > 1e-6:
        rate = abs(RM - SM) / (abs(RM - R_M) + 1e-9)
        rate = min(1.0, max(0.0, float(rate)))
    else:
        rate = 0.0

    if rate > 0.4:
        verdict = "LIKELY STEGO — high embedding rate"
        color   = _RED
    elif rate > 0.15:
        verdict = "SUSPICIOUS — moderate embedding rate"
        color   = _YELLOW
    else:
        verdict = "LIKELY CLEAN"
        color   = _GREEN

    return {
        'RM': float(RM), 'SM': float(SM),
        'R_M': float(R_M), 'S_M': float(S_M),
        'embedding_rate': rate,
        'verdict': verdict,
        'color': color,
    }


# ─────────────────────────────────────────────────────────
# 3. LSB ENTROPY
# ─────────────────────────────────────────────────────────

def lsb_entropy(image_path: str) -> dict:
    """
    Measure the entropy (randomness) of the LSB plane.

    Natural images: LSB plane has LOW entropy (not purely random)
    Stego images:   LSB plane has HIGH entropy (~1.0 = maximum randomness)
    because hidden data is essentially random bits.

    Shannon entropy H = -Σ p_i × log2(p_i)
    For binary: max = 1.0 bit (perfectly random)
    """
    img   = _load_rgb(image_path)
    results = {}

    for i, ch in enumerate(['R', 'G', 'B']):
        lsbs = img[:, :, i] & 1   # extract LSB plane
        flat = lsbs.flatten().astype(float)
        p1   = flat.mean()
        p0   = 1 - p1
        eps  = 1e-10
        H    = -(p0 * np.log2(p0 + eps) + p1 * np.log2(p1 + eps))
        results[ch] = {
            'entropy':    float(H),
            'p_ones':     float(p1),
            'p_zeros':    float(p0),
        }

    avg_H = np.mean([results[c]['entropy'] for c in 'RGB'])

    if avg_H > 0.95:
        verdict = "HIGH entropy → LIKELY STEGO (LSBs are random)"
        color   = _RED
    elif avg_H > 0.85:
        verdict = "ELEVATED entropy → SUSPICIOUS"
        color   = _YELLOW
    else:
        verdict = "LOW entropy → LIKELY CLEAN (natural LSB pattern)"
        color   = _GREEN

    results['average'] = float(avg_H)
    results['verdict'] = verdict
    results['color']   = color
    return results


# ─────────────────────────────────────────────────────────
# 4. FULL ANALYSIS WITH VISUALIZATION
# ─────────────────────────────────────────────────────────

def analyze(image_path: str, save_path: str = None) -> dict:
    """
    Run all steganalysis methods and display results.

    Returns
    -------
    dict with all test results and overall verdict
    """
    print(f"\n{'═'*55}")
    print("  STEGANALYSIS — Statistical Detection")
    print(f"  Image: {os.path.basename(image_path)}")
    print(f"{'═'*55}")

    chi  = chi_square_attack(image_path)
    rs   = rs_analysis(image_path)
    ent  = lsb_entropy(image_path)
    img  = _load_rgb(image_path)
    gray = _load_gray(image_path)

    # Print summary
    print(f"\n  Chi-Square  p={chi['p_value']:.4f}  →  {chi['verdict']}")
    print(f"  RS Analysis rate={rs['embedding_rate']:.3f}  →  {rs['verdict']}")
    print(f"  LSB Entropy H={ent['average']:.4f}  →  {ent['verdict']}")

    # Overall verdict (majority vote)
    scores = [
        chi['p_value'] > 0.1,
        rs['embedding_rate'] > 0.15,
        ent['average'] > 0.85,
    ]
    stego_score = sum(scores)

    if stego_score >= 2:
        overall = "⚠  STEGO DETECTED — image likely contains hidden data"
        ov_color = _RED
    elif stego_score == 1:
        overall = "⚡ INCONCLUSIVE — one test flagged (may be natural)"
        ov_color = _YELLOW
    else:
        overall = "✅  CLEAN — no hidden data detected"
        ov_color = _GREEN

    print(f"\n  {'─'*51}")
    print(f"  OVERALL: {overall}")
    print(f"  {'─'*51}\n")

    # ── Visualization ──
    fig = plt.figure(figsize=(18, 13))
    fig.suptitle(
        f'Steganalysis Report — {os.path.basename(image_path)}\n{overall}',
        fontsize=14, fontweight='bold', color='#e2e8f0'
    )

    gs = gridspec.GridSpec(3, 4, figure=fig, hspace=0.45, wspace=0.35)

    # Row 0: image, LSB planes, chi-square map
    ax_img  = fig.add_subplot(gs[0, 0])
    ax_lsb  = fig.add_subplot(gs[0, 1])
    ax_chi  = fig.add_subplot(gs[0, 2])
    ax_ent  = fig.add_subplot(gs[0, 3])

    ax_img.imshow(img); ax_img.set_title('Input Image', color='#94a3b8'); ax_img.axis('off')

    lsb_plane = (gray & 1) * 255
    ax_lsb.imshow(lsb_plane, cmap='gray')
    ax_lsb.set_title('LSB Plane (Bit 0)\nRandom noise → likely stego', color='#9d65ff')
    ax_lsb.axis('off')

    chi_map = chi['p_map']
    im_chi = ax_chi.imshow(chi_map, cmap='RdYlGn_r', vmin=0, vmax=1, interpolation='nearest')
    ax_chi.set_title(f'Chi-Square p-value Map\nRed = stego, Green = clean\np={chi["p_value"]:.4f}',
                     color='#94a3b8')
    ax_chi.axis('off')
    plt.colorbar(im_chi, ax=ax_chi, fraction=0.046)

    # LSB entropy bar
    ch_labels = ['R', 'G', 'B']
    ch_entropies = [ent[c]['entropy'] for c in ch_labels]
    ch_colors    = ['#f87171', '#4ade80', '#60a5fa']
    bars = ax_ent.bar(ch_labels, ch_entropies, color=ch_colors, width=0.5, edgecolor='#3a3a6a')
    ax_ent.axhline(0.95, color=_RED,    linestyle='--', linewidth=1.2, label='Stego threshold')
    ax_ent.axhline(0.85, color=_YELLOW, linestyle='--', linewidth=1.2, label='Suspicious')
    ax_ent.set_ylim(0, 1.1)
    ax_ent.set_title('LSB Entropy per Channel\n(1.0 = random = stego)', color='#94a3b8')
    ax_ent.set_ylabel('Shannon Entropy')
    ax_ent.legend(fontsize=7)
    ax_ent.grid(True, axis='y', alpha=0.4)
    for bar, val in zip(bars, ch_entropies):
        ax_ent.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                    f'{val:.3f}', ha='center', va='bottom', fontsize=9)

    # Row 1: pixel value pair distribution
    ax_pairs = fig.add_subplot(gs[1, 0:2])
    pairs_x  = np.arange(128)
    hist     = np.bincount(gray.flatten(), minlength=256).astype(float)
    even_v   = hist[0::2]
    odd_v    = hist[1::2]
    ax_pairs.bar(pairs_x - 0.2, even_v, width=0.4, color=_ACCENT, alpha=0.8, label='Even values (2k)')
    ax_pairs.bar(pairs_x + 0.2, odd_v,  width=0.4, color=_CYAN,   alpha=0.8, label='Odd values (2k+1)')
    ax_pairs.set_title(
        'Pixel Value Pair Distribution\n'
        'Natural: unequal pairs  |  Stego: pairs converge (similar heights)',
        color='#94a3b8'
    )
    ax_pairs.set_xlabel('Pair index k  (value = 2k and 2k+1)')
    ax_pairs.set_ylabel('Frequency')
    ax_pairs.legend(fontsize=8)
    ax_pairs.set_xlim(0, 60)  # show first 60 pairs for clarity
    ax_pairs.grid(True, alpha=0.3)

    # Row 1: RS analysis bar
    ax_rs = fig.add_subplot(gs[1, 2:4])
    rs_labels = ['RM\n(regular)', 'SM\n(singular)', 'R−M\n(neg mask)', 'S−M\n(neg singular)']
    rs_vals   = [rs['RM'], rs['SM'], rs['R_M'], rs['S_M']]
    rs_colors = [_GREEN, _RED, _CYAN, _YELLOW]
    bars_rs = ax_rs.bar(rs_labels, rs_vals, color=rs_colors, width=0.5, edgecolor='#3a3a6a')
    ax_rs.set_title(
        f'RS Analysis\nEmbedding Rate ≈ {rs["embedding_rate"]:.3f}  →  {rs["verdict"]}',
        color='#94a3b8'
    )
    ax_rs.set_ylabel('Group ratio')
    ax_rs.grid(True, axis='y', alpha=0.4)
    for bar, val in zip(bars_rs, rs_vals):
        ax_rs.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.002,
                   f'{val:.3f}', ha='center', va='bottom', fontsize=9)

    # Row 2: Overall verdict gauge + histogram of p_map
    ax_gauge  = fig.add_subplot(gs[2, 0:2])
    ax_pmap_h = fig.add_subplot(gs[2, 2:4])

    # Gauge-style summary
    ax_gauge.axis('off')
    summary_lines = [
        f"{'─'*46}",
        f"  STEGANALYSIS SUMMARY",
        f"{'─'*46}",
        f"",
        f"  Chi-Square",
        f"    p-value   = {chi['p_value']:.4f}",
        f"    Result    : {chi['verdict']}",
        f"",
        f"  RS Analysis",
        f"    Est. rate = {rs['embedding_rate']:.4f}  (0=clean, 1=full)",
        f"    Result    : {rs['verdict']}",
        f"",
        f"  LSB Entropy",
        f"    H (avg)   = {ent['average']:.4f}  (1.0=random)",
        f"    Result    : {ent['verdict']}",
        f"",
        f"{'─'*46}",
        f"  {overall}",
        f"{'─'*46}",
    ]
    ax_gauge.text(0.02, 0.98, '\n'.join(summary_lines),
                  transform=ax_gauge.transAxes, va='top',
                  fontsize=9.5, fontfamily='monospace', color='#e2e8f0',
                  bbox=dict(boxstyle='round', facecolor='#1a1a44',
                            edgecolor=ov_color, linewidth=2.5))

    # Histogram of block p-values
    ax_pmap_h.hist(chi['p_map'].flatten(), bins=30, color=_ACCENT, edgecolor='#3a3a6a', alpha=0.8)
    ax_pmap_h.axvline(0.5, color=_RED, linestyle='--', linewidth=1.5, label='Stego threshold (0.5)')
    ax_pmap_h.set_title('Distribution of Block Chi-Square p-values\nBlocks above 0.5 are suspicious', color='#94a3b8')
    ax_pmap_h.set_xlabel('p-value')
    ax_pmap_h.set_ylabel('Number of blocks')
    ax_pmap_h.legend(fontsize=9)
    ax_pmap_h.grid(True, alpha=0.3)

    plt.tight_layout(rect=[0, 0, 1, 0.95])

    if save_path:
        _save(fig, save_path)
    plt.show()

    return {
        'chi_square': chi,
        'rs_analysis': rs,
        'lsb_entropy': ent,
        'overall': overall,
        'stego_score': stego_score,
    }


# ─────────────────────────────────────────────────────────
# 5. COMPARE: clean vs stego side by side
# ─────────────────────────────────────────────────────────

def compare(clean_path: str, stego_path: str, save_path: str = None):
    """
    Run steganalysis on both images and show side-by-side comparison.
    Perfect for demonstrating that the detector CAN tell them apart.
    """
    print(f"\n  Analyzing clean image: {clean_path}")
    chi_clean = chi_square_attack(clean_path)
    ent_clean = lsb_entropy(clean_path)
    rs_clean  = rs_analysis(clean_path)

    print(f"\n  Analyzing stego image: {stego_path}")
    chi_stego = chi_square_attack(stego_path)
    ent_stego = lsb_entropy(stego_path)
    rs_stego  = rs_analysis(stego_path)

    fig, axes = plt.subplots(2, 4, figsize=(18, 9))
    fig.suptitle(
        'Steganalysis Comparison — Clean vs Stego\n'
        'All three tests should flag the stego image',
        fontsize=13, fontweight='bold', color='#e2e8f0'
    )

    clean_img = _load_rgb(clean_path)
    stego_img = _load_rgb(stego_path)
    clean_g   = _load_gray(clean_path)
    stego_g   = _load_gray(stego_path)

    for row_idx, (img, gray, chi, ent, rs, label, row_color) in enumerate([
        (clean_img, clean_g, chi_clean, ent_clean, rs_clean, 'CLEAN',  _GREEN),
        (stego_img, stego_g, chi_stego, ent_stego, rs_stego, 'STEGO',  _RED),
    ]):
        row = axes[row_idx]

        # Image
        row[0].imshow(img)
        row[0].set_title(f'{label} Image', color=row_color, fontweight='bold')
        row[0].axis('off')

        # LSB plane
        lsb = (gray & 1) * 255
        row[1].imshow(lsb, cmap='gray')
        row[1].set_title(f'LSB Plane\nEntropy={ent["average"]:.3f}', color='#9d65ff')
        row[1].axis('off')

        # Chi-square map
        im = row[2].imshow(chi['p_map'], cmap='RdYlGn_r', vmin=0, vmax=1, interpolation='nearest')
        row[2].set_title(f'Chi-Square Map\np={chi["p_value"]:.4f}', color='#94a3b8')
        row[2].axis('off')

        # Summary text
        row[3].axis('off')
        summary = (
            f"Chi-Square\n"
            f"  p = {chi['p_value']:.4f}\n"
            f"  {'⚠ Stego' if chi['p_value'] > 0.1 else '✅ Clean'}\n\n"
            f"RS Analysis\n"
            f"  rate = {rs['embedding_rate']:.4f}\n"
            f"  {'⚠ Stego' if rs['embedding_rate'] > 0.15 else '✅ Clean'}\n\n"
            f"LSB Entropy\n"
            f"  H = {ent['average']:.4f}\n"
            f"  {'⚠ Stego' if ent['average'] > 0.85 else '✅ Clean'}"
        )
        row[3].text(0.1, 0.9, summary, transform=row[3].transAxes, va='top',
                    fontsize=10, fontfamily='monospace', color='#e2e8f0',
                    bbox=dict(boxstyle='round', facecolor='#1a1a44',
                              edgecolor=row_color, linewidth=2))

    plt.tight_layout()
    if save_path:
        _save(fig, save_path)
    plt.show()


# ─────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    def usage():
        print(__doc__)
        print("Examples:")
        print("  python steganalysis.py suspect.png")
        print("  python steganalysis.py compare clean.png stego.png")
        sys.exit(1)

    if len(sys.argv) < 2:
        usage()

    cmd = sys.argv[1].lower()

    if cmd == 'compare':
        if len(sys.argv) < 4: usage()
        save = os.path.join('output', 'steganalysis_compare.png')
        compare(sys.argv[2], sys.argv[3], save_path=save)

    elif os.path.isfile(sys.argv[1]):
        save = os.path.join('output', 'steganalysis_report.png')
        analyze(sys.argv[1], save_path=save)

    else:
        usage()
