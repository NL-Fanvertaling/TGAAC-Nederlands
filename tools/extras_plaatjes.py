"""Vertaal de Engelse tekst in de plaatjes van de extra's (archive/special_cmn_eng.arc).
Nodig: pip install pillow numpy etcpak opencv-python-headless.
Gebruik (vanuit de projectmap): python3 tools/extras_plaatjes.py [voorbeeldmap]
Schrijft de texturen naar mod/texturen/<arc>/; tools/build.py neemt ze mee bij het bouwen van 'extras'.

Opslag van deze texturen (BC7, Tegra block-linear, blokhoogte 16):
  A = helderheid (Y), R = Cr, B = Cb, G = dekking.
Werkwijze per tekst: lettergrootte en positie afleiden uit de Engelse tekst (zelfde lettertype nagetekend),
Engelse tekst weghalen (doorzichtig maken of de achtergrond 'inpainten'), rand/schaduw van het origineel
nameten en de Nederlandse tekst in die stijl tekenen. Alleen 4x4-blokken rond de tekst worden vervangen."""
import io, os, struct, sys
import numpy as np
import cv2
import etcpak
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc import read_arc, entry_data

ARC = 'archive/special_cmn_eng.arc'
BRON = os.path.join('extracted/romfs/nativeNXx64', ARC)
DOELMAP = os.path.join('mod/texturen', ARC)
SERAVEK = '/System/Library/Fonts/Supplemental/Seravek.ttc'
if not os.path.exists(SERAVEK):
    SERAVEK = '/System/Library/Fonts/Seravek.ttc'
VET, MEDIUM, NORMAAL = 9, 3, 0           # indexen in Seravek.ttc
K = 4                                     # supersampling
MIN_SMAL = 0.80                           # hoeveel letters maximaal smaller mogen voor ze kleiner worden

MENU = 'UI\\4_menu\\43_extra\\tex\\extra00_BM_NOMIP_HQ_eng'
# (Engels, Nederlands, vak y0, y1, x0, x1): het vak is het stuk van de atlas dat het spel voor dit label toont
LABELS = [
    ('Accolades', 'Onderscheidingen', 0, 72, 645, 912),
    ('Gallery', 'Galerij', 72, 145, 645, 912),
    ('Tailor', 'Kleermaker', 218, 290, 645, 912),
    ('Credits', 'Aftiteling', 363, 436, 645, 912),
    ('Portraits', 'Portretten', 370, 445, 120, 388),
    ('Moving Pictures', 'Bewegende beelden', 445, 517, 2, 388),
    ('Instrumentals', 'Muziek', 880, 950, 709, 1023),
    ('Voice Recitals', 'Stemfragmenten', 950, 1024, 709, 1023),
]
EPISODES = [
    ('In the Defendants\' Antechamber', 'In de wachtkamer voor verdachten'),
    ('In a First-Class Cabin', 'In een eersteklashut'),
    ('At the British Supreme Court', 'Bij het Britse Hooggerechtshof'),
    ('In Sholmes\'s Suite', 'In de suite van Sholmes'),
    ('At Naruhodo\'s Legal Consultancy', 'Bij Juridisch Adviesbureau Naruhodo'),
    ('In Mr Natsume\'s Room', 'In de kamer van meneer Natsume'),
    ('On Briar Road', 'Op Briar Road'),
    ('In the Bailey', 'In de Bailey'),
]
KAARTEN = [
    ('08_08', 'Unlocked upon completion of GAA: Adventures', 'Ontgrendeld na het uitspelen van GAA: Adventures'),
    ('08_09', 'Unlocked upon completion of GAA2: Resolve', 'Ontgrendeld na het uitspelen van GAA2: Resolve'),
]


# ---------- textuur ----------
def maten(tex):
    v = struct.unpack('<I', tex[8:12])[0]
    return (v >> 6) & 0x1fff, v >> 19


def swiz(W, H, bh=16):
    bw, bhh = W // 4, H // 4
    y, x = np.mgrid[0:bhh, 0:bw]; X = x * 16; g = bw * 16 // 64
    s = ((y // (8 * bh)) * g * bh * 512 + (X // 64) * bh * 512 + ((y % (8 * bh)) // 8) * 512
         + ((X % 64) // 32) * 256 + ((y % 8) // 2) * 64 + ((X % 32) // 16) * 32 + (y % 2) * 16) // 16
    assert len(np.unique(s)) == bw * bhh
    return s


def decodeer(tex):
    W, H = maten(tex)
    b = np.frombuffer(tex[24:24 + W * H], np.uint8).reshape(-1, 16)[swiz(W, H)].tobytes()
    h = (b'DDS ' + struct.pack('<7I', 124, 0x81007, H, W, len(b), 0, 1) + bytes(44)
         + struct.pack('<8I', 32, 4, 0x30315844, 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
         + struct.pack('<5I', 98, 3, 0, 1, 0))
    return np.asarray(Image.open(io.BytesIO(h + b)).convert('RGBA')).astype(float)


def naar_rgb(a):
    Y, cr, cb = a[..., 3], a[..., 0] - 128, a[..., 2] - 128
    rgb = np.dstack([Y + 1.402 * cr, Y - 0.344136 * cb - 0.714136 * cr, Y + 1.772 * cb])
    return np.clip(rgb, 0, 255), a[..., 1] / 255.


def van_rgb(rgb, dekking):
    R, G, B = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    Y = 0.299 * R + 0.587 * G + 0.114 * B
    cb = 128 - 0.168736 * R - 0.331264 * G + 0.5 * B
    cr = 128 + 0.5 * R - 0.418688 * G - 0.081312 * B
    return np.clip(np.round(np.dstack([cr, dekking * 255, cb, Y])), 0, 255).astype(np.uint8)


def codeer(oud, nieuw, vakken):
    """Vervang alleen de 4x4-blokken die in een van de vakken (y0, y1, x0, x1) vallen."""
    W, H = maten(oud)
    blokken = np.frombuffer(etcpak.compress_bc7(nieuw.tobytes(), W, H), np.uint8).reshape(H // 4, W // 4, 16)
    uit = np.frombuffer(oud[24:24 + W * H], np.uint8).reshape(-1, 16).copy()
    S = swiz(W, H)
    for y0, y1, x0, x1 in vakken:
        by, bx = slice(max(0, y0) // 4, -(-min(H, y1) // 4)), slice(max(0, x0) // 4, -(-min(W, x1) // 4))
        uit[S[by, bx].ravel()] = blokken[by, bx].reshape(-1, 16)
    tex = oud[:24] + uit.tobytes() + oud[24 + W * H:]
    assert len(tex) == len(oud)
    return tex


# ---------- tekst ----------
def teken(tekst, stijl, grootte, smal=1.0):
    """Dekkingsmasker (op K-voudige resolutie) + inktvak t.o.v. de oorsprong, in pixels op 1x."""
    f = ImageFont.truetype(SERAVEK, int(round(grootte * K)), index=stijl)
    l, t, r, b = f.getbbox(tekst)
    pad = 12 * K
    im = Image.new('L', (r - l + 2 * pad, b - t + 2 * pad))
    ImageDraw.Draw(im).text((pad - l, pad - t), tekst, font=f, fill=255)
    if smal != 1.0:
        im = im.resize((int(round(im.width * smal)), im.height), Image.LANCZOS)
    # de inkt begint in het masker op (pad*smal, pad) (K-resolutie)
    return np.asarray(im) / 255., (pad * smal / K, pad / K)


def breedte(tekst, stijl, grootte, smal=1.0):
    f = ImageFont.truetype(SERAVEK, int(round(grootte * K)), index=stijl)
    l, _, r, _ = f.getbbox(tekst)
    return (r - l) / K * smal


def plaats(masker_k, links, boven, vorm):
    """Zet een K-masker met linkerbovenhoek (1x, mag fractioneel) in een 1x-beeld van vorm."""
    H, W = vorm
    h, w = masker_k.shape
    # verschuif op K-resolutie, dan verkleinen
    ox, oy = int(round(links * K)), int(round(boven * K))
    groot = np.zeros((H * K, W * K))
    ys, xs = slice(max(0, oy), min(H * K, oy + h)), slice(max(0, ox), min(W * K, ox + w))
    groot[ys, xs] = masker_k[ys.start - oy:ys.stop - oy, xs.start - ox:xs.stop - ox]
    return groot.reshape(H, K, W, K).mean((1, 3))


def rand(masker_k, r, zacht):
    """Rand van r pixels (1x) rond het K-masker, met zachte kant."""
    if r <= 0:
        return masker_k
    rk = int(round(r * K))
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rk + 1, 2 * rk + 1))
    m = cv2.dilate(masker_k.astype(np.float32), ker)
    if zacht > 0:
        m = cv2.GaussianBlur(m, (0, 0), zacht * K)
    return m


def inktregel(m):
    """Inktvak van de tekstregel: de dichtste strook rijen, zonder losse pixels erboven/eronder/ernaast."""
    rij = m.sum(1).astype(float)
    glad = np.convolve(rij, np.ones(9) / 9, 'same')
    piek = int(glad.argmax()); drempel = glad[piek] * 0.08
    y0 = piek
    while y0 > 0 and glad[y0 - 1] > drempel:
        y0 -= 1
    y1 = piek
    while y1 < len(rij) - 1 and glad[y1 + 1] > drempel:
        y1 += 1
    band = np.zeros_like(m); band[max(0, y0 - 2):y1 + 3] = m[max(0, y0 - 2):y1 + 3]
    kol = np.where(band.sum(0) > 0)[0]
    # kolommen in groepen; groepen verder dan 60 px van de hoofdgroep vallen af
    grenzen = np.split(kol, np.where(np.diff(kol) > 60)[0] + 1)
    hoofd = max(grenzen, key=lambda g: band[:, g].sum())
    keep = np.zeros_like(m); keep[:, hoofd.min():hoofd.max() + 1] = band[:, hoofd.min():hoofd.max() + 1]
    return inktvak(keep)


def inktvak(m):
    ys, xs = np.where(m)
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1


def opmaak(en, nl, stijl, inkt, max_breedte, uitlijning, min_smal=MIN_SMAL, vast=None):
    """Bepaal lettergrootte uit de Engelse inktbreedte; geef (grootte, smal, links, boven) voor NL.
    inkt: (y0, y1, x0, x1) van de Engelse vulling."""
    y0, y1, x0, x1 = inkt
    g = vast or 40.0
    for _ in range(0 if vast else 3):
        g *= (x1 - x0) / breedte(en, stijl, g)
    fe = ImageFont.truetype(SERAVEK, int(round(g * K)), index=stijl)
    basis = y0 - fe.getbbox(en)[1] / K            # pen-y zodat de Engelse inkt-bovenkant op y0 valt
    smal, gn = 1.0, g
    if breedte(nl, stijl, gn) > max_breedte:
        smal = max(min_smal, max_breedte / breedte(nl, stijl, gn))
        while breedte(nl, stijl, gn, smal) > max_breedte:
            gn *= 0.98
    fn = ImageFont.truetype(SERAVEK, int(round(gn * K)), index=stijl)
    b = breedte(nl, stijl, gn, smal)
    if uitlijning == 'midden':
        links = (x0 + x1) / 2 - b / 2
    else:
        links = x0
    # bij kleinere letters de tekst verticaal op dezelfde middenlijn houden
    hoog_en = (fe.getbbox('Hx')[3] + fe.getbbox('Hx')[1]) / 2 / K
    hoog_nl = (fn.getbbox('Hx')[3] + fn.getbbox('Hx')[1]) / 2 / K
    boven = basis + hoog_en - hoog_nl + fn.getbbox(nl)[1] / K
    return g, gn, smal, links, boven


# ---------- stijl nameten ----------
def mediaan(rgb, sel):
    return np.median(rgb[sel], 0) if sel.sum() > 20 else None


def lagen(vul_k, pos, vorm, r, zacht, schaduw):
    """Masker voor vulling, rand en (verschoven) schaduw op 1x."""
    links, boven = pos
    vul = plaats(vul_k, links, boven, vorm)
    rk = rand(vul_k, r, zacht)
    rnd = plaats(rk, links, boven, vorm)
    if schaduw:
        dx, dy, *z = schaduw
        bron = rk if not z else cv2.GaussianBlur(rand(vul_k, r, 0), (0, 0), z[0] * K)
        sch = plaats(bron, links + dx, boven + dy, vorm)
    else:
        sch = np.zeros(vorm)
    return vul, rnd, sch


def samenstellen(rgb, dek, vul, rnd, sch, kleuren, dekking_rand=1.0):
    cv, cr, cs = kleuren
    uit, d = rgb.copy(), dek.copy()
    for m, c in ((sch, cs), (rnd * dekking_rand, cr), (vul, cv)):
        if c is None:
            continue
        m = m[..., None]
        nieuw_d = d[..., None] + m * (1 - d[..., None])
        uit = np.where(nieuw_d > 1e-6, (uit * d[..., None] * (1 - m) + c * m) / np.maximum(nieuw_d, 1e-6), uit)
        d = nieuw_d[..., 0]
    return uit, d


def pas_stijl(rgb, dek, achter_rgb, achter_dek, vul_k, pos, gebied, opties, met_dekking):
    """Probeer randdikte/zachtheid/schaduw; kies wat het origineel het best benadert."""
    y0, y1, x0, x1 = gebied
    vorm = rgb.shape[:2]
    beste = None
    for r, zacht, schaduw in opties:
        vul, rnd, sch = lagen(vul_k, pos, vorm, r, zacht, schaduw)
        cv = mediaan(rgb, vul > .97)
        cr = mediaan(rgb, (rnd > .97) & (vul < .03) & (sch < .03 if schaduw else True))
        cs = mediaan(rgb, (sch > .97) & (rnd < .03)) if schaduw else None
        for k in ((1.0,) if met_dekking else (.5, .7, .85, 1.0)):
            uit, d = samenstellen(achter_rgb, achter_dek, vul, rnd, sch, (cv, cr, cs), k)
            if met_dekking:
                fout = abs(d - dek)[y0:y1, x0:x1].mean() * 255 + abs(uit - rgb)[y0:y1, x0:x1][dek[y0:y1, x0:x1] > .9].mean()
            else:
                fout = abs(uit - rgb)[y0:y1, x0:x1].mean()
            if beste is None or fout < beste[0]:
                beste = (fout, r, zacht, schaduw, (cv, cr, cs), k)
    return beste


def vergroot(vak, n, vorm):
    y0, y1, x0, x1 = vak
    return max(0, y0 - n), min(vorm[0], y1 + n), max(0, x0 - n), min(vorm[1], x1 + n)


# ---------- de drie soorten plaatjes ----------
def menu(oud, voorbeeld):
    """Labels: kastanjebruine vulling, crèmekleurige rand, zachte olijfkleurige schaduw, rest doorzichtig.
    Kleuren worden over alle labels samen gemeten, rand en schaduw samen afgesteld op de dekking."""
    a = decodeer(oud); rgb, dek = naar_rgb(a); vorm = dek.shape; Y = a[..., 3]
    alle = np.zeros(vorm, bool)
    for *_, y0, y1, x0, x1 in LABELS:
        alle[y0:y1, x0:x1] = True
    kleuren = (np.median(rgb[alle & (dek > .95) & (Y < 80)], 0),
               np.median(rgb[alle & (dek > .95) & (Y > 170)], 0),
               np.median(rgb[alle & (dek > .1) & (dek < .7) & (rgb[..., 1] > rgb[..., 0])], 0))
    labels = []
    for en, nl, y0, y1, x0, x1 in LABELS:
        sub = (slice(y0, y1), slice(x0, x1))
        vul_en = np.zeros(vorm, bool); vul_en[sub] = (dek[sub] > .8) & (Y[sub] < 110)
        inkt = inktvak(vul_en)
        achter_rgb, achter_dek = rgb.copy(), dek.copy()
        achter_rgb[sub] = np.median(rgb[sub][dek[sub] < .02], 0); achter_dek[sub] = 0
        g, _, _, links_en, boven_en = opmaak(en, en, MEDIUM, inkt, 9999, 'links')
        mk, (px, py) = teken(en, MEDIUM, g)
        labels.append((en, nl, (y0, y1, x0, x1), sub, inkt, achter_rgb, achter_dek, mk, (links_en - px, boven_en - py)))
    beste = None
    for r in (1.5, 2, 2.5):
        for dx in (-4, -3, -2, -1, 0, 1):
            for dy in (1, 2, 3, 4):
                for z in (1, 1.5, 2, 3):
                    fout = 0
                    for en, nl, vak, sub, inkt, ar, ad, mk, pos in labels[:4]:
                        vul, rnd, sch = lagen(mk, pos, vorm, r, 0.3, (dx, dy, z))
                        _, d = samenstellen(ar, ad, vul, rnd, sch, kleuren)
                        fout += abs(d - dek)[sub].mean()
                    if beste is None or fout < beste[0]:
                        beste = (fout, r, (dx, dy, z))
    _, r, schaduw = beste
    print(f'  rand {r}, schaduw {schaduw}, kleuren {[tuple(c.round()) for c in kleuren]}')
    uit_rgb, uit_dek, vakken = rgb.copy(), dek.copy(), []
    for en, nl, vak, sub, inkt, ar, ad, _, _ in labels:
        y0, y1, x0, x1 = vak
        marge = r + abs(schaduw[0]) + schaduw[2] + 2
        _, gn, smal, links, boven = opmaak(en, nl, MEDIUM, inkt, (x1 - x0) - 2 * marge, 'midden', 0.76)
        links = min(max(links, x0 + marge), x1 - marge - breedte(nl, MEDIUM, gn, smal))
        mk, (px, py) = teken(nl, MEDIUM, gn, smal)
        vul, rnd, sch = lagen(mk, (links - px, boven - py), vorm, r, 0.3, schaduw)
        n_rgb, n_dek = samenstellen(ar, ad, vul, rnd, sch, kleuren)
        uit_rgb[sub], uit_dek[sub] = n_rgb[sub], n_dek[sub]
        vakken.append(vak)
        print(f'  {en} -> {nl}: grootte {gn:.1f}, smal {smal:.2f}')
    if voorbeeld:
        toon(rgb, dek, uit_rgb, uit_dek, (0, 1024, 0, 1024), voorbeeld)
    return codeer(oud, van_rgb(uit_rgb, uit_dek), vakken)


def inpaint(rgb, weg, straal=6):
    img = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
    return cv2.inpaint(img, weg.astype(np.uint8), straal, cv2.INPAINT_TELEA).astype(float)


def ondoorzichtig(oud, en, nl, stijl, gebied, is_vul, uitlijning, max_rechts, opties, voorbeeld, vast=None, rek=None):
    """Tekst op een plaat (dekking overal 1): Engelse letters herkennen aan hun kleur, wegpoetsen
    (inpainten), de rand eromheen nameten en de Nederlandse tekst in die stijl tekenen.
    vast: lettergrootte (anders afgeleid uit de breedte van de Engelse regel). Geeft (textuur, grootte)."""
    a = decodeer(oud); rgb, dek = naar_rgb(a); vorm = dek.shape
    y0, y1, x0, x1 = gebied
    sub = (slice(y0, y1), slice(x0, x1))
    vul_en = np.zeros(vorm, bool); vul_en[sub] = is_vul(a[sub], rgb[sub])
    inkt = inktregel(vul_en)
    F = np.zeros(vorm, bool)
    iy0, iy1, ix0, ix1 = vergroot(inkt, 2, vorm)
    F[iy0:iy1, ix0:ix1] = vul_en[iy0:iy1, ix0:ix1]
    # herkende letters als K-masker van een uitsnede
    cy0, cy1, cx0, cx1 = vergroot(inkt, 14, vorm)
    Fk = np.kron(F[cy0:cy1, cx0:cx1].astype(float), np.ones((K, K)))
    rmax = max(o[0] for o in opties)
    weg = plaats(rand(Fk, rmax + 3, 0), cx0, cy0, vorm) > .02
    achter = inpaint(rgb, weg)
    best = pas_stijl(rgb, dek, achter, dek, Fk, (cx0, cy0), vergroot(inkt, 8, vorm), opties, False)
    _, r, zacht, schaduw, kleuren, kd = best
    if uitlijning == 'midden':
        mb = 2 * min((inkt[2] + inkt[3]) / 2 - x0, max_rechts - (inkt[2] + inkt[3]) / 2)
        if rek:                                   # niet veel breder dan de Engelse regel
            mb = min(mb, (inkt[3] - inkt[2]) * rek)
    else:
        mb = max_rechts - inkt[2]
    g, gn, smal, links, boven = opmaak(en, nl, stijl, inkt, mb, uitlijning, vast=vast)
    mk, (px, py) = teken(nl, stijl, gn, smal)
    vul, rnd, sch = lagen(mk, (links - px, boven - py), vorm, r, zacht, schaduw)
    uit_rgb, _ = samenstellen(achter, dek, vul, rnd, sch, kleuren, kd)
    print(f'  -> {nl}: grootte {gn:.1f}, smal {smal:.2f}, rand {r}/{zacht}, dekking rand {kd}, '
          f'kleuren {[tuple(np.round(c)) for c in kleuren if c is not None]}')
    vak = vergroot(inktvak(weg | (rnd > .01)), 6, vorm)
    if voorbeeld:
        toon(rgb, dek, uit_rgb, dek, vergroot(vak, 20, vorm), voorbeeld)
    return codeer(oud, van_rgb(uit_rgb, dek), [vak]), g


def toon(rgb, dek, n_rgb, n_dek, vak, pad):
    y0, y1, x0, x1 = vak
    def plat(c, d):
        c, d = c[y0:y1, x0:x1], d[y0:y1, x0:x1, None]
        return (c * d + 60 * (1 - d)).astype(np.uint8)
    Image.fromarray(np.vstack([plat(rgb, dek), plat(n_rgb, n_dek)])).save(pad)


def main():
    voorbeeld = sys.argv[1] if len(sys.argv) > 1 else None
    if voorbeeld:
        os.makedirs(voorbeeld, exist_ok=True)
    data, _, ents = read_arc(BRON)
    per_naam = {e['name']: e for e in ents}

    def schrijf(naam, tex):
        doel = os.path.join(DOELMAP, naam.replace('\\', '#'))
        os.makedirs(os.path.dirname(doel), exist_ok=True)
        open(doel, 'wb').write(tex)

    print(MENU)
    schrijf(MENU, menu(entry_data(data, per_naam[MENU]), voorbeeld and os.path.join(voorbeeld, 'menu.png')))

    licht = lambda a, c: (a[..., 3] > 185) & (abs(a[..., 0] - 128) < 14) & (abs(a[..., 2] - 128) < 18)
    opties_mag = [(r, z, None) for r in (1.5, 2, 2.5, 3, 4) for z in (0.5, 1, 1.5, 2)]
    for i, (en, nl) in enumerate(EPISODES, 1):
        naam = f'UI\\4_menu\\43_extra\\tex\\aoc{i:02d}_magazine_BM_NOMIP_HQ_eng'
        print(naam)
        tex, g = ondoorzichtig(entry_data(data, per_naam[naam]), f'Episode {i} : {en}', f'Aflevering {i}: {nl}',
                               MEDIUM, (398, 440, 40, 990), licht, 'links', 918, opties_mag,
                               voorbeeld and os.path.join(voorbeeld, f'aoc{i:02d}.png'), vast=g if i > 1 else None)
        schrijf(naam, tex)

    donker = lambda a, c: (a[..., 3] < 90) & (a[..., 0] > 135)
    opties_kaart = [(r, z, None) for r in (2, 3, 4, 5, 6) for z in (1, 2, 3)]
    for nr, en, nl in KAARTEN:
        naam = f'UI\\4_menu\\43_extra\\tex\\art_gallery\\art_picture{nr}_BM_NOMIP_HQ_eng'
        print(naam)
        tex, _ = ondoorzichtig(entry_data(data, per_naam[naam]), en, nl, MEDIUM, (470, 610, 60, 1990), donker,
                            'midden', 1930, opties_kaart, voorbeeld and os.path.join(voorbeeld, f'kaart{nr}.png'), rek=1.04)
        schrijf(naam, tex)


if __name__ == '__main__':
    main()
