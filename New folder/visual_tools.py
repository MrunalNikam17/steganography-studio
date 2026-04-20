"""
visual_tools.py
===============
Visualization tools for steganography analysis using Matplotlib + OpenCV.

Tools:
  • show_bit_planes()      – display all 8 bit-planes (0=LSB, 7=MSB)
  • show_histograms()      – compare pixel histograms (original vs stego)
  • show_difference_map()  – amplified difference between two images
  • pixel_inspector()      – interactive: click image to read RGB values
  • full_analysis()        – all four visualizations in one call

Usage:
    from visual_tools import full_analysis
    full_analysis('cover.png', 'stego.png')
"""

import cv2
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.widgets import RectangleSelector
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

_ACCENT  = '#7c3aed'
_CYAN    = '#06b6d4'
_GREEN   = '#10b981'
_RED     = '#ef4444'
_YELLOW  = '#f59e0b'


# ─────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────

def _load_rgb(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Cannot open image: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def _save_fig(fig, path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(path, dpi=120, bbox_inches='tight', facecolor=fig.get_facecolor())
    print(f"[✓] Figure saved → {path}")


# ─────────────────────────────────────────────────────────
# 1. BIT-PLANE SLICER
# ─────────────────────────────────────────────────────────

def show_bit_planes(image_path: str,
                    channel: str = 'R',
                    label: str = '',
                    save_path: str = None):
    """
    Display all 8 bit-planes (Bit 0 = LSB, Bit 7 = MSB) for one channel.

    Bit 0 plane of a stego image looks like random noise
    because the LSBs carry hidden data.

    Parameters
    ----------
    image_path : Path to image
    channel    : 'R', 'G', or 'B'
    label      : Title prefix ('Original' or 'Stego')
    save_path  : Optional path to save the figure
    """
    img = _load_rgb(image_path)
    ch_idx = {'R': 0, 'G': 1, 'B': 2}[channel.upper()]
    ch_data = img[:, :, ch_idx]

    fig, axes = plt.subplots(2, 4, figsize=(16, 8))
    fig.suptitle(
        f'Bit-Plane Visualization — {label or image_path}  (Channel: {channel})\n'
        f'Plane 0 = LSB (hidden data zone)   |   Plane 7 = MSB (image structure)',
        fontsize=13, fontweight='bold', color='#e2e8f0', y=0.98
    )

    for bit in range(8):
        row, col = divmod(bit, 4)
        ax = axes[row][col]

        plane = ((ch_data >> bit) & 1) * 255

        ax.imshow(plane, cmap='gray', vmin=0, vmax=255)
        ax.set_title(
            f'Bit {bit}  {"← LSB (data hidden here)" if bit == 0 else "← 2nd LSB" if bit == 1 else "← MSB" if bit == 7 else ""}',
            fontsize=9,
            color='#9d65ff' if bit <= 1 else '#22d3ee' if bit >= 6 else '#94a3b8'
        )
        ax.axis('off')

        # Highlight LSB planes
        if bit <= 1:
            for spine in ax.spines.values():
                spine.set_edgecolor('#7c3aed')
                spine.set_linewidth(2)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    if save_path:
        _save_fig(fig, save_path)
    plt.show()
    return fig


def compare_bit_planes(orig_path: str,
                       stego_path: str,
                       channel: str = 'R',
                       bit: int = 0,
                       save_path: str = None):
    """
    Side-by-side comparison of one bit-plane for original vs stego.
    The LSB plane (bit=0) shows the hidden data as pattern/noise.
    """
    orig  = _load_rgb(orig_path)
    stego = _load_rgb(stego_path)
    ch_idx = {'R': 0, 'G': 1, 'B': 2}[channel.upper()]

    orig_plane  = ((orig[:, :, ch_idx]  >> bit) & 1) * 255
    stego_plane = ((stego[:, :, ch_idx] >> bit) & 1) * 255
    diff_plane  = np.abs(orig_plane.astype(int) - stego_plane.astype(int)).astype(np.uint8)

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle(
        f'Bit-Plane {bit} Comparison ({channel} channel)  —  '
        f'{"LSB = Hidden data zone" if bit == 0 else f"Bit {bit}"}',
        fontsize=13, fontweight='bold', color='#e2e8f0'
    )

    for ax, plane, title, color in [
        (ax1, orig_plane,  'Original', '#94a3b8'),
        (ax2, stego_plane, 'Stego',    '#9d65ff'),
        (ax3, diff_plane,  'Difference (changed pixels = white)', _CYAN),
    ]:
        ax.imshow(plane, cmap='gray', vmin=0, vmax=255)
        ax.set_title(title, color=color, fontsize=11, fontweight='bold')
        ax.axis('off')

    n_changed = np.sum(diff_plane > 0)
    total_px  = diff_plane.size
    fig.text(0.5, 0.01,
             f'Changed pixels: {n_changed:,} / {total_px:,}  ({100*n_changed/total_px:.2f}%)',
             ha='center', color='#64748b', fontsize=10)

    plt.tight_layout()
    if save_path:
        _save_fig(fig, save_path)
    plt.show()
    return fig


# ─────────────────────────────────────────────────────────
# 2. HISTOGRAM COMPARISON
# ─────────────────────────────────────────────────────────

def _calc_histogram(img: np.ndarray, channel: str = 'all') -> np.ndarray:
    """Return 256-bin histogram for one channel or luminance."""
    if channel == 'all':
        lum = (0.299 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.114 * img[:, :, 2]).astype(np.uint8)
        return np.bincount(lum.flatten(), minlength=256).astype(float)
    ch_idx = {'R': 0, 'G': 1, 'B': 2}[channel.upper()]
    return np.bincount(img[:, :, ch_idx].flatten(), minlength=256).astype(float)


def show_histograms(orig_path: str,
                    stego_path: str,
                    channel: str = 'all',
                    save_path: str = None):
    """
    Compare pixel intensity histograms of original vs stego image.
    Good steganography → minimal visible histogram change.

    The difference plot reveals which intensity values were modified.
    """
    orig  = _load_rgb(orig_path)
    stego = _load_rgb(stego_path)

    channels = ['all', 'R', 'G', 'B'] if channel == 'all' else [channel]
    colors   = {
        'all': (_ACCENT, _CYAN),
        'R':   ('#f87171', '#fca5a5'),
        'G':   ('#4ade80', '#86efac'),
        'B':   ('#60a5fa', '#93c5fd'),
    }

    fig = plt.figure(figsize=(16, 4 * len(channels)))
    fig.suptitle(
        f'Histogram Comparison — {os.path.basename(orig_path)} vs {os.path.basename(stego_path)}\n'
        'Good steganography: histograms should look nearly identical',
        fontsize=13, fontweight='bold', color='#e2e8f0'
    )

    x = np.arange(256)

    for row_idx, ch in enumerate(channels):
        h_orig  = _calc_histogram(orig,  ch)
        h_stego = _calc_histogram(stego, ch)
        diff    = h_stego - h_orig
        c_orig, c_stego = colors[ch]

        ax1 = fig.add_subplot(len(channels), 3, row_idx * 3 + 1)
        ax2 = fig.add_subplot(len(channels), 3, row_idx * 3 + 2)
        ax3 = fig.add_subplot(len(channels), 3, row_idx * 3 + 3)

        # Original
        ax1.fill_between(x, h_orig,  alpha=0.8, color=c_orig,  label='Original')
        ax1.plot(x, h_orig, color=c_orig, linewidth=0.7)
        ax1.set_title(f'Original ({ch})', color=c_orig)
        ax1.set_xlabel('Pixel intensity (0–255)')
        ax1.set_ylabel('Frequency')

        # Stego
        ax2.fill_between(x, h_stego, alpha=0.8, color=c_stego, label='Stego')
        ax2.plot(x, h_stego, color=c_stego, linewidth=0.7)
        ax2.set_title(f'Stego ({ch})', color=c_stego)
        ax2.set_xlabel('Pixel intensity (0–255)')

        # Difference
        ax3.fill_between(x, diff, where=diff > 0, color=_CYAN,  alpha=0.8, label='Increased')
        ax3.fill_between(x, diff, where=diff < 0, color=_RED,   alpha=0.8, label='Decreased')
        ax3.axhline(0, color='#3a3a6a', linewidth=0.8)
        ax3.set_title(f'Difference ({ch})  [blue=↑, red=↓]', color='#94a3b8')
        ax3.set_xlabel('Pixel intensity (0–255)')
        ax3.legend(fontsize=8)

        for ax in (ax1, ax2, ax3):
            ax.grid(True, alpha=0.3)
            ax.set_xlim(0, 255)

    plt.tight_layout()
    if save_path:
        _save_fig(fig, save_path)
    plt.show()
    return fig


# ─────────────────────────────────────────────────────────
# 3. DIFFERENCE MAP
# ─────────────────────────────────────────────────────────

def show_difference_map(orig_path: str,
                        stego_path: str,
                        amplification: int = 20,
                        save_path: str = None):
    """
    Visualize pixel-level changes between original and stego image.

    The amplified difference (×20) reveals exactly where and how much
    each pixel was modified during encoding.
    """
    orig  = _load_rgb(orig_path).astype(np.int16)
    stego = _load_rgb(stego_path).astype(np.int16)

    diff        = np.abs(orig - stego)
    diff_amp    = np.clip(diff * amplification, 0, 255).astype(np.uint8)
    diff_gray   = diff.mean(axis=2)

    n_changed   = np.sum(diff.sum(axis=2) > 0)
    total_px    = orig.shape[0] * orig.shape[1]
    max_diff    = diff.max()
    mean_diff   = diff[diff > 0].mean() if n_changed > 0 else 0.0

    fig = plt.figure(figsize=(18, 10))
    fig.suptitle(
        f'Difference Map  (amplification ×{amplification})',
        fontsize=14, fontweight='bold', color='#e2e8f0'
    )

    gs = gridspec.GridSpec(2, 4, figure=fig, hspace=0.35, wspace=0.3)

    # Row 1: original, stego, diff (amplified), diff grayscale
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])
    ax4 = fig.add_subplot(gs[0, 3])

    ax1.imshow(orig.astype(np.uint8));   ax1.set_title('Original',        color='#94a3b8'); ax1.axis('off')
    ax2.imshow(stego.astype(np.uint8));  ax2.set_title('Stego Image',     color='#9d65ff'); ax2.axis('off')
    ax3.imshow(diff_amp);                ax3.set_title(f'Diff ×{amplification} (RGB)', color=_CYAN);  ax3.axis('off')
    im4 = ax4.imshow(diff_gray, cmap='hot')
    ax4.set_title('Diff Heatmap',        color=_RED);  ax4.axis('off')
    plt.colorbar(im4, ax=ax4, fraction=0.046)

    # Row 2: per-channel diffs
    ch_names  = ['Red channel', 'Green channel', 'Blue channel']
    ch_colors = ['#f87171',     '#4ade80',        '#60a5fa']

    for i in range(3):
        ax = fig.add_subplot(gs[1, i])
        ch_diff = np.clip(diff[:, :, i] * amplification, 0, 255).astype(np.uint8)
        ax.imshow(ch_diff, cmap='gray')
        ax.set_title(f'{ch_names[i]} diff ×{amplification}', color=ch_colors[i])
        ax.axis('off')

    # Stats box
    ax_stat = fig.add_subplot(gs[1, 3])
    ax_stat.axis('off')
    stats_text = (
        f"STATISTICS\n"
        f"{'─'*22}\n"
        f"Changed px : {n_changed:,}\n"
        f"Total px   : {total_px:,}\n"
        f"% Modified : {100*n_changed/total_px:.3f}%\n\n"
        f"Max diff   : {max_diff}\n"
        f"Mean diff  : {mean_diff:.4f}\n\n"
        f"Image size : {orig.shape[1]}×{orig.shape[0]}\n"
    )
    ax_stat.text(0.05, 0.95, stats_text,
                 transform=ax_stat.transAxes,
                 va='top', fontsize=11,
                 fontfamily='monospace',
                 color='#e2e8f0',
                 bbox=dict(boxstyle='round', facecolor='#1a1a44', edgecolor='#3a3a6a'))

    if save_path:
        _save_fig(fig, save_path)
    plt.show()
    return fig


# ─────────────────────────────────────────────────────────
# 4. INTERACTIVE PIXEL INSPECTOR
# ─────────────────────────────────────────────────────────

def pixel_inspector(orig_path: str, stego_path: str):
    """
    Interactive pixel inspector.
    Click anywhere on the stego image to see:
      • RGB values at that pixel (original vs stego)
      • Binary representation with changed bits highlighted
      • 11×11 zoomed view

    Controls: click to inspect a pixel, press 'q' to close.
    """
    orig  = _load_rgb(orig_path)
    stego = _load_rgb(stego_path)
    assert orig.shape == stego.shape, "Images must be the same size."

    fig, axes = plt.subplots(1, 3, figsize=(17, 7),
                             gridspec_kw={'width_ratios': [3, 1.4, 1.4]})
    fig.suptitle(
        'Pixel Inspector — Click anywhere to inspect pixel values\n'
        '(Changed bits shown in red)',
        fontsize=12, fontweight='bold', color='#e2e8f0'
    )

    ax_img, ax_info, ax_zoom = axes

    ax_img.imshow(stego)
    ax_img.set_title('Stego Image (click to inspect)', color='#9d65ff')
    ax_img.axis('off')

    ax_info.axis('off')
    ax_zoom.axis('off')

    # Initial placeholder text
    info_text = ax_info.text(0.05, 0.95, "Click on the image\nto inspect a pixel.",
                              transform=ax_info.transAxes,
                              va='top', fontsize=10,
                              fontfamily='monospace', color='#64748b')

    zoom_img_obj = [None]
    crosshair    = [None]

    def _bit_str_colored(val: int, changed_mask: int) -> str:
        bits = format(val, '08b')
        changed = format(changed_mask, '08b')
        result = ''
        for b, c in zip(bits, changed):
            result += f'[{b}]' if c == '1' else b
        return result

    def on_click(event):
        if event.inaxes != ax_img or event.xdata is None:
            return
        x = int(round(event.xdata))
        y = int(round(event.ydata))
        h, w = stego.shape[:2]
        x = np.clip(x, 0, w - 1)
        y = np.clip(y, 0, h - 1)

        # Pixel values
        or_  = orig[y, x]
        st_  = stego[y, x]
        diff = or_ ^ st_

        lines = [
            f"Position: ({x}, {y})",
            "─" * 24,
            f"Channel   Orig  Stego",
            f"Red (R) :  {or_[0]:3d}  →  {st_[0]:3d}  {'*' if diff[0] else ''}",
            f"Green(G):  {or_[1]:3d}  →  {st_[1]:3d}  {'*' if diff[1] else ''}",
            f"Blue (B):  {or_[2]:3d}  →  {st_[2]:3d}  {'*' if diff[2] else ''}",
            "",
            "Binary (changed bit = [b]):",
            f"R: {_bit_str_colored(st_[0], diff[0])}",
            f"G: {_bit_str_colored(st_[1], diff[1])}",
            f"B: {_bit_str_colored(st_[2], diff[2])}",
            "",
            f"Hex: #{st_[0]:02X}{st_[1]:02X}{st_[2]:02X}",
        ]

        info_text.set_text('\n'.join(lines))
        info_text.set_color('#e2e8f0')

        # Crosshair
        if crosshair[0]:
            for line in crosshair[0]:
                line.remove()
        crosshair[0] = [
            ax_img.axhline(y, color='#ffff00', linewidth=0.8, alpha=0.8),
            ax_img.axvline(x, color='#ffff00', linewidth=0.8, alpha=0.8),
        ]

        # Zoom view
        R = 5
        x0, x1 = max(0, x - R), min(w, x + R + 1)
        y0, y1 = max(0, y - R), min(h, y + R + 1)
        patch = stego[y0:y1, x0:x1]

        ax_zoom.cla()
        ax_zoom.imshow(patch, interpolation='nearest',
                       extent=[x0, x1, y1, y0], aspect='auto')
        ax_zoom.set_title(f'Zoom 11×11 around ({x},{y})', color='#94a3b8', fontsize=9)
        ax_zoom.axhline(y, color='#ffff00', linewidth=1)
        ax_zoom.axvline(x, color='#ffff00', linewidth=1)
        ax_zoom.axis('off')

        fig.canvas.draw_idle()

    fig.canvas.mpl_connect('button_press_event', on_click)
    plt.tight_layout()
    plt.show()


# ─────────────────────────────────────────────────────────
# 5. COMBINED FULL ANALYSIS
# ─────────────────────────────────────────────────────────

def full_analysis(orig_path: str,
                  stego_path: str,
                  channel: str = 'R',
                  save_dir: str = 'output'):
    """
    Run all four visualizations in sequence:
      1. Bit-plane viewer (original & stego side-by-side)
      2. Histogram comparison
      3. Difference map
      4. Interactive pixel inspector

    Parameters
    ----------
    orig_path  : Path to original cover image
    stego_path : Path to stego image
    channel    : 'R', 'G', or 'B' for bit-plane analysis
    save_dir   : Directory to save figures (None = don't save)
    """
    print(f"\n{'═'*55}")
    print("  Steganography Studio — Visual Analysis")
    print(f"{'═'*55}")
    print(f"  Original : {orig_path}")
    print(f"  Stego    : {stego_path}")
    print(f"{'═'*55}\n")

    sp = lambda name: os.path.join(save_dir, name) if save_dir else None

    print("[1/4] Bit-plane comparison (bit 0 — LSB) …")
    compare_bit_planes(orig_path, stego_path, channel, bit=0,
                       save_path=sp('bit_plane_0_compare.png'))

    print("[2/4] Full bit-plane viewer (stego) …")
    show_bit_planes(stego_path, channel, label='Stego',
                    save_path=sp('bit_planes_stego.png'))

    print("[3/4] Histogram comparison …")
    show_histograms(orig_path, stego_path,
                    save_path=sp('histogram_compare.png'))

    print("[4/4] Difference map …")
    show_difference_map(orig_path, stego_path,
                        save_path=sp('difference_map.png'))

    print("\n[5] Interactive Pixel Inspector (close window when done) …")
    pixel_inspector(orig_path, stego_path)

    print("\n[✓] Full analysis complete.")
    if save_dir:
        print(f"    Figures saved in '{save_dir}/'")


# ─────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    import sys

    def usage():
        print(__doc__)
        print("Examples:")
        print("  python visual_tools.py  bitplane   cover.png  R")
        print("  python visual_tools.py  histogram  cover.png  stego.png")
        print("  python visual_tools.py  diffmap    cover.png  stego.png  20")
        print("  python visual_tools.py  inspect    cover.png  stego.png")
        print("  python visual_tools.py  full       cover.png  stego.png")
        sys.exit(1)

    if len(sys.argv) < 3:
        usage()

    cmd = sys.argv[1].lower()

    if cmd == 'bitplane':
        ch = sys.argv[3] if len(sys.argv) > 3 else 'R'
        show_bit_planes(sys.argv[2], ch, label=os.path.basename(sys.argv[2]))

    elif cmd == 'histogram':
        if len(sys.argv) < 4: usage()
        show_histograms(sys.argv[2], sys.argv[3])

    elif cmd == 'diffmap':
        if len(sys.argv) < 4: usage()
        amp = int(sys.argv[4]) if len(sys.argv) > 4 else 20
        show_difference_map(sys.argv[2], sys.argv[3], amp)

    elif cmd == 'inspect':
        if len(sys.argv) < 4: usage()
        pixel_inspector(sys.argv[2], sys.argv[3])

    elif cmd == 'full':
        if len(sys.argv) < 4: usage()
        full_analysis(sys.argv[2], sys.argv[3])

    else:
        usage()
