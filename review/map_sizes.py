#!/usr/bin/env python3
"""map_sizes.py BASE.gba : name, size and number of properties of every stock map (id, WxH, cells, properties).
Marks maps with more than 20 rows or more than 600 cells, which v0.1/v0.1.1 did not handle."""
import struct, sys
rom = open(sys.argv[1], 'rb').read()
word = lambda a: struct.unpack_from('<I', rom, a - 0x08000000)[0]
TERRAIN = rom[0x0E39C8:0x0E39C8 + 0x400]        # tile number -> terrain (the game copies this table to 0x0201AD3C)


def lz77(a):
    o = a - 0x08000000
    assert rom[o] == 0x10
    n, o, d = int.from_bytes(rom[o + 1:o + 4], 'little'), o + 4, bytearray()
    while len(d) < n:
        flags = rom[o]; o += 1
        for bit in range(8):
            if len(d) >= n: break
            if flags & (0x80 >> bit):
                x = rom[o] << 8 | rom[o + 1]; o += 2
                for _ in range((x >> 12) + 3): d.append(d[-(x & 0xFFF) - 1])
            else:
                d.append(rom[o]); o += 1
    return bytes(d)


for i in range(0xA4):
    entry = 0x082873EC + i * 0x3C
    d = lz77(word(entry + 4))
    w, h = struct.unpack_from('<HH', d)
    assert len(d) == 4 + 2 * w * h
    props = sum(TERRAIN[t & 0x3FF] & 31 in (6, 8, 10, 11, 14) for t in struct.unpack_from('<%dH' % (w * h), d, 4))
    o = word(entry + 24) - 0x08000000
    print('%3d  %2dx%-2d  %4d cells  %2d properties  %-20s %s %s' % (i, w, h, w * h, props, rom[o:rom.index(0, o)].decode('latin1'),
          'more than 20 rows' if h > 20 else '', 'more than 600 cells' if w * h > 600 else ''))
