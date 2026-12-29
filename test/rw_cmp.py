#!/usr/bin/env python3
"""rw_cmp.py A B : compare the named battle-state regions (spec/SPEC-v0.2.md 11.2) of two dumps.
A and B are dump path prefixes (A.ew = 0x40000 bytes of EWRAM, A.iw = 0x8000 bytes of IWRAM). Exit 1 if any differs.

Whole-RAM equality after a rewind is not the goal: about 28 KiB of scratch (graphics heap, sprite pools, sound,
stack) legitimately differ. These are the regions that make up the battle."""
import sys

M = 0x020157F8
REGIONS = [
    ('map header and unit planes', M, 0xA22),
    ('tiles, terrain, property', M + 0xA22, 0x1E42 - 0xA22),
    ('vision', M + 0x1E42, 0x508),
    ('units', 0x02019F34, 0xC00),
    ('armies', 0x0201AB34, 0x208),
    ('block 0201AD3C', 0x0201AD3C, 0x400),
    ('block 0201226C', 0x0201226C, 0x1D4),
    ('settings', 0x03004310, 0x48),
    ('turn counters', 0x03004880, 12),
    ('rng', 0x03001D30, 4),
    ('day', 0x03004420, 2),
    ('army', 0x030036AC, 2),
    ('cursor', 0x030036A4, 4),
    ('script slots', 0x03001D50, 240),
    ('script vars 03003200', 0x03003200, 40),
    ('var 03002F44', 0x03002F44, 2),
    ('var 03000DA4', 0x03000DA4, 2),
    ('var 030031E0', 0x030031E0, 8),
    ('var 03004280', 0x03004280, 128),
    ('var 03003580', 0x03003580, 8),
    ('var 030031F8', 0x030031F8, 4),
    ('var 03001D44', 0x03001D44, 4),
    ('turn phase', 0x0300357C, 2),
    ('cursor state', 0x030035EC, 1),
    ('pause counter', 0x030043C8, 2),
    ('flood army', 0x03004870, 2),
    ('frame callbacks', 0x03000000, 0x40),
    ('threat view header', 0x0203E000, 0x14),
]


def part(dump, addr, size):
    ew, iw = dump
    return ew[addr - 0x02000000:addr - 0x02000000 + size] if addr < 0x03000000 else iw[addr - 0x03000000:addr - 0x03000000 + size]


def diff(a, b, skip=()):
    """list of 'region: N bytes, first at ADDR: x vs y' for the regions that differ; a and b are (ewram, iwram)"""
    out = []
    for name, addr, size in REGIONS:
        if name in skip:
            continue
        x, y = part(a, addr, size), part(b, addr, size)
        if x != y:
            d = [i for i in range(size) if x[i] != y[i]]
            out.append('%s: %d bytes, first at %08X: %s vs %s'
                       % (name, len(d), addr + d[0], x[d[0]:d[0] + 8].hex(), y[d[0]:d[0] + 8].hex()))
    return out


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    d = diff(*[(open(p + '.ew', 'rb').read(), open(p + '.iw', 'rb').read()) for p in sys.argv[1:]])
    print('\n'.join(d) if d else 'named regions equal')
    sys.exit(1 if d else 0)
