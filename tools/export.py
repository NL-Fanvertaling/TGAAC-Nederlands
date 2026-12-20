"""Exporteer de tekst van een ARC naar translation/<naam>/en.tsv (unieke eenheden).

Gebruik: python3 -I tools/export.py <project>   (zie translation/projects.json)
"""
import sys, os, json
ROOT = os.path.join(os.path.dirname(__file__), '..')
SRC = os.path.join(ROOT, 'extracted/romfs/nativeNXx64')


def project_sources(name):
    return json.load(open(os.path.join(ROOT, 'translation', 'projects.json')))[name]


def gmd_entries(rel):
    """Lever (sleutel, ruwe gmd-bytes) voor een archief of los bestand."""
    if rel.endswith('.gmd'):
        yield rel, open(os.path.join(SRC, rel), 'rb').read()
        return
    data, ver, ents = read_arc(os.path.join(SRC, rel))
    for e in ents:
        if e['type'] == GMD:
            yield e['name'], entry_data(data, e)
sys.path.insert(0, os.path.dirname(__file__))
from arc import read_arc, entry_data
from gmd import parse_gmd
from textunits import split_box

GMD = 0x242bb29a


def units_of(rel):
    for key, raw in gmd_entries(rel):
        for si, s in enumerate(parse_gmd(raw)['sections']):
            for bi, box in enumerate(s.split('<PAGE>')):
                p = split_box(box)
                if p:
                    yield (key, si, bi), p


def unit_mode(p, eigen):
    if p['layout']:
        return 'L'
    if not p['wrap'] and eigen:
        return ''
    if eigen:
        return f"W{p['width']}x{p['lines']}"
    return f"W{max(1080, p['width'])}x{max(2, p['lines'])}"


def merge_mode(a, b):
    """Strengste combinatie van twee modi voor dezelfde tekst."""
    if not a or not b:
        return a or b
    if 'L' in (a, b):
        return 'L'
    wa, na = map(int, a[1:].split('x')); wb, nb = map(int, b[1:].split('x'))
    return f'W{min(wa, wb)}x{min(na, nb)}'


def main(name):
    eigen = name in json.load(open(os.path.join(ROOT, 'translation', 'projects.json'))).get('_eigen_breedte', [])
    out = os.path.join(ROOT, 'translation', name)
    os.makedirs(out, exist_ok=True)
    ids, order, lay = {}, [], {}
    for rel, key, p in ((rel, k, p) for rel in project_sources(name) for k, p in units_of(rel)):
        eigen_src = eigen and 'script/output' not in rel
        if p['display'] not in ids:
            ids[p['display']] = 'U%05d' % (len(ids) + 1)
            order.append(p['display'])
        mode = unit_mode(p, eigen_src)
        lay[p['display']] = merge_mode(lay[p['display']], mode) if p['display'] in lay else mode
    with open(os.path.join(out, 'en.tsv'), 'w', encoding='utf-8') as f:
        for d in order:
            f.write(f'{ids[d]}\t{d}' + (('\t' + lay[d]) if lay[d] else '') + '\n')
    nl = os.path.join(out, 'nl.tsv')
    if not os.path.exists(nl):
        open(nl, 'w').close()
    words = sum(len(d.split()) for d in order)
    print(f'{name}: {len(order)} unieke tekstvakken, {words} woorden -> {out}/en.tsv')


if __name__ == '__main__':
    main(sys.argv[1])
