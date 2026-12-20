"""Voeg vertalingen toe aan translation/<naam>/nl.tsv. Invoer (stdin): regels 'U00001 tekst'.
Gebruik: python3 -I tools/add.py GO_sce00_eng < blok.txt"""
import sys, os
path = os.path.join(os.path.dirname(__file__), '..', 'translation', sys.argv[1], 'nl.tsv')
d = {}
for line in open(path, encoding='utf-8'):
    if line.strip():
        k, _, v = line.rstrip('\n').partition('\t'); d[k] = v
n = 0
for line in sys.stdin.read().splitlines():
    if not line.strip(): continue
    k, _, v = line.partition(' ')
    assert k.startswith('U') and len(k) == 6, f'ongeldige regel: {line[:40]}'
    d[k] = v; n += 1
with open(path, 'w', encoding='utf-8') as f:
    for k in sorted(d): f.write(f'{k}\t{d[k]}\n')
print(f'{n} toegevoegd, totaal {len(d)}')
