"""Zet GMD-teksten om naar vertaalbare eenheden en terug.

Een tekstvak (stuk tussen <PAGE>) wordt: prefix-codes + zichtbare tekst met {n}-markers + suffix-codes.
Elke {n} staat voor een groep codes midden in de zin. In gewone vakken worden regeleinden
weggehaald en na vertaling opnieuw afgebroken; in vakken met <CNTR> (opmaak) blijven ze staan.
"""
import re, os, json

TOK = re.compile(r'(<[^>]*>|\r\n)')
WIDTH = 1080      # max. regelbreedte in pixels in een dialoogvak (breedste Engelse regel)
MAXLINES = 2
# letterbreedtes uit het lettertype van het spel (font00_eng.gfd)
FONT = json.load(open(os.path.join(os.path.dirname(__file__), 'font_widths.json'), encoding='utf-8'))
MARK = re.compile(r'\{(\d+)\}')


def is_code(t):
    return t == '\r\n' or (t.startswith('<') and t.endswith('>'))


def split_box(box):
    """-> (prefix, display, clusters, layout) of None als het vak geen tekst heeft."""
    toks = [t for t in TOK.split(box) if t]
    txt = [i for i, t in enumerate(toks) if not is_code(t)]
    if not txt or not ''.join(toks[i] for i in txt).strip():
        return None
    a, b = txt[0], txt[-1]
    prefix, suffix = ''.join(toks[:a]), ''.join(toks[b + 1:])
    plain = re.sub(r'<[^>]*>', '', box)
    layout = ('<CNTR>' in box or '\r\n\r\n' in plain.strip('\r\n')
              or re.search(r'(^|\r\n)  ', plain) is not None)
    display, clusters, cur = '', [], []
    for t in toks[a:b + 1]:
        if layout and t == '\r\n' and not cur:
            display += '\\n'
            continue
        if is_code(t):
            cur.append(t)
            continue
        if cur:
            clusters.append(''.join(cur))
            display += '{%d}' % len(clusters)
            cur = []
        display += t
    if not layout:
        # regeleinden uit clusters halen; cluster dat alleen uit een regeleinde bestond -> spatie
        new_clusters, out, n = [], '', 0
        for piece in re.split(r'(\{\d+\})', display):
            m = MARK.fullmatch(piece)
            if not m:
                out += piece
                continue
            c = clusters[int(m.group(1)) - 1].replace('\r\n', '')
            had_nl = '\r\n' in clusters[int(m.group(1)) - 1]
            if c:
                new_clusters.append(c)
                n += 1
                out += '{%d}' % n
            if had_nl and not out.endswith(' '):
                out += ' '
        display, clusters = re.sub(r' +', ' ', out), new_clusters
    else:
        display = display.replace('\r\n', '\\n')
    vis_lines = [re.sub(r'<[^>]*>', '', l) for l in box.split('\r\n')]
    vis_lines = [l for l in vis_lines if l.strip()]
    return dict(prefix=prefix, suffix=suffix, display=display, clusters=clusters, layout=layout,
                width=int(max(px(l) for l in vis_lines) + 0.999), lines=len(vis_lines),
                wrap=(not layout) and '\r\n' in box)


def vis_len(s):
    return len(MARK.sub('', s))


ICON = 44.0   # breedte van een knop-icoon (<ICON ...>)
VET = 1.12    # <FONT 2> (vetgedrukte termen) is breder dan het gewone lettertype


def px(s, clusters=None):
    """Breedte van zichtbare tekst in pixels volgens het spellettertype.
    Met clusters tellen iconen en vetgedrukte stukken mee."""
    if not clusters:
        return sum(FONT.get(c, 22.0) for c in MARK.sub('', s))
    w, vet = 0.0, False
    for piece in re.split(r'(\{\d+\})', s):
        m = MARK.fullmatch(piece)
        if m:
            i = int(m.group(1)) - 1
            c = clusters[i] if i < len(clusters) else ''
            w += ICON * c.count('<ICON')
            a, b = c.rfind('<FONT 2>'), c.rfind('</FONT>')
            if a >= 0 or b >= 0:
                vet = a > b
        else:
            w += sum(FONT.get(ch, 22.0) for ch in piece) * (VET if vet else 1)
    return w


def wrap(s, width=WIDTH, clusters=None):
    """Greedy afbreken op spaties; '\\n' in de tekst is een harde regelbreuk."""
    if '\\n' in s:
        return [l for part in s.split('\\n') for l in wrap(part.strip(), width, clusters)]
    words = s.split(' ')
    lines, cur = [], ''
    for w in words:
        cand = w if not cur else cur + ' ' + w
        if cur and px(cand, clusters) > width:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    lines.append(cur)
    return lines


def parse_mode(mode):
    """'W1080x2' -> ('W', 1080, 2); 'L' -> ('L', WIDTH, 0); '' -> ('', 0, 0). Breedtes in pixels."""
    if mode.startswith('W'):
        w, _, n = mode[1:].partition('x')
        w = int(w or WIDTH)
        if w < 400:  # korte labels: breedte komt van de tekst zelf, niet van een vak
            w = WIDTH
        elif w < WIDTH:  # eigen breedte: 5% speling
            w = int(w * 1.05) + 1
        return 'W', w, int(n or MAXLINES)
    return mode, WIDTH, 0


def check(en_display, nl, mode, clusters=None):
    """Lijst foutmeldingen voor een vertaling. mode: 'L' opmaak, 'W' afbreken, '' label/vrije tekst."""
    errs = []
    mode, width, maxlines = parse_mode(mode)
    layout = mode == 'L'
    want = MARK.findall(en_display)
    got = MARK.findall(nl)
    if got != want:
        errs.append(f'markers {got} != {want}')
    if layout:
        if nl.count('\\n') != en_display.count('\\n'):
            errs.append('aantal \\n anders')
        limit = max([WIDTH] + [px(l) * 1.02 for l in re.split(r'\\n|\{\d+\}', en_display)])
        for l in re.split(r'\\n|\{\d+\}', nl):
            if px(l) > limit:
                errs.append(f'regel te breed ({px(l):.0f}px > {limit:.0f}px)')
    elif mode == 'W':
        lines = wrap(nl.strip(), width, clusters)
        if len(lines) > maxlines:
            errs.append(f'{len(lines)} regels bij {width}px (max {maxlines}), {px(nl, clusters):.0f}px')
        if any(px(l, clusters) > width for l in lines):
            errs.append('woord te lang voor een regel')
    else:
        el, nlen = px(en_display), px(nl)
        if vis_len(en_display) <= 30 and nlen > el * 1.4 + 60:
            errs.append(f'LET OP label veel breder ({nlen:.0f} vs {el:.0f}px)')
    if '\t' in nl:
        errs.append('tab in tekst')
    mist = sorted({c for c in MARK.sub('', nl) if c not in FONT and c not in en_display and c != '\\'})
    if mist:
        errs.append('teken niet in spellettertype: ' + ' '.join(mist))
    return errs


def join_box(parts, nl, mode='W'):
    """Bouw het tekstvak weer op met de vertaling."""
    _, width, _ = parse_mode(mode if mode.startswith('W') else 'W')
    if parts['layout']:
        body = nl.replace('\\n', '\r\n')
    elif parts['wrap'] or mode.startswith('W'):
        body = '\r\n'.join(wrap(nl.strip(), width, parts['clusters']))
    else:
        body = nl.replace('\\n', '\r\n')
    body = MARK.sub(lambda m: parts['clusters'][int(m.group(1)) - 1], body)
    return parts['prefix'] + body + parts['suffix']
