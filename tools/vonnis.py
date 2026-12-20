"""Vertaal het vonnis in beeld: 'Not Guilty' -> 'Niet schuldig', 'Guilty' -> 'Schuldig'.
Nodig: pip install pillow numpy etcpak opencv-python-headless.
Gebruik (vanuit de projectmap): python3 tools/vonnis.py [voorbeeld.png]

Texturen judge_BM_NOMIP_eng (Japanse rechtbank) en judge_uk_BM_NOMIP_eng (Britse rechtbank, gotisch), 2048x1024
RGBA-BC7, staan identiek in UI_cmn_eng.arc, GO/UI_title_eng.arc en BB/UI_title_eng.arc.
Het layoutbestand (judge_eng / judge_uk_eng) knipt er sprites uit (x0, y0, x1, y1):
  'Not' (0,0)-(596,304|324), 'Guilty' (0,306|324)-(1040|778,660)  -> samen 'Not Guilty' op een regel
  zes losse letters G u i l t y in vakken van ~248 breed op y 659-1023, die een voor een verschijnen.
De layout blijft ongewijzigd. 'Schuldig' (8 letters) wordt over de 6 lettersprites verdeeld in stukjes
die ongeveer even breed zijn als de Engelse letter op die plek, gecentreerd op die letter: zo blijft de
spatiëring op het scherm gelijk, wat de schaal van het spel ook is.

Schrijft de texturen naar mod/texturen/<arc>/ (uitroepen.py neemt ze mee in UI_cmn_eng.arc) en bouwt
GO/UI_title_eng.arc en BB/UI_title_eng.arc direct in mod/Nederlands/."""
import itertools, os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc import read_arc, entry_data, build_arc
from extras_plaatjes import decodeer, maten, swiz
import etcpak

HIER = os.path.dirname(os.path.abspath(__file__))
BRON = 'extracted/romfs/nativeNXx64/archive'
DOEL = 'mod/Nederlands/romfs/nativeNXx64/archive'
ARCS = ['UI_cmn_eng.arc', 'GO/UI_title_eng.arc', 'BB/UI_title_eng.arc']
GEORGIA = '/System/Library/Fonts/Supplemental/Georgia Bold.ttf'
GOTISCH = os.path.join(HIER, 'fonts', 'ManufacturingConsent-Regular.ttf')
K = 4
LETTERS = [(0, 659, 290, 1023), (291, 659, 538, 1023), (540, 659, 787, 1023), (788, 659, 1035, 1023),
           (1038, 659, 1285, 1023), (1286, 659, 1533, 1023)]
SOORTEN = {   # textuur: lettertype, layoutbestand, rects [G u i l t y Not Guilty], x-posities, startposities
    'judge_BM_NOMIP_eng': (GEORGIA, 'judge_eng', LETTERS + [(0, 0, 596, 304), (0, 306, 1040, 660)],
                           [-405, -210, -61, 50, 157, 312, -314, 478], [-867, -447, -127, 115, 341, 673, -511, 694]),
    'judge_uk_BM_NOMIP_eng': (GOTISCH, 'judge_uk_eng', LETTERS + [(0, 0, 596, 324), (0, 324, 778, 660)],
                              [-400, -211, -86, -5, 89, 203, -247, 322], [-867, -447, -149, 63, 282, 575, -397, 472]),
}
NIET, SCHULDIG, VONNIS = 'Niet', 'schuldig', 'Schuldig'
STUKKEN = ['S', 'c', 'h', 'u', 'ld', 'ig']          # 8 letters over de 6 lettersprites


def masker(tekst, font, grootte, smal=1.0):
    """K-masker van de tekst en het inktvak op 1x (l, t, r, b) t.o.v. de pen (basislijn-links)."""
    f = ImageFont.truetype(font, int(round(grootte * K)))
    l, t, r, b = f.getbbox(tekst, anchor='ls')
    pad = 30 * K                                   # ruimte voor de randen
    im = Image.new('L', (r - l + 2 * pad, b - t + 2 * pad))
    ImageDraw.Draw(im).text((pad - l, pad - t), tekst, font=f, fill=255, anchor='ls')
    m = np.asarray(im, np.float32) / 255.
    if smal != 1.0:
        m = cv2.resize(m, (max(1, int(round(m.shape[1] * smal))), m.shape[0]), interpolation=cv2.INTER_AREA)
    # pen-oorsprong in het K-masker: x = (pad - l)*smal, y = pad - t
    return m, ((pad - l) * smal / K, (pad - t) / K), (l * smal / K, t / K, r * smal / K, b / K)


def inkt(tekst, font, grootte, smal=1.0):
    f = ImageFont.truetype(font, int(round(grootte * K)))
    l, t, r, b = f.getbbox(tekst, anchor='ls')
    return l * smal / K, t / K, r * smal / K, b / K


def grootte_voor(tekst, font, hoogte):
    """Lettergrootte waarbij de inkt van tekst (boven de basislijn) 'hoogte' pixels hoog is."""
    g = 100.
    for _ in range(3):
        l, t, r, b = inkt(tekst, font, g)
        g *= hoogte / (min(b, 0) - t)
    return g


def dik(mk, r):
    if r <= 0:
        return mk
    rk = int(round(r * K))
    return cv2.dilate(mk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rk + 1, 2 * rk + 1)))


class Stijl:
    """Vulling, volle rand (r1) en halfdoorzichtige buitenrand (r2), gemeten in een stuk van de textuur."""
    def __init__(self, a, vak, licht):
        x0, y0, x1, y1 = vak
        s = a[y0:y1, x0:x1]
        al = s[..., 3] / 255.
        hel = s[..., :3].mean(-1)
        vul = (al > .97) & ((hel > 200) if licht else (hel < 90))
        rand = (al > .97) & ~vul & ((hel < 90) if licht else (hel > 200))
        buiten = (al > .05) & (al < .8)
        afstand = cv2.distanceTransform((~vul).astype(np.uint8), cv2.DIST_L2, 5)
        self.r1 = float(np.percentile(afstand[rand], 90))
        self.r2 = float(np.percentile(afstand[buiten], 90)) - self.r1
        self.vul = np.median(s[vul][:, :3], 0)
        self.rand = np.median(s[rand][:, :3], 0)
        self.buiten = np.median(s[buiten][:, :3], 0)
        self.buiten_a = float(np.median(al[buiten]))
        self.vulmasker = vul
        self.marge = self.r1 + self.r2

    def teken(self, doek, mk, x, y):
        """Zet K-masker mk met linkerbovenhoek (x, y) (1x) op doek (RGBA float, 1x)."""
        lagen = [(dik(mk, self.r1 + self.r2), self.buiten, self.buiten_a), (dik(mk, self.r1), self.rand, 1.), (mk, self.vul, 1.)]
        h, w = mk.shape
        H, W = h // K + 2, w // K + 2
        ox, oy = int(np.floor(x)), int(np.floor(y))
        fx, fy = int(round((x - ox) * K)), int(round((y - oy) * K))
        # deel dat binnen het doek valt
        ya, xa = max(0, -oy), max(0, -ox)
        yb, xb = min(H, doek.shape[0] - oy), min(W, doek.shape[1] - ox)
        for m, kleur, dekking in lagen:
            groot = np.zeros((H * K, W * K), np.float32)
            groot[fy:fy + h, fx:fx + w] = m
            klein = groot.reshape(H, K, W, K).mean((1, 3))[ya:yb, xa:xb] * dekking
            d = doek[oy + ya:oy + yb, ox + xa:ox + xb]
            ka = klein[..., None]
            oud_a = d[..., 3:4]
            nieuw_a = ka + oud_a * (1 - ka)
            rgb = (kleur * ka + d[..., :3] * oud_a * (1 - ka)) / np.maximum(nieuw_a, 1e-6)
            d[..., :3] = np.where(nieuw_a > 1e-6, rgb, d[..., :3])
            d[..., 3:4] = nieuw_a


def vulvak(m):
    ys, xs = np.where(m)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def plaats(doek, stijl, tekst, font, g, smal, pen_x, basis):
    mk, (ox, oy), _ = masker(tekst, font, g, smal)
    stijl.teken(doek, mk, pen_x - ox, basis - oy)


def past_hoogte(tekst, font, g, smal, vak, basis, m):
    """Grootste lettergrootte <= g waarbij de tekst (met rand m) in de hoogte van het vak past."""
    ruimte = (vak[3] - vak[1]) - 2 * m - 2
    _, t, _, b = inkt(tekst, font, g, smal)
    return g * min(1., ruimte / (b - t))


def schuif_op(tekst, font, g, smal, vak, basis, m):
    """Basislijn zo weinig mogelijk verschuiven zodat boven- en onderkant binnen het vak vallen."""
    _, t, _, b = inkt(tekst, font, g, smal)
    boven, onder = vak[1] + m + 1, vak[3] - m - 1
    if basis + b > onder:
        basis = onder - b
    if basis + t < boven:
        basis = boven - t
    return basis, 0


SCHAAL = 0.75   # schermeenheden per textuurpixel (afgeleid: zo staan 'Not Guilty' en 'Guilty' gecentreerd)


def scherm(pos, rect_mid, x):
    """x (textuurpixel) in een sprite met middelpunt rect_mid op schermpositie pos."""
    return pos + SCHAAL * (x - rect_mid)


def maak(a, font, rects, pos):
    """rects: [G,u,i,l,t,y,Not,Guilty] als (x0,y0,x1,y1); pos: de x-posities op het scherm (zelfde volgorde).
    Geeft de nieuwe textuur, nieuwe rects en nieuwe posities."""
    doek = a.astype(np.float64).copy()
    doek[..., 3] /= 255.                                  # dekking 0..1 tijdens het tekenen
    rects, pos = [list(r) for r in rects], list(pos)
    nieuwe_rects, nieuwe_pos = [list(r) for r in rects], list(pos)
    mid = lambda r: (r[0] + r[2]) / 2

    # ---------- 'Not Guilty' -> 'Niet schuldig' ----------
    vn, vg = rects[6], rects[7]
    st_n = Stijl(a, vn, True)
    st_g = Stijl(a, vg, True)
    nx0, ny0, nx1, ny1 = vulvak(st_n.vulmasker)
    g = grootte_voor('Not', font, ny1 - ny0)
    basis_n = vn[1] + ny1
    comp = cv2.connectedComponentsWithStats(st_g.vulmasker.astype(np.uint8))[2][1:]
    comp = comp[comp[:, 4] > 50]
    comp = comp[np.argsort(comp[:, 0])]
    basis_g = vg[1] + max(c[1] + c[3] for c in comp[:-1])
    gx0, gx1 = vg[0] + comp[:, 0].min(), vg[0] + max(c[0] + c[2] for c in comp)
    # Engelse woorden op het scherm
    L_oud = scherm(pos[6], mid(vn), vn[0] + nx0)
    R_oud = scherm(pos[7], mid(vg), gx1)
    smal = min(1., (gx1 - gx0) / (inkt('Guilty', font, g)[2] - inkt('Guilty', font, g)[0]))
    smal = max(smal, .8)
    doek[vn[1]:vg[3], :] = 0                               # hele band van 'Not Guilty' leegmaken
    m = st_n.marge + 6
    # beide woorden even groot; passend in de hoogte van hun vak (onderstok van de g!)
    for tekst, vak, basis in ((NIET, vn, basis_n), (SCHULDIG, vg, basis_g)):
        g = min(g, past_hoogte(tekst, font, g, smal, vak, basis, m))
    # 'Niet': vak zo breed als nodig; rechterkant op het scherm waar 'Not' eindigde
    l, t, r, b = inkt(NIET, font, g, smal)
    bn, dy = schuif_op(NIET, font, g, smal, vn, basis_n, m)
    breed_n = int(np.ceil((r - l) + 2 * m))
    nieuwe_rects[6] = [vn[0], vn[1], vn[0] + breed_n, vn[3]]
    plaats(doek, st_n, NIET, font, g, smal, vn[0] + m - l, bn)
    R_not = scherm(pos[6], mid(vn), vn[0] + nx1)
    nieuwe_pos[6] = R_not - SCHAAL * (vn[0] + m + (r - l) - mid(nieuwe_rects[6]))
    # 'schuldig': vak zo breed als nodig; linkerkant op het scherm waar 'Guilty' begon
    l, t, r, b = inkt(SCHULDIG, font, g, smal)
    bg, _ = schuif_op(SCHULDIG, font, g, smal, vg, basis_g, m)
    breed = int(np.ceil((r - l) + 2 * m))
    assert vg[0] + breed <= a.shape[1] and vn[0] + breed_n <= a.shape[1]
    nieuwe_rects[7] = [vg[0], vg[1], vg[0] + breed, vg[3]]
    plaats(doek, st_g, SCHULDIG, font, g, smal, vg[0] + m - l, bg)
    L_g = scherm(pos[7], mid(vg), gx0)
    nieuwe_pos[7] = L_g - SCHAAL * (vg[0] + m - mid(nieuwe_rects[7]))
    L_nieuw = scherm(nieuwe_pos[6], mid(nieuwe_rects[6]), vn[0] + m)
    R_nieuw = scherm(nieuwe_pos[7], mid(nieuwe_rects[7]), vg[0] + m + (r - l))
    schuif = ((L_oud + R_oud) - (L_nieuw + R_nieuw)) / 2
    nieuwe_pos[6] += schuif; nieuwe_pos[7] += schuif
    L_nieuw += schuif; R_nieuw += schuif
    print(f'  Niet schuldig: grootte {g:.0f}, smal {smal:.2f}, vakken {vn[2]}/{vg[2]} -> {nieuwe_rects[6][2]}/{nieuwe_rects[7][2]}, '
          f'scherm {L_oud:.0f}..{R_oud:.0f} -> {L_nieuw:.0f}..{R_nieuw:.0f}')

    # ---------- 'Guilty' (zes letters) -> 'Schuldig' in zes stukjes ----------
    ly0, ly1 = rects[0][1], rects[0][3]
    st_l = Stijl(a, (0, ly0, a.shape[1], ly1), False)
    links_s, rechts_s = [], []
    for i in range(6):
        x0, _, x1, _ = rects[i]
        bx0, by0, bx1, by1 = vulvak(st_l.vulmasker[:, x0:x1])
        links_s.append(scherm(pos[i], mid(rects[i]), x0 + bx0))
        rechts_s.append(scherm(pos[i], mid(rects[i]), x0 + bx1))
        if i == 3:
            g0 = grootte_voor('l', font, by1 - by0)
            basis_l = ly0 + by1
    woord_mid = (min(links_s) + max(rechts_s)) / 2
    eng_breed = (max(rechts_s) - min(links_s)) / SCHAAL
    f = ImageFont.truetype(font, int(round(g0 * K)))
    l, t, r, b = inkt('Guilty', font, g0)
    smal_l = float(np.clip(eng_breed / (r - l), .8, 1.))
    doek[ly0:ly1, :] = 0
    g0 = min(g0, past_hoogte(VONNIS, font, g0, smal_l, (0, ly0, 0, ly1), basis_l, st_l.marge + 4))
    basis_l, _ = schuif_op(VONNIS, font, g0, smal_l, (0, ly0, 0, ly1), basis_l, st_l.marge + 4)
    pen = lambda n: f.getlength(VONNIS[:n]) / K * smal_l
    w_l = pen(0) + inkt(VONNIS, font, g0, smal_l)[0]
    w_r = pen(0) + inkt(VONNIS, font, g0, smal_l)[2]
    x, start = 0, 0
    for i, stuk in enumerate(STUKKEN):
        l, t, r, b = inkt(stuk, font, g0, smal_l)
        breed = int(np.ceil((r - l) + 2 * (st_l.marge + 6)))
        rect = [x, ly0, x + breed, ly1]
        plaats(doek, st_l, stuk, font, g0, smal_l, mid(rect) - (l + r) / 2, basis_l)
        midden_woord = pen(start) + (l + r) / 2                      # middelpunt van dit stuk in het woord
        nieuwe_pos[i] = woord_mid + SCHAAL * (midden_woord - (w_l + w_r) / 2)
        nieuwe_rects[i] = rect
        x += breed + 4; start += len(stuk)
    assert x <= a.shape[1] + 4, x
    print(f'  Schuldig: {STUKKEN}, grootte {g0:.0f}, smal {smal_l:.2f}, atlasbreedte {x}, '
          f'posities {[round(p) for p in pos[:6]]} -> {[round(p) for p in nieuwe_pos[:6]]}')
    doek[..., 3] *= 255.
    return np.clip(np.round(doek), 0, 255).astype(np.uint8), nieuwe_rects, nieuwe_pos


def lees_layout(gui, rects_oud):
    """Zoek de rect-tabel en de x-posities (met hun startwaarden) in het layoutbestand."""
    import struct
    offs = []
    for r in rects_oud:
        o = gui.find(struct.pack('<4f', *r))
        assert o >= 0 and gui.find(struct.pack('<4f', *r), o + 1) < 0, r
        offs.append(o)
    return offs


def patch_layout(gui, rects_oud, rects_nieuw, pos_oud, pos_nieuw, starts_oud):
    import struct
    g = bytearray(gui)
    for o, r in zip(lees_layout(gui, rects_oud), rects_nieuw):
        struct.pack_into('<4f', g, o, *r)
    # posities staan in de waardenpool tussen 960/640 (schermmaat) en de rect-tabel
    begin = gui.find(struct.pack('<2f', 960, 640)) + 8
    eind = lees_layout(gui, rects_oud)[0]
    for a, a2, b in zip(pos_oud, pos_nieuw, starts_oud):
        for waarde, nieuw in ((a, a2), (b, b + (a2 - a))):
            gevonden = [o for o in range(begin, eind, 4) if struct.unpack_from('<f', gui, o)[0] == waarde]
            assert gevonden, waarde
            for o in gevonden:
                struct.pack_into('<f', g, o, nieuw)
    return bytes(g)


def codeer(oud, rgba):
    W, H = maten(oud)
    b = np.frombuffer(etcpak.compress_bc7(rgba.tobytes(), W, H), np.uint8).reshape(H // 4, W // 4, 16)
    uit = np.empty((W * H // 16, 16), np.uint8)
    uit[swiz(W, H).ravel()] = b.reshape(-1, 16)
    tex = oud[:24] + uit.tobytes() + oud[24 + W * H:]
    assert len(tex) == len(oud)
    return tex


def main():
    arcs = {arc: read_arc(os.path.join(BRON, arc)) for arc in ARCS}
    data, _, ents = arcs[ARCS[0]]
    per = {e['name']: e for e in ents}
    nieuw, voorbeeld = {}, []
    for naam, (font, layout, rects, pos, starts) in SOORTEN.items():
        tnaam, lnaam = 'UI\\1_ig\\11_crt\\tex\\' + naam, 'UI\\1_ig\\11_crt\\' + layout
        oud = entry_data(data, per[tnaam]); gui = entry_data(data, per[lnaam])
        for arc in ARCS[1:]:                         # in alle drie ARC's gelijk?
            d, _, es = arcs[arc]; p = {e['name']: e for e in es}
            assert entry_data(d, p[tnaam]) == oud and entry_data(d, p[lnaam]) == gui, arc
        print(naam)
        a = decodeer(oud)
        rgba, rects2, pos2 = maak(a, font, rects, pos)
        nieuw[tnaam] = codeer(oud, rgba)
        nieuw[lnaam] = patch_layout(gui, rects, rects2, pos, pos2, starts)
        voorbeeld += [a.astype(np.uint8), decodeer(nieuw[tnaam]).astype(np.uint8)]
    for arc in ARCS:
        for volle, inhoud in nieuw.items():
            pad = os.path.join('mod/texturen/archive', arc, volle.replace('\\', '#'))
            os.makedirs(os.path.dirname(pad), exist_ok=True)
            open(pad, 'wb').write(inhoud)
        if arc != 'UI_cmn_eng.arc':                 # geen andere vertaling in deze ARC: direct bouwen
            uit = os.path.join(DOEL, arc)
            os.makedirs(os.path.dirname(uit), exist_ok=True)
            open(uit, 'wb').write(build_arc(os.path.join(BRON, arc), nieuw))
            print('geschreven:', uit)
    print('UI_cmn_eng.arc: draai daarna tools/uitroepen.py (neemt mod/texturen/archive/UI_cmn_eng.arc mee)')
    if len(sys.argv) > 1:
        rijen = []
        for im in voorbeeld:
            al = im[..., 3:4] / 255.
            rijen.append((im[..., :3] * al + np.array([90, 120, 160]) * (1 - al)).astype(np.uint8))
        Image.fromarray(np.vstack(rijen)).resize((1024, 2048)).save(sys.argv[1])


if __name__ == '__main__':
    main()
