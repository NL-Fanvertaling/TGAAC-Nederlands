"""Zet de Nederlandse uitroepen (PNG, rode letters met donkerrode rand en ballon) in UI_cmn_eng.arc.
Nodig: pip install pillow numpy etcpak.  Gebruik (vanuit de projectmap): python3 tools/uitroepen.py [voorbeeld.png]

Elke uitroep is een BC7-textuur van 1024x1024 (Tegra block-linear, blokhoogte 16):
  (0,0)-(752,480)    letters: wit met zwarte rand (het spel kleurt ze)
  (0,480)-(752,960)  schaduw: effen wit masker
De ballon is een aparte textuur; die blijft het origineel."""
import io, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import etcpak
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc import read_arc, entry_data, build_arc

UITROEPEN = {                      # textuur: plaatje
    'default': 'protest.png',      # Objection!
    'wait':    'wacht even.png',   # Hold it!
    'gift':    'Pak aan.png',      # Take that!
    'say':     'Moment.png',       # 'Scuse me!
    'here':    'Kijk eens.png',    # Got it!
}
BRON = 'extracted/romfs/nativeNXx64/archive/UI_cmn_eng.arc'
DOEL = 'mod/Nederlands/romfs/nativeNXx64/archive/UI_cmn_eng.arc'
NAAM = 'UI\\1_ig\\12_cutin\\tex\\bigfont_%s_BM_NOMIP_eng'
N, SS, RAND = 1024, 3, 3.5           # textuurmaat, supersampling, randdikte in pixels

y, x = np.mgrid[0:256, 0:256]; X = x * 16
SWIZ = ((y // 128) * 64 * 16 * 512 + (X // 64) * 16 * 512 + ((y % 128) // 8) * 512
        + ((X % 64) // 32) * 256 + ((y % 8) // 2) * 64 + ((X % 32) // 16) * 32 + (y % 2) * 16) // 16

def decode(tex):
    b = np.frombuffer(tex[24:], np.uint8).reshape(-1, 16)[SWIZ].tobytes()
    h = (b'DDS ' + struct.pack('<7I', 124, 0x81007, N, N, len(b), 0, 1) + bytes(44)
         + struct.pack('<8I', 32, 4, 0x30315844, 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
         + struct.pack('<5I', 98, 3, 0, 1, 0))
    return Image.open(io.BytesIO(h + b)).convert('RGBA')

def encode(im, kop):
    b = np.frombuffer(etcpak.compress_bc7(im.tobytes(), N, N), np.uint8).reshape(256, 256, 16)
    out = np.empty((65536, 16), np.uint8); out[SWIZ] = b
    return kop + out.tobytes()

def lagen(pad, midden):
    a = np.asarray(Image.open(pad).convert('RGBA')).astype(np.float32)
    a = a[..., :3] * a[..., 3:] / 255                      # voorvermenigvuldigd: doorzichtig telt als zwart
    rood = np.clip(a[..., 0] - np.maximum(a[..., 1], a[..., 2]), 0, 255)   # ballon (grijs) = 0
    ys, xs = np.where(rood > 24)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    s = min(664 / (x1 - x0), 456 / (y1 - y0)) * SS
    W, H = 752 * SS, 480 * SS
    cx = min(max(midden[0] * SS, (x1 - x0) * s / 2 + 8 * SS), W - (x1 - x0) * s / 2 - 8 * SS)
    cy = min(max(midden[1] * SS, (y1 - y0) * s / 2 + 8 * SS), H - (y1 - y0) * s / 2 - 8 * SS)
    ox, oy = (x0 + x1) / 2 - cx / s, (y0 + y1) / 2 - cy / s
    g = Image.fromarray(rood).transform((W, H), Image.AFFINE, (1 / s, 0, ox, 0, 1 / s, oy), Image.BICUBIC)
    v = np.asarray(g)
    def glad(m, r=2.0):                                    # trapjes van de vergroting gladstrijken
        return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r * SS))) > 127
    vlak = glad(v > 150); alles = glad(v > 24, 1.2) | vlak
    ring = Image.fromarray((vlak * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(RAND * SS / 1.5))
    rand = np.asarray(ring) > 18
    klein = lambda m: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((752, 480), Image.BOX))
    return klein(vlak), klein(rand | vlak), klein(alles | rand)

def textuur(pad, origineel):
    al = np.asarray(origineel)[:480, :752, 3] > 40
    ys, xs = np.where(al)
    vlak, rand, schaduw = lagen(pad, ((np.percentile(xs, .5) + np.percentile(xs, 99.5)) / 2, (ys.min() + ys.max()) / 2))
    o = np.zeros((N, N, 4), np.uint8)
    o[:480, :752, :3] = np.maximum(vlak, 0)[..., None]; o[:480, :752, 3] = rand
    o[480:960, :752, :3] = 255; o[480:960, :752, 3] = schaduw
    return Image.fromarray(o)

def op_ballon(im, ballon):                                 # voorbeeld zoals het spel het ongeveer toont
    o = Image.new('RGBA', (752, 480), (90, 140, 200, 255))
    b = ballon.crop((0, 0, 752, 480)); o.alpha_composite(b)
    for y0, kleur in ((480, (48, 0, 0)), (0, (255, 0, 0))):
        l = np.asarray(im.crop((0, y0, 752, y0 + 480))).copy()
        l[..., :3] = l[..., :3].astype(int) * kleur // 255
        o.alpha_composite(Image.fromarray(l))
    return o

assert len(np.unique(SWIZ)) == 65536

# ---- zelfgemaakte uitroepen: Ja! (Yes!), Stil! (Shut up!) en gotisch Protest! / Wacht even! ----
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
GOTISCH, SCHRIJF = os.path.join(FONTS, 'ManufacturingConsent-Regular.ttf'), os.path.join(FONTS, 'GreatVibes-Regular.ttf')

def dik(m, r, dx=0, dy=0):                              # masker (float 0..1) r pixels dikker en verschoven
    Y, XX = np.mgrid[-int(r) - 1:int(r) + 2, -int(r) - 1:int(r) + 2]
    o = np.zeros_like(m)
    for i, j in zip(*np.where(np.clip(r + .5 - np.hypot(Y, XX), 0, 1) > 0)):
        oy, ox = int(Y[i, j] + dy), int(XX[i, j] + dx); g = min(1, r + .5 - np.hypot(Y[i, j], XX[i, j]))
        o = np.maximum(o, g * np.roll(m, (oy, ox), (0, 1)))
    return o

def tekst(regels, font, w, h, schuin, stijg, vak, rek=1):      # regels: (tekst, grootte, x, y); past het geheel in vak
    k = 3; im = Image.new('L', (w * k * 2, h * k * 2)); d = ImageDraw.Draw(im)
    for s, g, tx, ty in regels: d.text((300 + tx * k, 300 + ty * k), s, font=ImageFont.truetype(font, g * k), fill=255)
    im = im.resize((im.width, round(im.height * rek)), Image.BICUBIC)          # letters hoger maken
    im = im.transform(im.size, Image.AFFINE, (1, schuin, -schuin * 600, 0, 1, 0), Image.BICUBIC)
    im = im.transform(im.size, Image.AFFINE, (1, 0, 0, stijg, 1, -stijg * 900), Image.BICUBIC)
    im = im.crop(im.point(lambda v: 255 * (v > 60)).getbbox()); x0, y0, x1, y1 = vak
    s = min((x1 - x0) / im.width, (y1 - y0) / im.height); im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    o = Image.new('L', (w, h)); o.paste(im, (round((x0 + x1 - im.width) / 2), round((y0 + y1 - im.height) / 2)))
    return np.asarray(o) / 255.

def metaal(h, w):                                       # grijs metaal met korrel en lichte vegen
    r = np.random.default_rng(7); Y, XX = np.mgrid[0:h, 0:w]
    v = sum(np.exp(-(((XX - cx) * .8 + (Y - cy) * .6) / 26)**2 - (((Y - cy) * .8 - (XX - cx) * .6) / 70)**2)
            for cx, cy in zip(r.uniform(0, w, 16), r.uniform(0, h, 16)))
    return np.clip(176 + r.normal(0, 13, (h, w)) + 44 * np.clip(v, 0, 1), 130, 240)

def plak(o, y, x, rgb, alfa):
    h, w = alfa.shape; o[y:y + h, x:x + w, :3] = np.asarray(rgb)[..., None] if np.ndim(rgb) else rgb
    o[y:y + h, x:x + w, 3] = np.round(alfa * 255)

def gotisch_protest(_):
    m = tekst([('Protest!', 200, 0, 0)], GOTISCH, 1024, 326, .13, -.04, (118, 16, 880, 311), 1.5)
    o = np.zeros((N, N, 4), np.uint8)
    plak(o, 0, 0, metaal(326, 1024), m); plak(o, 327, 0, 255, dik(m, 4)); plak(o, 654, 0, 255, dik(m, 11, 4, 4))
    return Image.fromarray(o)

def gotisch_wacht(_):
    m = tekst([('Wacht', 200, 0, 0), ('even!', 200, 105, 128)], GOTISCH, 592, 480, .05, -.03, (43, 47, 562, 427), 1.22)
    o = np.zeros((N, N, 4), np.uint8)
    plak(o, 0, 0, metaal(480, 592), m)
    s = np.zeros((480, 608)); s[:, :592] = m; plak(o, 480, 0, 255, dik(s, 6.5, 6, 6))
    plak(o, 0, 592, 255, np.rot90(np.roll(dik(m, 4), (-37, -8), (0, 1))[:432], -1))     # dit masker ligt een kwartslag gedraaid
    return Image.fromarray(o)

def stil(_):
    m = tekst([('Stil!', 260, 0, 0)], SCHRIJF, 752, 480, 0, -.12, (70, 60, 682, 422))
    vet = dik(m, 2.5); o = np.zeros((N, N, 4), np.uint8)
    plak(o, 0, 0, vet * 255, dik(vet, 5)); plak(o, 480, 0, 255, dik(vet, 5, 5, 8))
    return Image.fromarray(o)

def kromme(*d):                                         # gesloten vorm uit Bezier-stukken
    p = [d[0]]; u = np.linspace(0, 1, 40)[1:, None]
    for i in range(1, len(d), 3):
        a, b, c, e = map(np.array, (p[-1], *d[i:i + 3]))
        p += [tuple(q) for q in (1 - u)**3 * a + 3 * (1 - u)**2 * u * b + 3 * (1 - u) * u * u * c + u**3 * e]
    return p

def ja(origineel):
    J = kromme((70, 92), (120, 40), (235, 74), (322, 34), (296, 118), (306, 210), (286, 300), (264, 402), (170, 462), (92, 436),
               (40, 418), (28, 360), (58, 312), (74, 352), (118, 372), (148, 344), (186, 306), (178, 220), (186, 142),
               (146, 128), (112, 136), (86, 160), (66, 138), (60, 112), (70, 92))
    A = kromme((452, 178), (384, 150), (292, 214), (286, 312), (284, 388), (340, 418), (386, 392), (406, 380), (420, 362), (430, 344),
               (430, 376), (444, 404), (474, 402), (502, 400), (526, 376), (538, 344), (514, 344), (506, 326), (508, 298),
               (510, 256), (522, 214), (540, 172), (512, 188), (480, 190), (452, 178))
    G = kromme((432, 226), (392, 224), (358, 268), (354, 314), (354, 344), (376, 346), (392, 324), (414, 294), (428, 262), (432, 226))
    a = np.asarray(origineel)[:480, :752]; wit = ((a[..., 0] > 127) & (a[..., 3] > 127)); k = 4
    def vorm(p, gat=None):
        im = Image.new('L', (752 * k, 480 * k)); d = ImageDraw.Draw(im); d.polygon([(x * k, y * k) for x, y in p], fill=255)
        if gat: d.polygon([(x * k, y * k) for x, y in gat], fill=0)
        return np.asarray(im.resize((752, 480), Image.BOX)) / 255.
    z = np.where(wit[300], np.arange(752), 0).max()      # het uitroepteken van Yes! hergebruiken: alles wat eraan vastzit
    uit = np.zeros((480, 752), bool); start = [(int(y), int(x)) for y, x in zip(*np.where(wit)) if x > 600]; st = list(start)
    while st:
        y_, x_ = st.pop()
        if 0 <= y_ < 480 and 0 <= x_ < 752 and wit[y_, x_] and not uit[y_, x_]:
            uit[y_, x_] = True; st += [(y_ + 1, x_), (y_ - 1, x_), (y_, x_ + 1), (y_, x_ - 1)]
    roep = np.where(uit, a[..., 0] / 255., 0)
    vlak = np.zeros((480, 752)); alfa = vlak.copy()
    for l in (vorm(J), vorm(A, G), roep):
        r = dik(l, 4); vlak = np.maximum(vlak * (1 - r), l); alfa = np.maximum(alfa, r)
    sch = alfa.copy()
    for i in range(1, 13): sch = np.maximum(sch, np.roll(alfa, (i, i), (0, 1)))
    o = np.zeros((N, N, 4), np.uint8); plak(o, 0, 0, vlak * 255, alfa); plak(o, 480, 0, 255, sch)
    return Image.fromarray(o)

EIGEN = {'hay': ja, 'shutup': stil, 'uk_default': gotisch_protest, 'uk_wait': gotisch_wacht}

if __name__ == '__main__':
    data, _, entries = read_arc(BRON)
    tex = {e['name']: entry_data(data, e) for e in entries if '12_cutin\\tex' in e['name']}
    ballon = decode(tex[NAAM % 'hukidasi'])
    nieuw, kaart = {}, Image.new('RGBA', (752 * 2, 480 * len(UITROEPEN)))
    for i, (t, png) in enumerate(UITROEPEN.items()):
        oud = tex[NAAM % t]
        nieuw[NAAM % t] = encode(textuur(png, decode(oud)), oud[:24])
        assert len(nieuw[NAAM % t]) == len(oud)
        kaart.paste(op_ballon(decode(oud), ballon), (0, i * 480))
        kaart.paste(op_ballon(decode(nieuw[NAAM % t]), ballon), (752, i * 480))
    los = Image.new('RGBA', (1024 * 2, 1024 * len(EIGEN)), (90, 140, 200, 255))
    for i, (t, maak) in enumerate(EIGEN.items()):
        oud = tex[NAAM % t]; nieuw[NAAM % t] = encode(maak(decode(oud)), oud[:24]); assert len(nieuw[NAAM % t]) == len(oud)
        los.alpha_composite(decode(oud), (0, i * 1024)); los.alpha_composite(decode(nieuw[NAAM % t]), (1024, i * 1024))
    extra = 'mod/texturen/archive/UI_cmn_eng.arc'            # bv. het vonnis van tools/vonnis.py
    if os.path.isdir(extra):
        for f in sorted(os.listdir(extra)):
            if not f.startswith('.'):
                nieuw[f.replace('#', '\\')] = open(os.path.join(extra, f), 'rb').read()
    os.makedirs(os.path.dirname(DOEL), exist_ok=True)
    open(DOEL, 'wb').write(build_arc(BRON, nieuw))
    if len(sys.argv) > 1: kaart.save(sys.argv[1]); los.resize((1024, 512 * len(EIGEN))).save(sys.argv[1].replace('.png', '_eigen.png'))
    print(len(nieuw), 'uitroepen geschreven naar', DOEL)
