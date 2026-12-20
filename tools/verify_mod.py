"""Compare mod files against originals: tags, labels, section counts, non-GMD bytes, line widths."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc import read_arc, entry_data
from gmd import parse_gmd
from textunits import px

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MOD = os.path.join(ROOT, 'mod/Nederlands/romfs/nativeNXx64')
SRC = os.path.join(ROOT, 'extracted/romfs/nativeNXx64')
GMD = 0x242bb29a
TAG = re.compile(r'<[^>]*>|%s|\r\n')
TAGONLY = re.compile(r'<[^>]*>|%s')

stats = dict(files=0, sections=0, changed=0, tagdiff=0, other=0, maxpx=0.0)
problems = []

def cmp_gmd(name, a, b):
    ga, gb = parse_gmd(a), parse_gmd(b)
    if ga['labels'] != gb['labels'] or len(ga['sections']) != len(gb['sections']):
        problems.append(f'{name}: labels/sections differ'); return
    for i, (sa, sb) in enumerate(zip(ga['sections'], gb['sections'])):
        stats['sections'] += 1
        if sa != sb:
            stats['changed'] += 1
        if TAGONLY.findall(sa) != TAGONLY.findall(sb):
            stats['tagdiff'] += 1
            problems.append(f'{name}[{i}]: tags differ')
        # dialogue width: widest visible line
        if 'script/output' in name or name.endswith('.arc') or '/sce' in name:
            for line in re.sub(r'<[^>]*>', '', sb).replace('<PAGE>', '\r\n').split('\r\n'):
                w = px(line)
                if w > stats['maxpx']:
                    stats['maxpx'] = w; stats['maxline'] = (name, i, line)

for dp, _, fs in os.walk(MOD):
    for f in fs:
        p = os.path.join(dp, f); rel = os.path.relpath(p, MOD); o = os.path.join(SRC, rel)
        stats['files'] += 1
        if f.endswith('.arc'):
            da, _, ea = read_arc(o); db, _, eb = read_arc(p)
            if [e['name'] for e in ea] != [e['name'] for e in eb]:
                problems.append(f'{rel}: entry list differs'); continue
            for x, y in zip(ea, eb):
                xa, yb = entry_data(da, x), entry_data(db, y)
                if x['type'] == GMD:
                    cmp_gmd(f'{rel}:{x["name"]}', xa, yb)
                elif xa != yb:
                    stats['other'] += 1; problems.append(f'{rel}:{x["name"]}: non-GMD bytes differ')
        elif f.endswith('.gmd'):
            cmp_gmd(rel, open(o, 'rb').read(), open(p, 'rb').read())

print(stats)
for q in problems[:30]:
    print('!', q)
print('problems:', len(problems))
