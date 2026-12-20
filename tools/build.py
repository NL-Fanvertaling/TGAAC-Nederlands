"""Controleer vertalingen en bouw de mod-ARC.

Gebruik: python3 -I tools/build.py <project> [--check]   (zie translation/projects.json)
Ontbrekende vertalingen blijven Engels.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from arc import read_arc, entry_data, build_arc
from gmd import parse_gmd, build_gmd
from textunits import split_box, join_box, check
from export import project_sources, SRC

ROOT = os.path.join(os.path.dirname(__file__), '..')
MOD = os.path.join(ROOT, 'mod', 'Nederlands', 'romfs', 'nativeNXx64')
GMD = 0x242bb29a
EXTRA = os.path.join(ROOT, 'mod', 'texturen')   # vooraf gemaakte texturen (tools/titelscherm.py), map per ARC


def extra_texturen(rel):
    d = os.path.join(EXTRA, rel)
    if not os.path.isdir(d):
        return {}
    return {f.replace('#', '\\'): open(os.path.join(d, f), 'rb').read() for f in os.listdir(d) if not f.startswith('.')}


def load_tsv(path):
    d = {}
    if os.path.exists(path):
        for n, line in enumerate(open(path, encoding='utf-8'), 1):
            line = line.rstrip('\n')
            if not line.strip():
                continue
            k, _, v = line.partition('\t')
            d[k] = v
    return d


def translate_gmd(raw, by_text, nl, modes):
    secs = parse_gmd(raw)['sections']
    new = []
    for s in secs:
        boxes = []
        for box in s.split('<PAGE>'):
            p = split_box(box)
            uid = by_text.get(p['display']) if p else None
            # onvertaalde (identieke) regels blijven precies het origineel, ook qua regeleinden
            boxes.append(join_box(p, nl[uid], modes[uid]) if uid in nl and nl[uid] != p['display'] else box)
        new.append('<PAGE>'.join(boxes))
    return build_gmd(raw, new) if new != secs else None


def gmd_bronnen(name):
    for rel in project_sources(name):
        if rel.endswith('.gmd'):
            yield open(os.path.join(SRC, rel), 'rb').read()
            continue
        data, ver, ents = read_arc(os.path.join(SRC, rel))
        for e in ents:
            if e['type'] == GMD:
                yield entry_data(data, e)


def verzamel_clusters(name, by_text):
    """uid -> codegroepen ({n}) uit de bron, zodat iconen en vet meetellen bij de breedte."""
    out = {}
    for raw in gmd_bronnen(name):
        for s in parse_gmd(raw)['sections']:
            for box in s.split('<PAGE>'):
                p = split_box(box)
                uid = by_text.get(p['display']) if p else None
                if uid and uid not in out:
                    out[uid] = p['clusters']
    return out


def main(name, only_check):
    tdir = os.path.join(ROOT, 'translation', name)
    en_raw = load_tsv(os.path.join(tdir, 'en.tsv'))
    en = {k: v.split('\t')[0] for k, v in en_raw.items()}
    layout = {k: (v.split('\t') + [''])[1] for k, v in en_raw.items()}
    by_text = {v: k for k, v in en.items()}
    nl = load_tsv(os.path.join(tdir, 'nl.tsv'))
    clusters = verzamel_clusters(name, by_text)
    errors = 0
    for k, v in nl.items():
        if k not in en:
            print(f'{k}: onbekende id'); errors += 1
            continue
        if v == en[k]:
            continue                      # onvertaald: blijft het origineel
        for err in check(en[k], v, layout[k], clusters.get(k)):
            print(f'{k}: {err}\n   EN: {en[k]}\n   NL: {v}')
            errors += not err.startswith('LET OP')
    print(f'{name}: {len(nl)}/{len(en)} vertaald, {errors} fouten')
    if only_check or errors:
        return errors
    for rel in project_sources(name):
        out = os.path.join(MOD, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if rel.endswith('.gmd'):
            new = translate_gmd(open(os.path.join(SRC, rel), 'rb').read(), by_text, nl, layout)
            if new:
                open(out, 'wb').write(new)
                print(f'  {rel} aangepast')
            continue
        data, ver, ents = read_arc(os.path.join(SRC, rel))
        repl = extra_texturen(rel)
        for e in ents:
            if e['type'] == GMD:
                new = translate_gmd(entry_data(data, e), by_text, nl, layout)
                if new:
                    repl[e['name']] = new
        if repl:
            open(out, 'wb').write(build_arc(os.path.join(SRC, rel), repl))
            print(f'  {rel}: {len(repl)} bestanden aangepast')
    return 0


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], '--check' in sys.argv) else 0)
