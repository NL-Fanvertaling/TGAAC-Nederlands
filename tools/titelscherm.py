"""Vertaal 'Press any button' / 'Press any key' op het titelscherm (title_all_BM_NOMIP_HQ_eng).
Nodig: pip install pillow numpy etcpak.  Gebruik (vanuit de projectmap): python3 tools/titelscherm.py [voorbeeld.png]
Schrijft de nieuwe textuur naar mod/texturen/<arc>/; tools/build.py neemt hem mee bij het bouwen van die ARC.

De textuur is 2048x2048 BC7 (Tegra block-linear, blokhoogte 16). In de band y 705-925 staat de tekst als:
  R, B: lichte/donkere vulling (verloop van boven naar onder), A: dekking, G: gloed rond de letters.
Alleen de 4x4-blokken rond de tekst worden vervangen; de rest blijft bit voor bit het origineel."""
import io, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import etcpak
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc import read_arc, entry_data

ARC = 'archive/common/title_select_eng.arc'
NAAM = 'UI\\4_menu\\40_title\\tex\\title_all_BM_NOMIP_HQ_eng'
BRON = os.path.join('extracted/romfs/nativeNXx64', ARC)
DOEL = os.path.join('mod/texturen', ARC, NAAM.replace('\\', '#'))
FONT = '/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc'   # lijkt het meest op het origineel
GROOTTE = 65
REGELS = [  # (Engels, Nederlands, bovenkant inkt Engels, links, rechts)
    ('Press any button', 'Druk op een knop', 723, 1029, 1626),
    ('Press any key', 'Druk op een toets', 833, 1094, 1582),
]
VAK = (708, 924, 900, 1800)          # y0, y1, x0, x1: hier wordt de tekst opnieuw getekend
ACHTERGROND = np.array([129, 0, 117, 16], float)
N = 2048; NB = N // 4

y, x = np.mgrid[0:NB, 0:NB]; X = x * 16; G = NB * 16 // 64
SWIZ = ((y // 128) * G * 16 * 512 + (X // 64) * 16 * 512 + ((y % 128) // 8) * 512
        + ((X % 64) // 32) * 256 + ((y % 8) // 2) * 64 + ((X % 32) // 16) * 32 + (y % 2) * 16) // 16
assert len(np.unique(SWIZ)) == NB * NB


def decode(tex):
    b = np.frombuffer(tex[24:], np.uint8).reshape(-1, 16)[SWIZ].tobytes()
    h = (b'DDS ' + struct.pack('<7I', 124, 0x81007, N, N, len(b), 0, 1) + bytes(44)
         + struct.pack('<8I', 32, 4, 0x30315844, 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
         + struct.pack('<5I', 98, 3, 0, 1, 0))
    return np.asarray(Image.open(io.BytesIO(h + b)).convert('RGBA')).astype(float)


def masker(tekst, links, rechts, boven, f):
    """Dekking 0..1 (2048x2048), tekst gecentreerd tussen links en rechts, inkt-bovenkant op boven (+5, zoals gemeten)."""
    k, X0, B, H = 4, 800, 1100, 200                      # tekenvlak: x 800-1900, y boven-40 .. boven+160
    im = Image.new('L', (B * k, H * k)); d = ImageDraw.Draw(im)
    fk = ImageFont.truetype(FONT, GROOTTE * k); b = fk.getbbox(tekst)
    links_nieuw = (links + rechts) / 2 - (b[2] - b[0]) / k / 2
    d.text(((links_nieuw - X0) * k - b[0], (40 + 5) * k - b[1]), tekst, font=fk, fill=255)
    klein = np.asarray(im.resize((B, H), Image.BOX)) / 255.
    m = np.zeros((N, N)); m[boven - 40:boven - 40 + H, X0:X0 + B] = klein
    return m


def main():
    data, _, ents = read_arc(BRON)
    oud = entry_data(data, [e for e in ents if e['name'] == NAAM][0])
    a = decode(oud)
    f = ImageFont.truetype(FONT, GROOTTE)
    y0, y1, x0, x1 = VAK

    # vulling per rij en gloed afleiden uit de Engelse tekst
    eng = sum(masker(e, l, r, t, f) for e, _, t, l, r in REGELS).clip(0, 1)
    vol = eng > .95
    rijen = np.arange(N); vul = {}
    for c in (0, 2, 3):                                  # per regel een vloeiend verloop (2e-graads fit)
        vul[c] = np.zeros(N)
        for _, _, t, _, _ in REGELS:
            ys = [r for r in range(t - 10, t + 100) if vol[r, x0:x1].sum() > 40]
            w = [np.median(a[r, x0:x1, c][vol[r, x0:x1]]) for r in ys]
            p = np.polyfit(ys, w, 2); rr = np.arange(t - 25, t + 115)
            vul[c][rr] = np.polyval(p, np.clip(rr, min(ys), max(ys)))
    beste = None
    for s in (4, 6, 8, 10, 12):
        for k in (2, 3, 4, 5, 6):
            g = np.asarray(Image.fromarray((eng * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s))) / 255. * k
            e = abs(np.clip(g, 0, 1)[y0:y1, x0:x1] * 255 - a[y0:y1, x0:x1, 1]).mean()
            if beste is None or e < beste[0]: beste = (e, s, k)
    _, s, k = beste

    nl = sum(masker(n, l, r, t, f) for _, n, t, l, r in REGELS).clip(0, 1)
    nieuw = a.copy()
    vak = (slice(y0, y1), slice(x0, x1))
    nieuw[vak] = ACHTERGROND
    for c in (0, 2, 3):
        nieuw[vak][..., c] = ACHTERGROND[c] + (vul[c][y0:y1, None] - ACHTERGROND[c]) * nl[vak]
    g = np.asarray(Image.fromarray((nl * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s))) / 255. * k
    nieuw[vak][..., 1] = np.clip(g[vak], 0, 1) * 255
    nieuw = np.clip(np.round(nieuw), 0, 255).astype(np.uint8)

    # alleen blokken binnen het vak vervangen
    blokken = np.frombuffer(etcpak.compress_bc7(nieuw.tobytes(), N, N), np.uint8).reshape(NB, NB, 16)
    uit = np.frombuffer(oud[24:], np.uint8).reshape(-1, 16).copy()
    by, bx = slice(y0 // 4, -(-y1 // 4)), slice(x0 // 4, -(-x1 // 4))
    uit[SWIZ[by, bx].ravel()] = blokken[by, bx].reshape(-1, 16)
    tex = oud[:24] + uit.tobytes()
    assert len(tex) == len(oud)
    os.makedirs(os.path.dirname(DOEL), exist_ok=True)
    open(DOEL, 'wb').write(tex)
    print('gloed: blur', s, 'sterkte', k, '->', DOEL)

    if len(sys.argv) > 1:
        def toon(arr):
            arr = arr[680:950, 850:1850]
            vlak = np.full(arr.shape[:2] + (3,), 40.)
            gl = arr[..., 1:2] / 255.; vlak = vlak * (1 - gl * .6) + np.array([255, 200, 80]) * gl * .6
            al = arr[..., 3:4] / 255.; tekst = arr[..., 0:1].repeat(3, 2)
            return (vlak * (1 - al) + tekst * 1.4 * al).clip(0, 255).astype(np.uint8)
        Image.fromarray(np.vstack([toon(a), toon(decode(tex))])).save(sys.argv[1])


if __name__ == '__main__':
    main()
