/**
 * LSB (Least Significant Bit) Steganography
 * Supports hiding text and images in cover images
 * Header format: [0x53,0x54,0x45,0x47] + type(1) + length(4) + data
 */
const LSB = {
    MARKER:     [0x53, 0x54, 0x45, 0x47], // "STEG"
    TYPE_TEXT:  0,
    TYPE_IMAGE: 1,

    /* ── Helpers ── */

    bytesToBits(bytes) {
        let bits = '';
        for (const b of bytes) bits += b.toString(2).padStart(8, '0');
        return bits;
    },

    bitsToBytes(bitStr) {
        const bytes = [];
        for (let i = 0; i + 8 <= bitStr.length; i += 8)
            bytes.push(parseInt(bitStr.slice(i, i + 8), 2));
        return bytes;
    },

    int32ToBytes(n) {
        return [(n >>> 24) & 0xFF, (n >>> 16) & 0xFF, (n >>> 8) & 0xFF, n & 0xFF];
    },

    bytesToInt32(b, o = 0) {
        return ((b[o] << 24) | (b[o+1] << 16) | (b[o+2] << 8) | b[o+3]) >>> 0;
    },

    int16ToBytes(n) {
        return [(n >>> 8) & 0xFF, n & 0xFF];
    },

    bytesToInt16(b, o = 0) {
        return (b[o] << 8) | b[o+1];
    },

    /* ── Capacity ── */

    getCapacity(w, h, bpc) {
        return Math.floor((w * h * 3 * bpc) / 8);
    },

    /* ── Core embed / extract ── */

    _embed(srcData, bitStr, bpc) {
        const data = new Uint8ClampedArray(srcData);
        const mask = (1 << bpc) - 1;
        let bi = 0;

        for (let i = 0; i < data.length && bi < bitStr.length; i++) {
            if ((i % 4) === 3) continue; // skip alpha
            let px = data[i] & ~mask; // clear LSBs
            let chunk = 0;
            for (let k = bpc - 1; k >= 0; k--) {
                if (bi < bitStr.length) chunk |= (parseInt(bitStr[bi++]) << k);
            }
            data[i] = px | chunk;
        }
        return data;
    },

    _extract(data, bpc) {
        let bits = '';
        const mask = (1 << bpc) - 1;
        for (let i = 0; i < data.length; i++) {
            if ((i % 4) === 3) continue;
            bits += (data[i] & mask).toString(2).padStart(bpc, '0');
        }
        return bits;
    },

    /* ── Encode Text ── */

    encodeText(coverData, w, h, text, bpc = 1) {
        const enc = new TextEncoder();
        const textBytes = enc.encode(text);
        const payload = [
            ...this.MARKER,
            this.TYPE_TEXT,
            ...this.int32ToBytes(textBytes.length),
            ...textBytes
        ];

        const cap = this.getCapacity(w, h, bpc);
        if (payload.length > cap)
            throw new Error(`Message too large! Need ${payload.length} bytes, capacity is ${cap} bytes.`);

        return this._embed(coverData, this.bytesToBits(payload), bpc);
    },

    /* ── Encode Image ── */

    encodeImage(coverData, cw, ch, secretData, sw, sh, bpc = 1) {
        const headerSize = 4 + 1 + 2 + 2; // MARKER + type + width + height
        const cap = this.getCapacity(cw, ch, bpc);
        const maxPixels = Math.floor((cap - headerSize) / 3);

        let esw = sw, esh = sh;
        if (esw * esh > maxPixels) {
            const scale = Math.sqrt(maxPixels / (esw * esh));
            esw = Math.max(1, Math.floor(esw * scale));
            esh = Math.max(1, Math.floor(esh * scale));
        }

        // Nearest-neighbour downsample
        const scaleX = sw / esw, scaleY = sh / esh;
        const imgBytes = [];
        for (let y = 0; y < esh; y++) {
            for (let x = 0; x < esw; x++) {
                const sx = Math.floor(x * scaleX);
                const sy = Math.floor(y * scaleY);
                const idx = (sy * sw + sx) * 4;
                imgBytes.push(secretData[idx], secretData[idx+1], secretData[idx+2]);
            }
        }

        const payload = [
            ...this.MARKER,
            this.TYPE_IMAGE,
            ...this.int16ToBytes(esw),
            ...this.int16ToBytes(esh),
            ...imgBytes
        ];

        if (payload.length > cap)
            throw new Error(`Secret image too large for this cover even after resize.`);

        return this._embed(coverData, this.bytesToBits(payload), bpc);
    },

    /* ── Decode ── */

    decode(stegoData, w, h, bpc = 1) {
        const bits  = this._extract(stegoData, bpc);
        const bytes = this.bitsToBytes(bits);

        // Check marker
        if (bytes[0] !== 0x53 || bytes[1] !== 0x54 ||
            bytes[2] !== 0x45 || bytes[3] !== 0x47) {
            throw new Error('No hidden data found. Check the method and bit count match the encoder.');
        }

        const type = bytes[4];

        if (type === this.TYPE_TEXT) {
            const len  = this.bytesToInt32(bytes, 5);
            if (len > bytes.length - 9) throw new Error('Corrupted data or wrong settings.');
            const dec  = new TextDecoder();
            return {
                type: 'text',
                data: dec.decode(new Uint8Array(bytes.slice(9, 9 + len)))
            };
        }

        if (type === this.TYPE_IMAGE) {
            const iw = this.bytesToInt16(bytes, 5);
            const ih = this.bytesToInt16(bytes, 7);
            const needed = 9 + iw * ih * 3;
            if (needed > bytes.length) throw new Error('Corrupted image data or wrong settings.');
            const raw = bytes.slice(9, needed);
            const rgba = new Uint8ClampedArray(iw * ih * 4);
            for (let i = 0; i < iw * ih; i++) {
                rgba[i*4]   = raw[i*3];
                rgba[i*4+1] = raw[i*3+1];
                rgba[i*4+2] = raw[i*3+2];
                rgba[i*4+3] = 255;
            }
            return { type: 'image', data: rgba, width: iw, height: ih };
        }

        throw new Error('Unknown data type in header.');
    }
};
