"""MT Framework ARC (v7) lezen/uitpakken. Gebruik: python3 arc.py list|extract <bestand.arc> [uitmap]"""
import struct, sys, zlib, os

def read_arc(path):
    data = open(path, 'rb').read()
    magic, ver, count = struct.unpack_from('<4sHH', data, 0)
    assert magic == b'ARC\0', f'geen ARC: {path}'
    entries = []
    for i in range(count):
        off = 8 + i * 0x90
        name = data[off:off+128].split(b'\0')[0].decode('ascii')
        thash, csize, dsize_flags, doff = struct.unpack_from('<IIII', data, off + 128)
        entries.append(dict(name=name, type=thash, csize=csize, dsize=dsize_flags & 0x1FFFFFFF,
                            flags=dsize_flags >> 29, offset=doff))
    return data, ver, entries

def entry_data(data, e):
    raw = data[e['offset']:e['offset'] + e['csize']]
    return zlib.decompress(raw) if e['csize'] != e['dsize'] or raw[:1] == b'\x78' else raw

if __name__ == '__main__':
    cmd, path = sys.argv[1], sys.argv[2]
    data, ver, entries = read_arc(path)
    for e in entries:
        if cmd == 'list':
            print(f"{e['type']:08x} {e['csize']:9d} {e['dsize']:9d} f{e['flags']} {e['name']}")
        else:
            out = os.path.join(sys.argv[3], e['name'].replace('\\', '/') + f".{e['type']:08x}")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'wb').write(entry_data(data, e))

def build_arc(orig_path, replacements):
    """Herbouw een ARC; replacements = {entrynaam: nieuwe (ongecomprimeerde) bytes}."""
    data, ver, entries = read_arc(orig_path)
    header = bytearray(data[:entries[0]['offset']])
    body = bytearray()
    for i, e in enumerate(entries):
        if e['name'] in replacements:
            raw = replacements[e['name']]
            comp = zlib.compress(raw, 9)
            dsize = len(raw)
        else:
            comp = data[e['offset']:e['offset'] + e['csize']]
            dsize = e['dsize']
        off = 8 + i * 0x90 + 128
        struct.pack_into('<III', header, off + 4, len(comp), (e['flags'] << 29) | dsize,
                         len(header) + len(body))
        body += comp
    return bytes(header) + bytes(body)
