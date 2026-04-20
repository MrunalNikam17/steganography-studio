/**
 * DCT (Discrete Cosine Transform) Steganography
 * Hides text in mid-frequency DCT coefficients of 8×8 pixel blocks.
 * Header: [0x44,0x43,0x54,0x53] + length(4) + data
 * Works only on the Red channel for simplicity.
 */
const DCT_STEG = {
    MARKER:   [0x44, 0x43, 0x54, 0x53], // "DCTS"
    BLOCK:    8,
    STRENGTH: 22, // quantisation step — higher = less visual change, lower capacity
    // Mid-frequency zigzag positions (row, col) — best for hiding
    POSITIONS: [[0,3],[1,2],[2,1],[3,0],[0,4],[1,3],[2,2],[3,1],[4,0]],

    /* ── 1-D DCT / IDCT ── */

    dct1d(v) {
        const N = v.length;
        return Array.from({length: N}, (_, k) => {
            const ck = k === 0 ? Math.sqrt(1 / N) : Math.sqrt(2 / N);
            let s = 0;
            for (let n = 0; n < N; n++)
                s += v[n] * Math.cos(Math.PI * k * (2*n + 1) / (2 * N));
            return ck * s;
        });
    },

    idct1d(v) {
        const N = v.length;
        return Array.from({length: N}, (_, n) => {
            let s = 0;
            for (let k = 0; k < N; k++) {
                const ck = k === 0 ? Math.sqrt(1 / N) : Math.sqrt(2 / N);
                s += ck * v[k] * Math.cos(Math.PI * k * (2*n + 1) / (2 * N));
            }
            return s;
        });
    },

    /* ── 2-D DCT on 8×8 block ── */

    dct2d(block) {
        const rows = block.map(r => this.dct1d(r));                     // rows
        const t    = Array.from({length:8}, (_,i) => rows.map(r=>r[i])); // transpose
        const cols = t.map(r => this.dct1d(r));                          // cols
        return Array.from({length:8}, (_,i) => cols.map(r=>r[i]));       // transpose back
    },

    idct2d(block) {
        const rows = block.map(r => this.idct1d(r));
        const t    = Array.from({length:8}, (_,i) => rows.map(r=>r[i]));
        const cols = t.map(r => this.idct1d(r));
        return Array.from({length:8}, (_,i) => cols.map(r=>r[i]));
    },

    /* ── Capacity ── */

    getCapacity(w, h) {
        const bx = Math.floor(w / 8);
        const by = Math.floor(h / 8);
        return Math.floor(bx * by * this.POSITIONS.length / 8) - 8; // minus header
    },

    /* ── Encode ── */

    encode(coverData, w, h, text) {
        const enc = new TextEncoder();
        const tb  = enc.encode(text);
        const payload = [
            ...this.MARKER,
            (tb.length >>> 24) & 0xFF, (tb.length >>> 16) & 0xFF,
            (tb.length >>> 8)  & 0xFF,  tb.length & 0xFF,
            ...tb
        ];

        let bits = '';
        for (const b of payload) bits += b.toString(2).padStart(8, '0');

        const cap = this.getCapacity(w, h) * 8;
        if (bits.length > cap)
            throw new Error(`Text too long for DCT encoding. Max ${this.getCapacity(w,h)} bytes.`);

        const data = new Uint8ClampedArray(coverData);
        const bx = Math.floor(w / 8);
        const by = Math.floor(h / 8);
        const Q  = this.STRENGTH;
        let bi   = 0;

        for (let by_ = 0; by_ < by && bi < bits.length; by_++) {
            for (let bx_ = 0; bx_ < bx && bi < bits.length; bx_++) {

                const ox = bx_ * 8, oy = by_ * 8;

                // Extract 8×8 Red channel, centre on 0
                const B = Array.from({length:8}, (_,r) =>
                    Array.from({length:8}, (_,c) =>
                        data[((oy+r)*w + (ox+c))*4] - 128));

                const D = this.dct2d(B);

                // Embed bits in mid-frequency coefficients
                for (const [r,c] of this.POSITIONS) {
                    if (bi >= bits.length) break;
                    const bit = parseInt(bits[bi++]);
                    let q = Math.round(D[r][c] / Q);
                    // Make q even for bit=0, odd for bit=1
                    if ((Math.abs(q) % 2) !== bit) q += (q >= 0 ? 1 : -1);
                    D[r][c] = q * Q;
                }

                // IDCT back to spatial
                const R = this.idct2d(D);

                for (let r = 0; r < 8; r++) {
                    for (let c = 0; c < 8; c++) {
                        const idx = ((oy+r)*w + (ox+c))*4;
                        data[idx] = Math.max(0, Math.min(255, Math.round(R[r][c] + 128)));
                    }
                }
            }
        }

        return data;
    },

    /* ── Decode ── */

    decode(stegoData, w, h) {
        const bx = Math.floor(w / 8);
        const by = Math.floor(h / 8);
        const Q  = this.STRENGTH;

        // We need at most (marker + 4-byte length + 64KB data) × 8 bits
        const maxBits = (4 + 4 + 65536) * 8;
        let bits = '';

        outer:
        for (let by_ = 0; by_ < by; by_++) {
            for (let bx_ = 0; bx_ < bx; bx_++) {
                if (bits.length >= maxBits) break outer;

                const ox = bx_ * 8, oy = by_ * 8;
                const B = Array.from({length:8}, (_,r) =>
                    Array.from({length:8}, (_,c) =>
                        stegoData[((oy+r)*w + (ox+c))*4] - 128));

                const D = this.dct2d(B);

                for (const [r,c] of this.POSITIONS) {
                    const q = Math.round(D[r][c] / Q);
                    bits += (Math.abs(q) % 2 === 1) ? '1' : '0';
                }
            }
        }

        // Bits → bytes
        const bytes = [];
        for (let i = 0; i + 8 <= bits.length; i += 8)
            bytes.push(parseInt(bits.slice(i, i+8), 2));

        // Verify marker
        if (bytes[0] !== 0x44 || bytes[1] !== 0x43 ||
            bytes[2] !== 0x54 || bytes[3] !== 0x53)
            throw new Error('No DCT-encoded data found. Ensure method is set to DCT.');

        const len = ((bytes[4]<<24)|(bytes[5]<<16)|(bytes[6]<<8)|bytes[7]) >>> 0;
        if (len > bytes.length - 8) throw new Error('Corrupted DCT data.');

        const dec = new TextDecoder();
        return {
            type: 'text',
            data: dec.decode(new Uint8Array(bytes.slice(8, 8 + len)))
        };
    }
};
