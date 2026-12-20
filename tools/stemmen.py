"""Zet Nederlandse kreten (WAV uit 3ds-stemmen/) in het spel als DSP-ADPCM (mono, 48 kHz).
Nodig: numpy en ffmpeg.  Gebruik (vanuit de projectmap): python3 tools/stemmen.py [map voor controle-wavs]
Opbouw .adpcm: 0x08 databytes, 0x0c duur (float), 0x18 16 coefs, 0x60 samples, 0x64 Hz, 0x70 laatste sample, data op 0x78."""
import glob, os, struct, subprocess, sys, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc import read_arc, build_arc

KEUZE = {                                   # spelbestand: (kreet, nummer)
    # Ryunosuke
    'chr000_nhd_v_matta_eng':           ('Wacht even', 170),
    'chr000_nhd_v_igiari_eng':          ('Protest', 172),
    'chr000_nhd_v_igiari_shirouto_eng': ('Protest', 172),
    'chr000_nhd_v_kurae_eng':           ('Pak aan', 173),
    'chr000_nhd_v_chotto_eng':          ('Moment', 171),
    'chr000_nhd_v_kokoda_eng':          ('Kijk eens', 183),
    # Auchi
    'chr200_auc_v_igiari_eng':          ('Protest', 191),
    'chr200_auc_v_matta_eng':           ('Wacht even', 192),
    # Van Zieks
    'chr060_rkj_v_igiari_eng':          ('Protest', 175),
    'chr060_rkj_v_matta_eng':           ('Wacht even', 176),
    # Kazuma
    'chr100_asg_v_igiari_eng':          ('Protest', 179),
    'chr100_asg_v_matta_eng':           ('Wacht even', 180),
    # Gregson (aseri = dezelfde kreet, paniekerige houding)
    'chr070_grg_v_igiari_eng':          ('Protest', 212),
    'chr070_grg_v_matta_eng':           ('Wacht even', 199),
    'chr070_grg_v_matta_aseri_eng':     ('Wacht even', 199),
    # Susato
    'chr030_sst_v_igiari_eng':          ('Protest', 206),
    'chr030_sst_v_matta_eng':           ('Wacht even', 185),
    # Sholmes
    'chr010_hms_v_igiari_eng':          ('Protest', 201),
    'chr010_hms_v_matta_eng':           ('Wacht even', 194),
    # Iris
    'chr040_irs_v_igiari_eng':          ('Protest', 207),
    'chr040_irs_v_matta_eng':           ('Wacht even', 188),
}
BRON, DOEL = 'extracted/romfs/nativeNXx64/', 'mod/Nederlands/romfs/nativeNXx64/'

def decode(b):
    n = struct.unpack_from('<I', b, 0x60)[0]; co = struct.unpack_from('<16h', b, 0x18)
    o, h1, h2 = [], 0, 0
    for f in range((n + 13) // 14):
        q = b[0x78 + f * 8:0x80 + f * 8].ljust(8, b'\0'); k = q[0] >> 4; s = 1 << (q[0] & 15)
        for i in range(14):
            v = q[1 + i // 2]; v = v >> 4 if i % 2 == 0 else v & 15; v -= 16 * (v > 7)
            x = max(-32768, min(32767, (v * s * 2048 + 1024 + co[2 * k] * h1 + co[2 * k + 1] * h2) >> 11))
            o.append(x); h2, h1 = h1, x
    return np.array(o[:n], float)

def coefs(x):                               # 8 voorspellers via k-means op de voorspelfout
    p = np.concatenate([[0, 0], x, np.zeros(-len(x) % 14)])
    y, a, b = (p[2 - d:len(p) - d].reshape(-1, 14) for d in range(3))
    R = np.stack([(a*a).sum(1), (a*b).sum(1), (b*b).sum(1), (a*y).sum(1), (b*y).sum(1), (y*y).sum(1)], 1)
    w = 1 / (R[:, 5] + 14 * 50**2); R = R * w[:, None]      # stille en harde stukken even zwaar
    def los(r):
        d = r[0] * r[2] - r[1]**2 + 1e-9 * (r[0] * r[2] + 1e-12)
        return (r[3] * r[2] - r[4] * r[1]) / d, (r[4] * r[0] - r[3] * r[1]) / d
    c = np.array([los(r.sum(0)) for r in np.array_split(R[np.argsort(R[:, 3] / (R[:, 0] + 1e-12))], 8)])
    for _ in range(40):
        c1, c2 = c[:, 0], c[:, 1]
        e = (R[:, 5:6] - 2 * c1 * R[:, 3:4] - 2 * c2 * R[:, 4:5] + c1**2 * R[:, 0:1] + 2 * c1 * c2 * R[:, 1:2] + c2**2 * R[:, 2:3])
        g = e.argmin(1); c = np.array([los(R[g == i].sum(0)) if (g == i).any() else c[i] for i in range(8)])
    return np.clip(np.round(c * 2048), -32768, 32767).astype(int)

def encode(x, kop):
    x = np.clip(np.round(x), -32768, 32767).astype(int); n = len(x); co = coefs(x.astype(float))
    xs = [int(v) for v in x] + [0] * (-n % 14); out = bytearray(); h1 = h2 = 0
    for f in range(0, len(xs), 14):
        fr = xs[f:f + 14]; best = None
        for k in range(8):
            c1, c2 = int(co[k][0]), int(co[k][1]); a, b, m = h1, h2, 0
            for s in fr: m = max(m, abs(s - ((c1 * a + c2 * b) >> 11))); b, a = a, s
            s0 = 0
            while s0 < 12 and (m >> s0) > 7: s0 += 1
            for sh in range(max(0, s0 - 1), min(12, s0 + 1) + 1):
                a, b, e, nib = h1, h2, 0, []
                for s in fr:
                    p = c1 * a + c2 * b
                    q = max(-8, min(7, ((s << 11) - p + (1 << (10 + sh))) >> (11 + sh)))
                    r = max(-32768, min(32767, (q * (2048 << sh) + 1024 + p) >> 11))
                    nib.append(q & 15); e += (r - s)**2; b, a = a, r
                if best is None or e < best[0]: best = (e, k, sh, nib, a, b)
        _, k, sh, nib, h1, h2 = best
        out.append(k << 4 | sh); out += bytes(nib[i] << 4 | nib[i + 1] for i in range(0, 14, 2))
    h = bytearray(kop[:0x78]); rest = n % 14
    nb = n // 14 * 8 + (1 + (rest + 1) // 2 if rest else 0)
    struct.pack_into('<I', h, 0x08, nb); struct.pack_into('<f', h, 0x0c, n / 48000)
    struct.pack_into('<16h', h, 0x18, *co.flatten().tolist())
    struct.pack_into('<I', h, 0x60, n); struct.pack_into('<I', h, 0x70, n - 1)
    return bytes(h) + bytes(out) + bytes(-len(out) % 256)

def hard(x):                                # volume van het luidste deel
    e = np.sort([np.sqrt((s**2).mean()) for s in np.array_split(x, max(1, len(x) // 960))])
    return e[-12:].mean()

def wavbestand(kreet, nr):
    f, = glob.glob(f'3ds-stemmen/{kreet}/{kreet} {nr} (*).wav')
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ar', '48000', '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32) * 32768.0

if __name__ == '__main__':
    klaar = {}
    for naam, (kreet, nr) in KEUZE.items():
        paden = glob.glob(BRON + f'sound/se/*/wav/{naam}.adpcm'); assert paden, naam
        oud = open(paden[0], 'rb').read(); x = wavbestand(kreet, nr)
        x = x * min(hard(decode(oud)) / hard(x), 31500 / np.abs(x).max())
        nieuw = encode(x, oud); y = decode(nieuw)
        snr = 10 * np.log10((x**2).sum() / ((x - y)**2).sum())
        print(f'{naam:34} {kreet} {nr}  {len(x)/48000:.2f}s (was {struct.unpack_from("<f", oud, 12)[0]:.2f}s)  '
              f'volume {hard(y):.0f} (was {hard(decode(oud)):.0f})  kwaliteit {snr:.0f} dB')
        klaar[naam] = nieuw
        for p in paden:
            d = DOEL + p[len(BRON):]; os.makedirs(os.path.dirname(d), exist_ok=True)
            open(d, 'wb').write(open(p, 'rb').read()[:0x08] + nieuw[0x08:])
        if len(sys.argv) > 1:
            os.makedirs(sys.argv[1], exist_ok=True)
            w = wave.open(f'{sys.argv[1]}/{naam}.wav', 'w'); w.setparams((1, 2, 48000, 0, 'NONE', '')); w.writeframes(y.astype('<i2').tobytes()); w.close()
    for spel in ('GO', 'BB'):
        arc = f'archive/{spel}/snd_script_eng.arc'
        v = {e['name']: klaar[k] for e in read_arc(BRON + arc)[2] if (k := e['name'].split('\\')[-1]) in klaar}
        os.makedirs(os.path.dirname(DOEL + arc), exist_ok=True)
        open(DOEL + arc, 'wb').write(build_arc(BRON + arc, v)); print(arc, len(v), 'kreten')
