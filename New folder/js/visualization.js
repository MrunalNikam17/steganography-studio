/**
 * Visualization module
 * Bit-plane viewer, histogram, difference image, PSNR/MSE, pixel zoom
 */
const Viz = {

    /* ── Bit Plane ── */

    /**
     * Returns Uint8ClampedArray (RGBA) showing one bit plane.
     * @param {Uint8ClampedArray} data - RGBA pixel data
     * @param {number} bitIndex - 0 (LSB) to 7 (MSB)
     * @param {string} ch - 'R' | 'G' | 'B'
     */
    getBitPlane(data, w, h, bitIndex, ch = 'R') {
        const offset = ch === 'R' ? 0 : ch === 'G' ? 1 : 2;
        const out = new Uint8ClampedArray(w * h * 4);
        for (let i = 0; i < w * h; i++) {
            const v = ((data[i*4 + offset] >> bitIndex) & 1) * 255;
            out[i*4]   = v;
            out[i*4+1] = v;
            out[i*4+2] = v;
            out[i*4+3] = 255;
        }
        return out;
    },

    drawBitPlane(canvas, data, w, h, bitIndex, ch = 'R') {
        canvas.width  = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        const plane = this.getBitPlane(data, w, h, bitIndex, ch);
        ctx.putImageData(new ImageData(plane, w, h), 0, 0);
    },

    /* ── Histogram ── */

    /**
     * Returns an array of 256 counts.
     * channel: 'r' | 'g' | 'b' | 'lum'
     */
    getHistogram(data, channel = 'lum') {
        const hist = new Array(256).fill(0);
        for (let i = 0; i < data.length; i += 4) {
            let v;
            if      (channel === 'r')   v = data[i];
            else if (channel === 'g')   v = data[i+1];
            else if (channel === 'b')   v = data[i+2];
            else v = Math.round(0.299*data[i] + 0.587*data[i+1] + 0.114*data[i+2]);
            hist[Math.min(255, Math.max(0, v))]++;
        }
        return hist;
    },

    drawHistogram(canvas, hist, color = '#7c3aed') {
        const ctx = canvas.getContext('2d');
        const W = canvas.width, H = canvas.height;
        ctx.clearRect(0, 0, W, H);

        // Background
        ctx.fillStyle = '#0d0d1a';
        ctx.fillRect(0, 0, W, H);

        const max = Math.max(...hist) || 1;
        const bw  = W / 256;
        const pad = 20; // bottom padding for labels

        for (let i = 0; i < 256; i++) {
            const bh = ((hist[i] / max) * (H - pad - 4));
            const grad = ctx.createLinearGradient(0, H - pad - bh, 0, H - pad);
            grad.addColorStop(0, color);
            grad.addColorStop(1, color + '55');
            ctx.fillStyle = grad;
            ctx.fillRect(i * bw, H - pad - bh, bw + 0.5, bh);
        }

        // Axis
        ctx.strokeStyle = '#2a2a5a';
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(0, H - pad); ctx.lineTo(W, H - pad); ctx.stroke();

        ctx.fillStyle = '#64748b';
        ctx.font = '10px monospace';
        ctx.fillText('0',   2, H - 5);
        ctx.fillText('128', W/2 - 12, H - 5);
        ctx.fillText('255', W - 22,   H - 5);
    },

    drawHistogramDiff(canvas, h1, h2) {
        const ctx = canvas.getContext('2d');
        const W = canvas.width, H = canvas.height;
        ctx.clearRect(0, 0, W, H);
        ctx.fillStyle = '#0d0d1a';
        ctx.fillRect(0, 0, W, H);

        const diffs = h2.map((v, i) => v - h1[i]);
        const maxD  = Math.max(...diffs.map(Math.abs)) || 1;
        const mid   = Math.floor((H - 20) / 2);
        const bw    = W / 256;

        for (let i = 0; i < 256; i++) {
            const d  = diffs[i];
            const bh = (Math.abs(d) / maxD) * (mid - 4);
            ctx.fillStyle = d > 0 ? '#06b6d4' : '#ef4444';
            if (d > 0) ctx.fillRect(i*bw, mid - bh, bw + 0.5, bh);
            else       ctx.fillRect(i*bw, mid,       bw + 0.5, bh);
        }

        // Centre line
        ctx.strokeStyle = '#3a3a6a';
        ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(0, mid); ctx.lineTo(W, mid); ctx.stroke();

        ctx.fillStyle = '#64748b';
        ctx.font = '10px monospace';
        ctx.fillText('+', 2, mid - 4);
        ctx.fillText('−', 2, mid + 14);
        ctx.fillText('0',   2, H - 3);
        ctx.fillText('255', W - 22, H - 3);
    },

    /* ── Metrics ── */

    calculateMSE(d1, d2) {
        let sum = 0, n = 0;
        for (let i = 0; i < d1.length; i++) {
            if ((i % 4) === 3) continue;
            const diff = d1[i] - d2[i];
            sum += diff * diff;
            n++;
        }
        return sum / (n || 1);
    },

    calculatePSNR(d1, d2) {
        const mse = this.calculateMSE(d1, d2);
        if (mse === 0) return Infinity;
        return 10 * Math.log10((255 * 255) / mse);
    },

    calculateSSIM(d1, d2, w, h) {
        // Simplified SSIM approximation
        const C1 = (0.01 * 255) ** 2;
        const C2 = (0.03 * 255) ** 2;
        let mu1 = 0, mu2 = 0, n = 0;

        for (let i = 0; i < d1.length; i += 4) {
            mu1 += 0.299*d1[i] + 0.587*d1[i+1] + 0.114*d1[i+2];
            mu2 += 0.299*d2[i] + 0.587*d2[i+1] + 0.114*d2[i+2];
            n++;
        }
        mu1 /= n; mu2 /= n;

        let sig1 = 0, sig2 = 0, sig12 = 0;
        for (let i = 0; i < d1.length; i += 4) {
            const l1 = 0.299*d1[i] + 0.587*d1[i+1] + 0.114*d1[i+2];
            const l2 = 0.299*d2[i] + 0.587*d2[i+1] + 0.114*d2[i+2];
            sig1  += (l1 - mu1) ** 2;
            sig2  += (l2 - mu2) ** 2;
            sig12 += (l1 - mu1) * (l2 - mu2);
        }
        sig1  = Math.sqrt(sig1  / (n-1));
        sig2  = Math.sqrt(sig2  / (n-1));
        sig12 = sig12 / (n-1);

        return ((2*mu1*mu2 + C1) * (2*sig12 + C2)) /
               ((mu1**2 + mu2**2 + C1) * (sig1**2 + sig2**2 + C2));
    },

    /* ── Difference image ── */

    createDiffImage(d1, d2, amp = 20) {
        const out = new Uint8ClampedArray(d1.length);
        for (let i = 0; i < d1.length; i++) {
            if ((i % 4) === 3) { out[i] = 255; continue; }
            out[i] = Math.min(255, Math.abs(d1[i] - d2[i]) * amp);
        }
        return out;
    },

    /* ── Zoom ── */

    drawZoom(srcCanvas, zoomCanvas, cx, cy, radius = 5) {
        const srcCtx  = srcCanvas.getContext('2d');
        const zoomCtx = zoomCanvas.getContext('2d');

        const size = radius * 2 + 1;
        const sx   = Math.max(0, cx - radius);
        const sy   = Math.max(0, cy - radius);

        let imgData;
        try { imgData = srcCtx.getImageData(sx, sy, size, size); }
        catch { return; }

        const ZW = zoomCanvas.width;
        const ZH = zoomCanvas.height;
        const ps = Math.floor(ZW / size); // pixel size in zoomed view

        zoomCtx.clearRect(0, 0, ZW, ZH);
        zoomCtx.fillStyle = '#0d0d1a';
        zoomCtx.fillRect(0, 0, ZW, ZH);

        for (let ry = 0; ry < size; ry++) {
            for (let rx = 0; rx < size; rx++) {
                const idx = (ry * size + rx) * 4;
                const r = imgData.data[idx];
                const g = imgData.data[idx+1];
                const b = imgData.data[idx+2];

                zoomCtx.fillStyle = `rgb(${r},${g},${b})`;
                zoomCtx.fillRect(rx * ps, ry * ps, ps, ps);

                // Highlight center
                if (rx === radius && ry === radius) {
                    zoomCtx.strokeStyle = '#ffff00';
                    zoomCtx.lineWidth   = 2;
                    zoomCtx.strokeRect(rx * ps + 1, ry * ps + 1, ps - 2, ps - 2);
                }

                // Grid lines
                zoomCtx.strokeStyle = 'rgba(255,255,255,0.08)';
                zoomCtx.lineWidth   = 0.5;
                zoomCtx.strokeRect(rx * ps, ry * ps, ps, ps);
            }
        }
    },

    /* ── Get pixel at position ── */

    getPixel(canvas, x, y) {
        const ctx = canvas.getContext('2d');
        try {
            const d = ctx.getImageData(x, y, 1, 1).data;
            return { r: d[0], g: d[1], b: d[2], a: d[3] };
        } catch {
            return null;
        }
    },

    /* ── Format byte as styled bits HTML ── */

    bitsHTML(val, changedMask = 0) {
        let s = '';
        for (let b = 7; b >= 0; b--) {
            const bit  = (val >> b) & 1;
            const chng = (changedMask >> b) & 1;
            const cls  = chng ? 'bit-changed' : (bit ? 'bit-1' : 'bit-0');
            s += `<span class="${cls}">${bit}</span>`;
        }
        return s;
    }
};
