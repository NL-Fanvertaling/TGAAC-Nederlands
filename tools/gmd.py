"""MT Framework GMD (v0x00010302) lezen."""
import struct, sys

def parse_gmd(data):
    magic, ver, lang = struct.unpack_from('<4sII', data, 0)
    assert magic == b'GMD\0', 'geen GMD'
    unk = data[0x0C:0x14]
    lcount, scount, lsize, ssize, nsize = struct.unpack_from('<5I', data, 0x14)
    name = data[0x28:0x28 + nsize].decode()
    p = 0x28 + nsize + 1
    labels_meta = []
    for i in range(lcount):
        labels_meta.append(data[p:p + 0x20]); p += 0x20
    if lcount:
        p += 256 * 8  # hash-buckets
    lblock = data[p:p + lsize]; p += lsize
    sblock = data[p:p + ssize]; p += ssize
    assert p == len(data), f'rest {len(data)-p} bytes'
    labels = [s.decode('utf-8') for s in lblock.split(b'\0')[:-1]]
    sections = [s.decode('utf-8') for s in sblock.split(b'\0')[:-1]]
    return dict(version=ver, lang=lang, unk=unk, name=name, labels=labels,
                labels_meta=labels_meta, sections=sections)

if __name__ == '__main__':
    g = parse_gmd(open(sys.argv[1], 'rb').read())
    print(g['name'], len(g['labels']), len(g['sections']))
    for i, s in enumerate(g['sections']):
        lab = g['labels'][i] if i < len(g['labels']) else '-'
        print(f'[{i}] {lab}: {s!r}')

def build_gmd(orig_bytes, new_sections):
    """Herbouw een GMD: alleen de teksten (sections) veranderen, labels blijven gelijk."""
    g = parse_gmd(orig_bytes)
    assert len(new_sections) == len(g['sections'])
    sblock = b''.join(s.encode('utf-8') + b'\0' for s in new_sections)
    old_ssize = struct.unpack_from('<I', orig_bytes, 0x20)[0]
    head = bytearray(orig_bytes[:len(orig_bytes) - old_ssize])
    struct.pack_into('<I', head, 0x20, len(sblock))
    return bytes(head) + sblock
