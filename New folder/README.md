# 🔐 Steganography Studio

> **Digital Image Processing — Bonus Project**
> Hide, extract, and detect secret data in images using LSB & DCT steganography.

---

## Project Structure

```
steganography-studio/
│
├── index.html              ← Browser demo (open directly, no server needed)
├── css/style.css
├── js/
│   ├── app.js              ← UI logic + steganalysis
│   ├── lsb.js              ← LSB algorithm (JS)
│   ├── dct.js              ← DCT algorithm (JS)
│   └── visualization.js   ← Bit planes, histogram, pixel inspector
│
├── lsb_steganography.py    ← Day 1: LSB encode/decode (NumPy + OpenCV)
├── visual_tools.py         ← Day 2: Bit planes, histogram, pixel inspector
├── metrics.py              ← Day 3: PSNR, MSE, SSIM
├── dct_steganography.py    ← Day 4: DCT encode/decode (SciPy)
├── steganalysis.py         ← Day 5: Chi-square, RS, entropy detection
├── main.py                 ← Interactive menu (runs everything)
│
├── samples/                ← Put your cover images here
├── output/                 ← Generated figures saved here
└── requirements.txt
```

---

## Quick Start

### Option A — Browser Demo (Easiest, no install)
```
Double-click  index.html
```
Opens in Chrome/Edge. Full demo with interactive UI.

### Option B — Python (Full features + report figures)
```bash
pip install -r requirements.txt
python main.py
```
Type `10` → Enter for full automated demo.

---

## What Each Python File Does

### `lsb_steganography.py`
```bash
python lsb_steganography.py encode  samples/cover.png  "Secret msg"  output/stego.png  1
python lsb_steganography.py decode  output/stego.png  1
python lsb_steganography.py test
```
- LSB encoding using NumPy vectorised operations
- Supports text and image-in-image hiding
- 1–4 bits per channel setting

### `visual_tools.py`
```bash
python visual_tools.py  full  samples/cover.png  output/stego.png
```
- Bit-plane slicer (8 planes, RGB channels)
- Histogram comparison (original vs stego)
- Difference map (amplified ×20)
- Interactive pixel inspector (click to read RGB values)

### `metrics.py`
```bash
python metrics.py  samples/cover.png  output/stego.png
```
| Metric | Formula | Good threshold |
|--------|---------|----------------|
| MSE | Σ(orig−stego)²/N | < 1.0 |
| PSNR | 20·log₁₀(255/√MSE) | > 40 dB |
| SSIM | Structural similarity | > 0.99 |

### `dct_steganography.py`
```bash
python dct_steganography.py encode  samples/cover.png  "Secret"  output/stego_dct.png
python dct_steganography.py decode  output/stego_dct.png
python dct_steganography.py compare samples/cover.png  "Secret"
```
- 8×8 block DCT (JPEG-style)
- Hides bits in mid-frequency coefficients
- More robust than LSB (survives mild JPEG compression)

### `steganalysis.py`
```bash
python steganalysis.py  output/stego.png
python steganalysis.py  compare  samples/cover.png  output/stego.png
```
Detects hidden data using 3 independent tests:
1. **Chi-Square Attack** — pixel pair frequency analysis
2. **RS Analysis** — Regular-Singular ratio
3. **LSB Entropy** — Shannon entropy of LSB plane

### `main.py` — Full menu
```
[1]  LSB Encode text          [7]  Visual Analysis
[2]  LSB Decode text          [8]  Quality Metrics
[3]  LSB Encode image         [9]  LSB vs DCT Comparison
[4]  LSB Decode image         [10] Full Demo (all outputs)
[5]  DCT Encode               [11] Steganalysis — detect
[6]  DCT Decode               [12] Steganalysis — compare
```

---

## Web UI Features

| Tab | What it shows |
|-----|---------------|
| **Encode** | Upload image → hide text or image → download stego PNG |
| **Decode** | Upload stego → extract hidden content |
| **Analyze** | Bit planes · Histogram · Pixel Inspector · Slider comparison |
| **Detect** | Chi-Square + Entropy + RS analysis with verdict |
| **About** | Aim, applications, how LSB works, quality metrics |

---

## Key Results (1-bit LSB on 512×512 image)

| Metric | Value | Interpretation |
|--------|-------|----------------|
| PSNR | ~51 dB | Excellent — imperceptible |
| MSE | ~0.25 | Near zero distortion |
| SSIM | ~0.9998 | Structurally identical |
| Changed px | ~0.11% | 1 in 900 pixels altered |
| Capacity | 98 KB | Per 512×512 image at 1-bit |

---

## Aim

To develop an interactive system for **hiding and analyzing secret information**
within digital images using steganography techniques, implementing both
spatial domain (LSB) and frequency domain (DCT) methods, with visualization
tools to demonstrate how and where data is hidden.

## Applications

- Secure communication (hidden messages)
- Digital watermarking & copyright
- Military/intelligence covert channels
- Medical image data embedding
- Cybersecurity & steganalysis forensics

---

## Viva One-Liner

> *"Our system not only hides data but visualizes it at bit-plane and frequency
> level — showing exactly where data is hidden, why it's undetectable, with
> PSNR metrics proving quality, and a steganalysis module that detects
> hidden data using chi-square and entropy tests."*
