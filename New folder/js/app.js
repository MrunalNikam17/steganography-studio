/**
 * Steganography Studio — Main Application
 * Wires together LSB, DCT, Visualization modules with the UI
 */

/* ============================================================
   Global state
   ============================================================ */
const State = {
    // Images loaded in encode tab
    coverCanvas:   null,   // original cover canvas (offscreen)
    secretCanvas:  null,   // secret image canvas (offscreen)
    stegoData:     null,   // Uint8ClampedArray — last encoded result
    stegoW:        0,
    stegoH:        0,
    coverData:     null,   // original Uint8ClampedArray

    // Decode tab
    decodeStegoCanvas: null,

    // Analyze tab
    analyzeOrigData:  null,
    analyzeOrigW:     0,
    analyzeOrigH:     0,
    analyzeStegoData: null,
    analyzeStegoW:    0,
    analyzeStegoH:    0,

    // Inspector state
    inspectMode:  'original', // 'original' | 'stego'
    bpImage:      'original',
    bpChannel:    'R',

    // Comparison slider
    compSliderActive: false,
};

/* ============================================================
   Utility helpers
   ============================================================ */

function toast(msg, type = 'info') {
    const el = document.getElementById('toast');
    el.textContent = msg;
    el.className = `toast show ${type}`;
    setTimeout(() => el.classList.remove('show'), 3200);
}

function showStatus(id, msg, type) {
    const el = document.getElementById(id);
    el.textContent = msg;
    el.className = `status-msg ${type}`;
    el.classList.remove('hidden');
}

function hideStatus(id) {
    document.getElementById(id).classList.add('hidden');
}

function fmt(n) {
    if (n >= 1024 * 1024) return (n / (1024*1024)).toFixed(2) + ' MB';
    if (n >= 1024)         return (n / 1024).toFixed(1) + ' KB';
    return n + ' B';
}

function loadImageToCanvas(file) {
    return new Promise((resolve, reject) => {
        const img = new Image();
        const url = URL.createObjectURL(file);
        img.onload = () => {
            const c = document.createElement('canvas');
            c.width  = img.naturalWidth;
            c.height = img.naturalHeight;
            c.getContext('2d').drawImage(img, 0, 0);
            URL.revokeObjectURL(url);
            resolve(c);
        };
        img.onerror = reject;
        img.src = url;
    });
}

function drawToVisible(srcCanvas, destCanvas, maxH = 220) {
    const ar = srcCanvas.width / srcCanvas.height;
    destCanvas.style.display = 'block';
    destCanvas.classList.remove('hidden');
    const ctx = destCanvas.getContext('2d');
    destCanvas.width  = srcCanvas.width;
    destCanvas.height = srcCanvas.height;
    ctx.drawImage(srcCanvas, 0, 0);
}

function drawDataToCanvas(data, w, h, canvas) {
    canvas.width  = w;
    canvas.height = h;
    canvas.getContext('2d').putImageData(new ImageData(data, w, h), 0, 0);
}

function canvasToBlob(canvas) {
    return new Promise(r => canvas.toBlob(r, 'image/png'));
}

function downloadCanvas(canvas, filename) {
    canvas.toBlob(blob => {
        const a = document.createElement('a');
        a.href     = URL.createObjectURL(blob);
        a.download = filename;
        a.click();
        URL.revokeObjectURL(a.href);
    }, 'image/png');
}

function setupUploadZone(zoneId, inputId, callback) {
    const zone  = document.getElementById(zoneId);
    const input = document.getElementById(inputId);

    zone.addEventListener('click', () => input.click());
    input.addEventListener('change', e => { if (e.target.files[0]) callback(e.target.files[0]); });

    zone.addEventListener('dragover',  e => { e.preventDefault(); zone.classList.add('drag-over'); });
    zone.addEventListener('dragleave', ()  => zone.classList.remove('drag-over'));
    zone.addEventListener('drop', e => {
        e.preventDefault();
        zone.classList.remove('drag-over');
        const f = e.dataTransfer.files[0];
        if (f && f.type.startsWith('image/')) callback(f);
    });
}

function infoStr(canvas) {
    return `${canvas.width} × ${canvas.height} px · ${fmt(canvas.width * canvas.height * 4)} raw`;
}

/* ============================================================
   Tab navigation
   ============================================================ */

document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    });
});

document.querySelectorAll('.sub-tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.sub-tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.analysis-panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(`atab-${btn.dataset.atab}`).classList.add('active');
    });
});

/* ============================================================
   ENCODE TAB
   ============================================================ */

/* — Cover image — */
setupUploadZone('cover-upload-zone', 'cover-input', async file => {
    try {
        State.coverCanvas = await loadImageToCanvas(file);
        const zone = document.getElementById('cover-upload-zone');
        zone.style.display = 'none';
        const cv = document.getElementById('cover-canvas');
        drawToVisible(State.coverCanvas, cv);
        const info = document.getElementById('cover-info');
        info.textContent = infoStr(State.coverCanvas);
        info.classList.remove('hidden');
        updateCapacity();
        checkEncodeReady();
    } catch { toast('Failed to load image', 'error'); }
});

/* — Secret type toggle — */
document.querySelectorAll('.type-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.type-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const t = btn.dataset.type;
        document.getElementById('secret-text-section').classList.toggle('hidden', t !== 'text');
        document.getElementById('secret-image-section').classList.toggle('hidden', t !== 'image');
        updateCapacity();
        checkEncodeReady();
    });
});

/* — Text input — */
document.getElementById('secret-text').addEventListener('input', () => {
    const t = document.getElementById('secret-text').value;
    document.getElementById('char-count').textContent = t.length;
    document.getElementById('byte-count').textContent = new TextEncoder().encode(t).length;
    updateCapacity();
    checkEncodeReady();
});

/* — Secret image — */
setupUploadZone('secret-upload-zone', 'secret-input', async file => {
    try {
        State.secretCanvas = await loadImageToCanvas(file);
        const zone = document.getElementById('secret-upload-zone');
        zone.style.display = 'none';
        const cv = document.getElementById('secret-canvas');
        drawToVisible(State.secretCanvas, cv);
        const info = document.getElementById('secret-info');
        info.textContent = infoStr(State.secretCanvas);
        info.classList.remove('hidden');
        updateCapacity();
        checkEncodeReady();
    } catch { toast('Failed to load secret image', 'error'); }
});

/* — Method toggle — */
document.querySelectorAll('input[name="method"]').forEach(r => {
    r.addEventListener('change', () => {
        const isDCT = r.value === 'dct';
        document.getElementById('lsb-settings').style.opacity = isDCT ? '0.4' : '1';
        document.getElementById('lsb-settings').style.pointerEvents = isDCT ? 'none' : '';
        updateCapacity();
    });
});

/* — Bits slider — */
document.getElementById('bits-slider').addEventListener('input', e => {
    const v = e.target.value;
    document.getElementById('bits-value').textContent = `${v} bit${v > 1 ? 's' : ''}`;
    updateCapacity();
});

/* — Capacity display — */
function updateCapacity() {
    if (!State.coverCanvas) return;

    const method  = document.querySelector('input[name="method"]:checked').value;
    const bpc     = parseInt(document.getElementById('bits-slider').value);
    const w = State.coverCanvas.width, h = State.coverCanvas.height;

    let cap, dataSize;

    if (method === 'dct') {
        cap = DCT_STEG.getCapacity(w, h);
    } else {
        cap = LSB.getCapacity(w, h, bpc);
    }

    const secretType = document.querySelector('.type-btn.active').dataset.type;

    if (secretType === 'text') {
        const txt = document.getElementById('secret-text').value;
        dataSize  = new TextEncoder().encode(txt).length + 9; // header overhead
    } else {
        if (!State.secretCanvas) { dataSize = 0; }
        else {
            const sw = State.secretCanvas.width, sh = State.secretCanvas.height;
            dataSize = Math.min(sw * sh, cap - 9) * 3 + 9;
        }
    }

    document.getElementById('max-capacity').textContent = fmt(cap);
    document.getElementById('data-size').textContent    = dataSize ? fmt(dataSize) : '—';

    const pct = dataSize ? Math.min(100, (dataSize / cap) * 100) : 0;
    document.getElementById('cap-pct').textContent        = dataSize ? pct.toFixed(1) + '%' : '—';
    document.getElementById('progress-fill').style.width = pct + '%';
    document.getElementById('progress-fill').style.background =
        pct > 90 ? '#ef4444' : pct > 70 ? '#f59e0b' : 'linear-gradient(90deg,#7c3aed,#06b6d4)';
}

function checkEncodeReady() {
    const hasCover  = !!State.coverCanvas;
    const secretType = document.querySelector('.type-btn.active').dataset.type;
    const hasSecret = secretType === 'text'
        ? document.getElementById('secret-text').value.trim().length > 0
        : !!State.secretCanvas;
    document.getElementById('encode-btn').disabled = !(hasCover && hasSecret);
}

/* — Encode button — */
document.getElementById('encode-btn').addEventListener('click', async () => {
    const btn = document.getElementById('encode-btn');
    btn.textContent = '⏳ Encoding...';
    btn.disabled = true;
    hideStatus('encode-status');

    try {
        const method = document.querySelector('input[name="method"]:checked').value;
        const bpc    = parseInt(document.getElementById('bits-slider').value);
        const w = State.coverCanvas.width, h = State.coverCanvas.height;

        const ctx       = State.coverCanvas.getContext('2d');
        const coverData = ctx.getImageData(0, 0, w, h).data;

        let stegoData;
        const secretType = document.querySelector('.type-btn.active').dataset.type;

        if (method === 'lsb') {
            if (secretType === 'text') {
                const txt = document.getElementById('secret-text').value;
                stegoData = LSB.encodeText(coverData, w, h, txt, bpc);
            } else {
                const sc  = State.secretCanvas;
                const sCtx = sc.getContext('2d');
                const sd  = sCtx.getImageData(0, 0, sc.width, sc.height).data;
                stegoData = LSB.encodeImage(coverData, w, h, sd, sc.width, sc.height, bpc);
            }
        } else {
            if (secretType !== 'text') throw new Error('DCT method only supports text. Please switch to LSB for image hiding.');
            const txt = document.getElementById('secret-text').value;
            stegoData = DCT_STEG.encode(coverData, w, h, txt);
        }

        // Store globally
        State.stegoData  = stegoData;
        State.stegoW     = w;
        State.stegoH     = h;
        State.coverData  = coverData;

        // Show result
        showEncodeResult(coverData, stegoData, w, h, method, bpc);
        toast('Encoded successfully!', 'success');

    } catch (err) {
        showStatus('encode-status', '❌ ' + err.message, 'error');
        toast(err.message, 'error');
    } finally {
        btn.textContent = '🔒 Encode & Hide';
        btn.disabled = false;
    }
});

function showEncodeResult(coverData, stegoData, w, h, method, bpc) {
    // Draw original
    const origC = document.getElementById('res-original-canvas');
    drawDataToCanvas(coverData, w, h, origC);

    // Draw stego
    const stegoC = document.getElementById('res-stego-canvas');
    drawDataToCanvas(stegoData, w, h, stegoC);

    // Draw diff ×20
    const diffC = document.getElementById('res-diff-canvas');
    const diff  = Viz.createDiffImage(coverData, stegoData, 20);
    drawDataToCanvas(diff, w, h, diffC);

    // Metrics
    const psnr = Viz.calculatePSNR(coverData, stegoData);
    const mse  = Viz.calculateMSE(coverData, stegoData);
    const cap  = method === 'dct'
        ? DCT_STEG.getCapacity(w, h)
        : LSB.getCapacity(w, h, bpc);

    const row = document.getElementById('metrics-row');
    row.innerHTML = `
        <div class="metric-chip">
            <span class="m-label">PSNR</span>
            <span class="m-value">${isFinite(psnr) ? psnr.toFixed(2) + ' dB' : '∞'}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">MSE</span>
            <span class="m-value">${mse.toFixed(4)}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">Method</span>
            <span class="m-value">${method.toUpperCase()}${method === 'lsb' ? ' ' + bpc + '-bit' : ''}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">Image Size</span>
            <span class="m-value">${w} × ${h}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">Capacity</span>
            <span class="m-value">${fmt(cap)}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">Quality</span>
            <span class="m-value" style="color:${psnr > 45 ? '#10b981' : psnr > 35 ? '#f59e0b' : '#ef4444'}">
                ${psnr > 45 ? 'Excellent' : psnr > 35 ? 'Good' : 'Visible'}
            </span>
        </div>
    `;

    document.getElementById('encode-result').classList.remove('hidden');
}

/* — Download button — */
document.getElementById('download-btn').addEventListener('click', () => {
    if (!State.stegoData) return;
    const c = document.createElement('canvas');
    drawDataToCanvas(State.stegoData, State.stegoW, State.stegoH, c);
    downloadCanvas(c, 'stego_image.png');
    toast('Download started!', 'success');
});

/* — Analyze result button — */
document.getElementById('analyze-result-btn').addEventListener('click', () => {
    if (!State.stegoData || !State.coverData) return;
    loadAnalysisData(State.coverData, State.stegoW, State.stegoH, State.stegoData, State.stegoW, State.stegoH);
    // Switch to analyze tab
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    document.querySelector('[data-tab="analyze"]').classList.add('active');
    document.getElementById('tab-analyze').classList.add('active');
    toast('Loaded in Analyzer!', 'success');
});

/* — Copy to decode button — */
document.getElementById('copy-to-decode-btn').addEventListener('click', () => {
    if (!State.stegoData) return;
    const c = document.createElement('canvas');
    drawDataToCanvas(State.stegoData, State.stegoW, State.stegoH, c);
    State.decodeStegoCanvas = c;

    const dsc = document.getElementById('stego-canvas');
    drawToVisible(c, dsc);
    const info = document.getElementById('stego-info');
    info.textContent = infoStr(c);
    info.classList.remove('hidden');
    document.getElementById('decode-btn').disabled = false;

    // Switch to decode tab
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    document.querySelector('[data-tab="decode"]').classList.add('active');
    document.getElementById('tab-decode').classList.add('active');
    toast('Sent to Decoder!', 'success');
});

/* ============================================================
   DECODE TAB
   ============================================================ */

setupUploadZone('stego-upload-zone', 'stego-input', async file => {
    try {
        State.decodeStegoCanvas = await loadImageToCanvas(file);
        document.getElementById('stego-upload-zone').style.display = 'none';
        const cv = document.getElementById('stego-canvas');
        drawToVisible(State.decodeStegoCanvas, cv);
        const info = document.getElementById('stego-info');
        info.textContent = infoStr(State.decodeStegoCanvas);
        info.classList.remove('hidden');
        document.getElementById('decode-btn').disabled = false;
    } catch { toast('Failed to load image', 'error'); }
});

document.getElementById('decode-bits-slider').addEventListener('input', e => {
    document.getElementById('decode-bits-value').textContent = `${e.target.value} bit${e.target.value > 1 ? 's' : ''}`;
});

document.querySelectorAll('input[name="decode-method"]').forEach(r => {
    r.addEventListener('change', () => {
        const isDCT = r.value === 'dct';
        document.getElementById('decode-lsb-settings').style.opacity = isDCT ? '0.4' : '1';
        document.getElementById('decode-lsb-settings').style.pointerEvents = isDCT ? 'none' : '';
    });
});

document.getElementById('decode-btn').addEventListener('click', async () => {
    const btn = document.getElementById('decode-btn');
    btn.textContent = '⏳ Decoding...';
    btn.disabled = true;
    hideStatus('decode-status');

    try {
        const method = document.querySelector('input[name="decode-method"]:checked').value;
        const bpc    = parseInt(document.getElementById('decode-bits-slider').value);
        const c      = State.decodeStegoCanvas;
        const ctx    = c.getContext('2d');
        const data   = ctx.getImageData(0, 0, c.width, c.height).data;

        let result;
        if (method === 'lsb') {
            result = LSB.decode(data, c.width, c.height, bpc);
        } else {
            result = DCT_STEG.decode(data, c.width, c.height);
        }

        showDecodeResult(result);
        toast('Decoded successfully!', 'success');

    } catch (err) {
        showStatus('decode-status', '❌ ' + err.message, 'error');
        toast(err.message, 'error');
    } finally {
        btn.textContent = '🔓 Decode & Extract';
        btn.disabled = false;
    }
});

function showDecodeResult(result) {
    document.getElementById('decode-placeholder').classList.add('hidden');
    document.getElementById('decode-result-text').classList.add('hidden');
    document.getElementById('decode-result-image').classList.add('hidden');

    if (result.type === 'text') {
        document.getElementById('decoded-text-output').textContent = result.data;
        document.getElementById('decode-result-text').classList.remove('hidden');
    } else {
        const cv = document.getElementById('decoded-img-canvas');
        drawDataToCanvas(result.data, result.width, result.height, cv);
        cv.classList.remove('hidden');
        document.getElementById('decode-result-image').classList.remove('hidden');
    }
}

document.getElementById('copy-decoded-btn').addEventListener('click', () => {
    const txt = document.getElementById('decoded-text-output').textContent;
    navigator.clipboard.writeText(txt).then(() => toast('Copied!', 'success'));
});

document.getElementById('download-text-btn').addEventListener('click', () => {
    const txt = document.getElementById('decoded-text-output').textContent;
    const blob = new Blob([txt], {type: 'text/plain'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'decoded_secret.txt';
    a.click();
    toast('Downloaded!', 'success');
});

document.getElementById('download-decoded-img-btn').addEventListener('click', () => {
    downloadCanvas(document.getElementById('decoded-img-canvas'), 'decoded_image.png');
    toast('Download started!', 'success');
});

/* ============================================================
   ANALYZE TAB — image loading
   ============================================================ */

setupUploadZone('analyze-orig-zone', 'analyze-orig-input', async file => {
    try {
        const c = await loadImageToCanvas(file);
        const cv = document.getElementById('analyze-orig-canvas');
        drawToVisible(c, cv);
        const ctx = c.getContext('2d');
        State.analyzeOrigData = ctx.getImageData(0, 0, c.width, c.height).data;
        State.analyzeOrigW    = c.width;
        State.analyzeOrigH    = c.height;
        document.getElementById('analyze-orig-info').textContent = infoStr(c);
        document.getElementById('analyze-orig-info').classList.remove('hidden');
        checkAnalyzeReady();
    } catch { toast('Failed to load image', 'error'); }
});

setupUploadZone('analyze-stego-zone', 'analyze-stego-input', async file => {
    try {
        const c = await loadImageToCanvas(file);
        const cv = document.getElementById('analyze-stego-canvas');
        drawToVisible(c, cv);
        const ctx = c.getContext('2d');
        State.analyzeStegoData = ctx.getImageData(0, 0, c.width, c.height).data;
        State.analyzeStegoW    = c.width;
        State.analyzeStegoH    = c.height;
        document.getElementById('analyze-stego-info').textContent = infoStr(c);
        document.getElementById('analyze-stego-info').classList.remove('hidden');
        checkAnalyzeReady();
    } catch { toast('Failed to load image', 'error'); }
});

function checkAnalyzeReady() {
    const ok = State.analyzeOrigData && State.analyzeStegoData &&
               State.analyzeOrigW === State.analyzeStegoW &&
               State.analyzeOrigH === State.analyzeStegoH;
    document.getElementById('run-analysis-btn').disabled = !ok;
    if (State.analyzeOrigData && State.analyzeStegoData &&
        (State.analyzeOrigW !== State.analyzeStegoW || State.analyzeOrigH !== State.analyzeStegoH)) {
        toast('Images must be the same size for analysis!', 'error');
    }
}

document.getElementById('use-encoded-btn').addEventListener('click', () => {
    if (!State.coverData || !State.stegoData) {
        toast('Encode an image first!', 'error'); return;
    }
    loadAnalysisData(State.coverData, State.stegoW, State.stegoH, State.stegoData, State.stegoW, State.stegoH);
    toast('Loaded last encoded images!', 'success');
});

function loadAnalysisData(origData, origW, origH, stegoData, stegoW, stegoH) {
    State.analyzeOrigData  = origData;
    State.analyzeOrigW     = origW;
    State.analyzeOrigH     = origH;
    State.analyzeStegoData = stegoData;
    State.analyzeStegoW    = stegoW;
    State.analyzeStegoH    = stegoH;

    // Show thumbnails
    const oc = document.getElementById('analyze-orig-canvas');
    const sc = document.getElementById('analyze-stego-canvas');
    drawDataToCanvas(origData,  origW,  origH,  oc); oc.classList.remove('hidden');
    drawDataToCanvas(stegoData, stegoW, stegoH, sc); sc.classList.remove('hidden');

    document.getElementById('analyze-orig-info').textContent  = `${origW}×${origH}`;
    document.getElementById('analyze-orig-info').classList.remove('hidden');
    document.getElementById('analyze-stego-info').textContent = `${stegoW}×${stegoH}`;
    document.getElementById('analyze-stego-info').classList.remove('hidden');

    document.getElementById('run-analysis-btn').disabled = false;
}

document.getElementById('run-analysis-btn').addEventListener('click', () => {
    runAnalysis();
    toast('Analysis complete!', 'success');
});

/* ============================================================
   ANALYSIS — Bit Planes
   ============================================================ */

function runBitPlaneAnalysis() {
    const grid = document.getElementById('bitplane-grid');
    grid.innerHTML = '';

    const showBoth = State.bpImage === 'both';
    const sources = showBoth
        ? ['original', 'stego']
        : [State.bpImage];

    for (const src of sources) {
        const data = src === 'original' ? State.analyzeOrigData : State.analyzeStegoData;
        const w    = src === 'original' ? State.analyzeOrigW    : State.analyzeStegoW;
        const h    = src === 'original' ? State.analyzeOrigH    : State.analyzeStegoH;
        const ch   = State.bpChannel;

        for (let b = 7; b >= 0; b--) {
            const item = document.createElement('div');
            item.className = 'bitplane-item';

            const lbl = document.createElement('div');
            lbl.className = `bp-label${b <= 1 ? ' lsb-label' : ''}`;
            lbl.textContent = `Bit ${b}${showBoth ? ` (${src[0].toUpperCase()})` : ''}`;

            const cv = document.createElement('canvas');
            cv.className = `bp-canvas${b <= 1 ? ' lsb-highlight' : ''}`;

            item.appendChild(lbl);
            item.appendChild(cv);
            grid.appendChild(item);

            Viz.drawBitPlane(cv, data, w, h, b, ch);
        }
    }
}

// BP controls
document.querySelectorAll('[data-bp-img]').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('[data-bp-img]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        State.bpImage = btn.dataset.bpImg;
        if (State.analyzeOrigData) runBitPlaneAnalysis();
    });
});

document.querySelectorAll('[data-bp-ch]').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('[data-bp-ch]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        State.bpChannel = btn.dataset.bpCh;
        if (State.analyzeOrigData) runBitPlaneAnalysis();
    });
});

/* ============================================================
   ANALYSIS — Histogram
   ============================================================ */

function runHistogramAnalysis(channel = 'lum') {
    const origH  = Viz.getHistogram(State.analyzeOrigData,  channel);
    const stegoH = Viz.getHistogram(State.analyzeStegoData, channel);

    const color = channel === 'r' ? '#f87171' :
                  channel === 'g' ? '#4ade80' :
                  channel === 'b' ? '#60a5fa' : '#7c3aed';

    const oc = document.getElementById('hist-orig-canvas');
    const sc = document.getElementById('hist-stego-canvas');
    const dc = document.getElementById('hist-diff-canvas');

    oc.width = sc.width = dc.width = 380;
    oc.height = sc.height = dc.height = 180;

    Viz.drawHistogram(oc, origH,  color);
    Viz.drawHistogram(sc, stegoH, color);
    Viz.drawHistogramDiff(dc, origH, stegoH);

    // Stats
    const psnr = Viz.calculatePSNR(State.analyzeOrigData, State.analyzeStegoData);
    const mse  = Viz.calculateMSE(State.analyzeOrigData, State.analyzeStegoData);

    document.getElementById('hist-stats').innerHTML = `
        <div class="metric-chip">
            <span class="m-label">PSNR</span>
            <span class="m-value">${isFinite(psnr) ? psnr.toFixed(2) + ' dB' : '∞'}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">MSE</span>
            <span class="m-value">${mse.toFixed(4)}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">Detection Risk</span>
            <span class="m-value" style="color:${psnr > 45 ? '#10b981' : '#f59e0b'}">
                ${psnr > 45 ? 'Low (safe)' : 'Medium'}
            </span>
        </div>
    `;
}

document.querySelectorAll('input[name="hist-ch"]').forEach(r => {
    r.addEventListener('change', () => {
        if (State.analyzeOrigData) runHistogramAnalysis(r.value);
    });
});

/* ============================================================
   ANALYSIS — Pixel Inspector
   ============================================================ */

function setupPixelInspector() {
    const inspectCanvas = document.getElementById('inspector-canvas');
    const data = State.inspectMode === 'original' ? State.analyzeOrigData : State.analyzeStegoData;
    const w    = State.inspectMode === 'original' ? State.analyzeOrigW    : State.analyzeStegoW;
    const h    = State.inspectMode === 'original' ? State.analyzeOrigH    : State.analyzeStegoH;

    drawDataToCanvas(data, w, h, inspectCanvas);
    inspectCanvas.style.cursor = 'crosshair';

    inspectCanvas.onmousemove = (e) => {
        const rect  = inspectCanvas.getBoundingClientRect();
        const scaleX = w / rect.width;
        const scaleY = h / rect.height;
        const px = Math.floor((e.clientX - rect.left) * scaleX);
        const py = Math.floor((e.clientY - rect.top)  * scaleY);

        if (px < 0 || py < 0 || px >= w || py >= h) return;

        updateInspector(px, py, w);
        Viz.drawZoom(inspectCanvas, document.getElementById('zoom-canvas'), px, py, 5);

        // Tooltip
        const tip = document.getElementById('inspector-tooltip');
        tip.classList.remove('hidden');
        tip.style.left = (e.clientX - rect.left + 12) + 'px';
        tip.style.top  = (e.clientY - rect.top  - 30) + 'px';
        const idx = (py * w + px) * 4;
        tip.textContent = `(${px}, ${py}) R:${data[idx]} G:${data[idx+1]} B:${data[idx+2]}`;
    };

    inspectCanvas.onmouseleave = () => {
        document.getElementById('inspector-tooltip').classList.add('hidden');
    };
}

function updateInspector(px, py, w) {
    const origD  = State.analyzeOrigData;
    const stegoD = State.analyzeStegoData;

    const idx = (py * w + px) * 4;

    const or = origD[idx],   og = origD[idx+1],  ob = origD[idx+2];
    const sr = stegoD[idx],  sg = stegoD[idx+1], sb = stegoD[idx+2];

    document.getElementById('px-x').textContent = px;
    document.getElementById('px-y').textContent = py;

    document.getElementById('orig-r').textContent  = or;
    document.getElementById('orig-g').textContent  = og;
    document.getElementById('orig-b').textContent  = ob;
    document.getElementById('stego-r').textContent = sr;
    document.getElementById('stego-g').textContent = sg;
    document.getElementById('stego-b').textContent = sb;

    document.getElementById('orig-swatch').style.background  = `rgb(${or},${og},${ob})`;
    document.getElementById('stego-swatch').style.background = `rgb(${sr},${sg},${sb})`;

    // Bit display
    const bitEl = document.getElementById('bit-display');
    const channels = [
        { label: 'R', orig: or, stego: sr, cls: 'r-chip' },
        { label: 'G', orig: og, stego: sg, cls: 'g-chip' },
        { label: 'B', orig: ob, stego: sb, cls: 'b-chip' },
    ];
    bitEl.innerHTML = channels.map(ch => {
        const diff = ch.orig ^ ch.stego;
        return `<div class="bit-row">
            <span class="bit-row-label ${ch.cls}">${ch.label}</span>
            <span class="bit-val">${Viz.bitsHTML(ch.stego, diff)}</span>
            <span style="font-size:0.72rem;color:#64748b;margin-left:4px">(${ch.stego})</span>
        </div>`;
    }).join('');
}

document.getElementById('inspect-orig-btn').addEventListener('click', () => {
    State.inspectMode = 'original';
    document.getElementById('inspect-orig-btn').classList.add('active');
    document.getElementById('inspect-stego-btn').classList.remove('active');
    if (State.analyzeOrigData) setupPixelInspector();
});
document.getElementById('inspect-stego-btn').addEventListener('click', () => {
    State.inspectMode = 'stego';
    document.getElementById('inspect-stego-btn').classList.add('active');
    document.getElementById('inspect-orig-btn').classList.remove('active');
    if (State.analyzeStegoData) setupPixelInspector();
});

/* ============================================================
   ANALYSIS — Comparison Slider
   ============================================================ */

function setupComparisonSlider() {
    const container  = document.getElementById('comparison-container');
    const origCanvas = document.getElementById('comp-canvas-orig');
    const stegoCanvas= document.getElementById('comp-canvas-stego');
    const overlay    = document.getElementById('comp-overlay');
    const divider    = document.getElementById('comp-divider');

    const w = State.analyzeOrigW, h = State.analyzeOrigH;

    origCanvas.width  = stegoCanvas.width  = w;
    origCanvas.height = stegoCanvas.height = h;

    drawDataToCanvas(State.analyzeOrigData,  w, h, origCanvas);
    drawDataToCanvas(State.analyzeStegoData, w, h, stegoCanvas);

    // Copy stego size to overlay
    overlay.style.width = '50%';
    stegoCanvas.style.width  = container.offsetWidth + 'px';
    stegoCanvas.style.height = 'auto';

    function setSlider(pct) {
        overlay.style.width = pct + '%';
        divider.style.left  = pct + '%';
    }

    function getPercent(e) {
        const rect = container.getBoundingClientRect();
        const x = (e.touches ? e.touches[0].clientX : e.clientX) - rect.left;
        return Math.max(0, Math.min(100, (x / rect.width) * 100));
    }

    divider.addEventListener('mousedown',  () => { State.compSliderActive = true; });
    document.addEventListener('mousemove', e => { if (State.compSliderActive) setSlider(getPercent(e)); });
    document.addEventListener('mouseup',   () => { State.compSliderActive = false; });

    divider.addEventListener('touchstart',  () => { State.compSliderActive = true; });
    document.addEventListener('touchmove',  e => { if (State.compSliderActive) setSlider(getPercent(e)); });
    document.addEventListener('touchend',   () => { State.compSliderActive = false; });

    container.addEventListener('click', e => setSlider(getPercent(e)));

    // PSNR display
    const psnr = Viz.calculatePSNR(State.analyzeOrigData, State.analyzeStegoData);
    const mse  = Viz.calculateMSE(State.analyzeOrigData, State.analyzeStegoData);
    const ssim = Viz.calculateSSIM(State.analyzeOrigData, State.analyzeStegoData, w, h);

    document.getElementById('psnr-box').innerHTML = `
        <div class="metric-chip">
            <span class="m-label">PSNR</span>
            <span class="m-value">${isFinite(psnr) ? psnr.toFixed(2) + ' dB' : '∞'}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">MSE</span>
            <span class="m-value">${mse.toFixed(4)}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">SSIM</span>
            <span class="m-value">${ssim.toFixed(4)}</span>
        </div>
        <div class="metric-chip">
            <span class="m-label">Imperceptibility</span>
            <span class="m-value" style="color:${psnr>45?'#10b981':psnr>35?'#f59e0b':'#ef4444'}">
                ${psnr > 45 ? '✓ Excellent' : psnr > 35 ? 'Good' : 'Visible'}
            </span>
        </div>
    `;
}

/* ============================================================
   Run all analysis
   ============================================================ */

function runAnalysis() {
    const channel = document.querySelector('input[name="hist-ch"]:checked').value;

    runBitPlaneAnalysis();
    runHistogramAnalysis(channel);
    setupPixelInspector();
    setupComparisonSlider();
}

/* ============================================================
   STEGANALYSIS TAB
   ============================================================ */

const SA = {
    imageData: null,
    width: 0,
    height: 0,
};

setupUploadZone('sa-upload-zone', 'sa-input', async file => {
    const c = await loadImageToCanvas(file);
    document.getElementById('sa-upload-zone').style.display = 'none';
    const cv = document.getElementById('sa-canvas');
    drawToVisible(c, cv);
    const ctx = c.getContext('2d');
    SA.imageData = ctx.getImageData(0, 0, c.width, c.height).data;
    SA.width  = c.width;
    SA.height = c.height;
    document.getElementById('sa-info').textContent = infoStr(c);
    document.getElementById('sa-info').classList.remove('hidden');
    document.getElementById('sa-run-btn').disabled = false;
});

document.getElementById('sa-run-btn').addEventListener('click', () => {
    if (!SA.imageData) return;
    runSteganalysis();
});

function runSteganalysis() {
    const data = SA.imageData;
    const w = SA.width, h = SA.height;

    /* ── 1. Chi-square attack ── */
    // Build histogram of grey luminance values
    const hist = new Array(256).fill(0);
    for (let i = 0; i < data.length; i += 4) {
        const lum = Math.round(0.299*data[i] + 0.587*data[i+1] + 0.114*data[i+2]);
        hist[lum]++;
    }
    const even = hist.filter((_, i) => i % 2 === 0);
    const odd  = hist.filter((_, i) => i % 2 !== 0);
    let chi2 = 0, df = 0;
    for (let k = 0; k < 128; k++) {
        const total = even[k] + odd[k];
        if (total > 10) {
            const exp = total / 2;
            chi2 += (even[k]-exp)**2/exp + (odd[k]-exp)**2/exp;
            df++;
        }
    }
    // Approximate p-value using chi2 CDF (simplified for browser)
    const pVal = chiSquarePValue(chi2, df);

    /* ── 2. LSB Entropy per channel ── */
    const entropy = {};
    for (const [ci, ch] of [[0,'R'],[1,'G'],[2,'B']]) {
        let ones = 0, total = 0;
        for (let i = ci; i < data.length; i += 4) {
            ones += data[i] & 1;
            total++;
        }
        const p1 = ones / total, p0 = 1 - p1;
        const H = -(p0 * Math.log2(p0 + 1e-10) + p1 * Math.log2(p1 + 1e-10));
        entropy[ch] = { H, p1, p0 };
    }
    const avgH = (entropy.R.H + entropy.G.H + entropy.B.H) / 3;

    /* ── 3. RS-style noise estimation ── */
    // Simple: compare LSB plane noise to expected
    let lsbVariance = 0, total = 0;
    for (let i = 0; i < data.length; i += 4) {
        lsbVariance += (data[i] & 1);
        total++;
    }
    const lsbMean = lsbVariance / total;
    // Natural images typically have lsbMean ~ 0.3-0.5 (varies by image)
    // Stego images: lsbMean → 0.5 (random)
    const rsScore = Math.abs(lsbMean - 0.5);  // 0 = perfectly random = stego

    /* ── Determine verdicts ── */
    const chiFlag  = pVal > 0.1;
    const entFlag  = avgH > 0.9;
    const rsFlag   = rsScore < 0.02;
    const flagCount = [chiFlag, entFlag, rsFlag].filter(Boolean).length;

    let verdictText, verdictClass;
    if (flagCount >= 2) {
        verdictText  = '⚠ STEGO DETECTED — Image likely contains hidden data (' + flagCount + '/3 tests positive)';
        verdictClass = 'stego';
    } else if (flagCount === 1) {
        verdictText  = '⚡ INCONCLUSIVE — One test flagged (could be natural image statistics)';
        verdictClass = 'suspect';
    } else {
        verdictText  = '✅ LIKELY CLEAN — No hidden data detected (0/3 tests positive)';
        verdictClass = 'clean';
    }

    /* ── Render verdict banner ── */
    const vEl = document.getElementById('sa-verdict');
    vEl.textContent  = verdictText;
    vEl.className    = `sa-verdict ${verdictClass}`;
    vEl.classList.remove('hidden');

    /* ── Show results grid ── */
    document.getElementById('sa-results').style.display = 'grid';
    document.getElementById('sa-pair-card').classList.remove('hidden');

    /* ── Chi-Square card ── */
    const chiPct  = Math.min(100, pVal * 100);
    const chiFill = document.getElementById('sa-chi-fill');
    chiFill.style.width = chiPct + '%';
    chiFill.className   = 'sa-meter-fill' + (pVal > 0.5 ? ' danger' : pVal > 0.1 ? ' warn' : '');
    document.getElementById('sa-chi-pval').textContent = pVal.toFixed(4);
    const chiChip = document.getElementById('sa-chi-verdict');
    chiChip.textContent  = chiFlag ? '⚠ Suspicious (p > 0.1)' : '✅ Clean (p < 0.1)';
    chiChip.style.background = chiFlag ? 'rgba(239,68,68,0.15)' : 'rgba(16,185,129,0.15)';
    chiChip.style.color      = chiFlag ? '#fca5a5' : '#6ee7b7';
    chiChip.style.border     = `1px solid ${chiFlag ? '#ef4444' : '#10b981'}`;

    // Draw pair frequency chart
    drawPairChart(document.getElementById('sa-chi-canvas'), even, odd);

    /* ── Entropy card ── */
    const chColors = { R:'#f87171', G:'#4ade80', B:'#60a5fa' };
    document.getElementById('sa-entropy-grid').innerHTML = ['R','G','B'].map(ch => `
        <div class="sa-entropy-row">
            <span class="sa-entropy-ch" style="color:${chColors[ch]}">${ch}</span>
            <div class="sa-entropy-track">
                <div class="sa-entropy-bar" style="width:${entropy[ch].H*100}%;background:${entropy[ch].H > 0.9 ? '#ef4444' : entropy[ch].H > 0.8 ? '#f59e0b' : '#10b981'}"></div>
            </div>
            <span class="sa-entropy-val">${entropy[ch].H.toFixed(3)}</span>
        </div>
    `).join('');
    drawEntropyChart(document.getElementById('sa-entropy-canvas'), entropy);

    /* ── RS / Noise card ── */
    // Draw LSB plane
    const lsbCanvas = document.getElementById('sa-lsb-canvas');
    lsbCanvas.width  = w;
    lsbCanvas.height = h;
    const lsbPlane = new Uint8ClampedArray(w * h * 4);
    for (let i = 0; i < w * h; i++) {
        const v = (data[i*4] & 1) * 255;
        lsbPlane[i*4]   = v;
        lsbPlane[i*4+1] = v;
        lsbPlane[i*4+2] = v;
        lsbPlane[i*4+3] = 255;
    }
    lsbCanvas.getContext('2d').putImageData(new ImageData(lsbPlane, w, h), 0, 0);

    document.getElementById('sa-rs-stats').innerHTML = `
        <div class="sa-rs-row"><span class="sa-rs-key">LSB Mean</span><span>${lsbMean.toFixed(4)} ${lsbMean > 0.48 && lsbMean < 0.52 ? '⚠ near 0.5 = random' : '✅ natural'}</span></div>
        <div class="sa-rs-row"><span class="sa-rs-key">Randomness score</span><span>${(1 - rsScore*20).toFixed(3)} ${rsFlag ? '⚠ high' : '✅ normal'}</span></div>
        <div class="sa-rs-row"><span class="sa-rs-key">Avg LSB Entropy</span><span>${avgH.toFixed(4)} ${entFlag ? '⚠ > 0.9' : '✅ normal'}</span></div>
        <div class="sa-rs-row"><span class="sa-rs-key">Total pixels</span><span>${(w*h).toLocaleString()}</span></div>
        <div class="sa-rs-row"><span class="sa-rs-key">Result</span><span style="color:${rsFlag?'#fca5a5':'#6ee7b7'}">${rsFlag ? '⚠ Suspicious' : '✅ Clean'}</span></div>
    `;

    /* ── Full pair distribution chart ── */
    drawPairChart(document.getElementById('sa-pairs-canvas'), even, odd, true);

    toast('Detection complete!', flagCount >= 2 ? 'error' : 'success');
}

function drawPairChart(canvas, even, odd, full = false) {
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#0d0d1a';
    ctx.fillRect(0, 0, W, H);

    const count = full ? 128 : 60;
    const max   = Math.max(...even.slice(0,count), ...odd.slice(0,count)) || 1;
    const bw    = W / count / 2 - 0.5;
    const padB  = 18;

    for (let k = 0; k < count; k++) {
        const x    = (k / count) * W;
        const hE   = ((even[k] || 0) / max) * (H - padB - 4);
        const hO   = ((odd[k]  || 0) / max) * (H - padB - 4);
        ctx.fillStyle = '#7c3aed';
        ctx.fillRect(x,           H - padB - hE, bw, hE);
        ctx.fillStyle = '#06b6d4';
        ctx.fillRect(x + bw + 1,  H - padB - hO, bw, hO);
    }

    ctx.fillStyle = '#64748b';
    ctx.font = '9px monospace';
    ctx.fillText('0', 2, H - 4);
    ctx.fillText(Math.round(count/2).toString(), W/2 - 8, H - 4);
    ctx.fillText((count-1).toString(), W - 18, H - 4);
    ctx.fillStyle = '#7c3aed'; ctx.fillRect(W-60, 4, 8, 8);
    ctx.fillStyle = '#e2e8f0'; ctx.font = '9px sans-serif';
    ctx.fillText('Even', W-49, 12);
    ctx.fillStyle = '#06b6d4'; ctx.fillRect(W-60, 16, 8, 8);
    ctx.fillStyle = '#e2e8f0'; ctx.fillText('Odd', W-49, 24);
}

function drawEntropyChart(canvas, entropy) {
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#0d0d1a'; ctx.fillRect(0, 0, W, H);

    const chs = ['R','G','B'];
    const colors = ['#f87171','#4ade80','#60a5fa'];
    const bw = W / 3 * 0.5;
    const padB = 20;

    chs.forEach((ch, i) => {
        const H_val = entropy[ch].H;
        const x   = (i / 3 + 1/6) * W - bw/2;
        const bh  = H_val * (H - padB - 4);
        const col = H_val > 0.9 ? '#ef4444' : H_val > 0.8 ? '#f59e0b' : colors[i];
        const grad = ctx.createLinearGradient(0, H-padB-bh, 0, H-padB);
        grad.addColorStop(0, col);
        grad.addColorStop(1, col + '44');
        ctx.fillStyle = grad;
        ctx.fillRect(x, H - padB - bh, bw, bh);
        ctx.fillStyle = '#e2e8f0';
        ctx.font = '10px monospace';
        ctx.fillText(H_val.toFixed(3), x - 2, H - padB - bh - 3);
        ctx.fillStyle = colors[i];
        ctx.fillText(ch, x + bw/2 - 4, H - 4);
    });

    // Threshold line at 0.9
    const yLine = H - padB - 0.9 * (H - padB - 4);
    ctx.strokeStyle = '#ef4444';
    ctx.setLineDash([4, 3]);
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(0, yLine); ctx.lineTo(W, yLine); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = '#ef4444';
    ctx.font = '9px monospace';
    ctx.fillText('0.9 threshold', 2, yLine - 3);
}

// Chi-square p-value approximation (regularised incomplete gamma)
function chiSquarePValue(chi2, df) {
    if (df <= 0 || chi2 <= 0) return 0;
    return 1 - regularisedGammaP(df / 2, chi2 / 2);
}

function regularisedGammaP(a, x) {
    if (x < 0) return 0;
    if (x === 0) return 0;
    // Series expansion for small x, continued fraction for large
    let sum = 1 / a, term = 1 / a;
    for (let n = 1; n < 200; n++) {
        term *= x / (a + n);
        sum  += term;
        if (Math.abs(term) < 1e-10 * Math.abs(sum)) break;
    }
    return Math.min(1, sum * Math.exp(-x + a * Math.log(x) - logGamma(a)));
}

function logGamma(z) {
    // Lanczos approximation
    const g = 7;
    const C = [0.99999999999980993,676.5203681218851,-1259.1392167224028,
               771.32342877765313,-176.61502916214059,12.507343278686905,
               -0.13857109526572012,9.9843695780195716e-6,1.5056327351493116e-7];
    if (z < 0.5) return Math.log(Math.PI) - Math.log(Math.sin(Math.PI*z)) - logGamma(1-z);
    z -= 1;
    let x = C[0];
    for (let i = 1; i < g + 2; i++) x += C[i] / (z + i);
    const t = z + g + 0.5;
    return 0.5*Math.log(2*Math.PI) + (z+0.5)*Math.log(t) - t + Math.log(x);
}

/* ============================================================
   Init
   ============================================================ */

// Resize histogram canvases to match container on first render
window.addEventListener('resize', () => {
    if (State.analyzeOrigData) {
        const channel = document.querySelector('input[name="hist-ch"]:checked').value;
        runHistogramAnalysis(channel);
    }
});

toast('Steganography Studio ready!', 'success');
