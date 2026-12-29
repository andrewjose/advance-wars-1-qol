#!/usr/bin/env python3
"""build.py [BASE.gba] : build "Advance Wars 1 QoL v0.2 - turn rewind" (threat range + turn rewind).

BASE defaults to base.gba next to this script; it must be Advance Wars (USA) Rev 0.
Needs Python 3 and the arm-none-eabi gcc/binutils on PATH (Debian/Ubuntu/WSL: gcc-arm-none-eabi).
Writes out/aw1-qol-v0.2-turn-rewind.gba plus .ips and .bps patches. Intermediates go to out/obj/.
The output is byte-identical between runs with the same compiler version."""
import hashlib, os, re, struct, subprocess, sys, zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'src')
OUT = os.path.join(ROOT, 'out')
OBJ = os.path.join(OUT, 'obj')
NAME = 'aw1-qol-v0.2-turn-rewind'
BASE_SHA1 = 'd0a0a4cfe9b95ac7118f7ef476f014ca0242eb65'
ROM_START = 0x08000000
CODE_ADDR = 0x083F7B80
VERSION_TEXT = b'AW1QoL v0.2\0'
CFLAGS = ['-mthumb', '-mcpu=arm7tdmi', '-Os', '-ffreestanding', '-fno-builtin', '-nostdlib', '-mlong-calls',
          '-Wall', '-Wextra', '-Werror']
# name, address of the 4-byte "bl" to redirect, its original bytes, new target symbol
HOOKS = [
    ('H1',  0x0802F1BA, 'FFF7A1FE', 'ThreatTick'),
    ('H2a', 0x080217E4, 'FEF7E2FC', 'DrawCellHook'),
    ('H2b', 0x0802180C, 'FEF7CEFC', 'DrawCellHook'),
    ('H3',  0x0802035A, 'F1F7C3FA', 'Threat_OnShowRange'),
    ('H4',  0x080203BE, 'F1F791FA', 'Threat_OnHideRange'),
]

# turn rewind (spec/SPEC-v0.2.md section 6)
H5_SITE, H5_EXPECT = 0x08035034, 0x0803504C        # turn start jump table, entry for a human army
H6_SITE, H6_EXPECT = 0x0802E620, 0x0828B6A8        # literal: address of the map menu table
MENU_ENTRIES = 7                                   # 6 entries + end entry, 0x20 bytes each
MENU_SHA1 = '2678a08a383e1e0156b14d91a5332328cf46dc18'
MENU_ENTRY_ID = 0x25                               # copied from "Save"
MENU_CANCEL = 0x0802D6F9                           # the game's "close menu" handler
LABEL_OFFSET = 0x14                                # gRewind.label (src/rewind.c)


def config(name):
    """value of a numeric #define in src/config.h"""
    with open(os.path.join(SRC, 'config.h')) as f:
        m = re.search(r'^#define\s+%s\s+(\d+)\b' % name, f.read(), re.M)
    if not m:
        fail('%s is not a number in src/config.h' % name)
    return int(m.group(1))


def fail(msg):
    sys.exit('build.py: ERROR: ' + msg)


def run(*cmd):
    try:
        r = subprocess.run(cmd, cwd=OBJ, capture_output=True, text=True)
    except FileNotFoundError:
        fail(cmd[0] + ' not found on PATH')
    if r.returncode:
        fail('command failed: %s\n%s%s' % (' '.join(cmd), r.stdout, r.stderr))
    return r.stdout


def compile_code(rewind):
    """Returns (code bytes, {symbol: address})."""
    sources = ['threat'] + (['rewind'] if rewind else [])
    for name in sources:
        run('arm-none-eabi-gcc', *CFLAGS, '-c', os.path.join(SRC, name + '.c'), '-o', name + '.o')
    run('arm-none-eabi-as', '-mcpu=arm7tdmi', *(['--defsym', 'REWIND=1'] if rewind else []),
        os.path.join(SRC, 'hooks.s'), '-o', 'hooks.o')
    objects = ['hooks.o'] + [name + '.o' for name in sources]
    # no writable static data: the game would never initialise it
    for obj in objects:
        for line in run('arm-none-eabi-size', '-A', obj).splitlines():
            f = line.split()
            if len(f) == 3 and f[0].startswith(('.data', '.bss')) and int(f[1]):
                fail('%s has %s bytes of %s; all state must live in gThreat or gRewind' % (obj, f[1], f[0]))
        for line in run('arm-none-eabi-nm', obj).splitlines():
            f = line.split()
            if f[-2] == 'C':
                fail('%s has a common (.bss) symbol: %s' % (obj, f[-1]))
            if f[-2] == 'U' and f[-1].startswith('__'):
                fail('%s needs compiler library symbol %s (libgcc is not linked)' % (obj, f[-1]))
    run('arm-none-eabi-ld', '-T', os.path.join(SRC, 'link.ld'), *objects, '-o', 'threat.elf')
    run('arm-none-eabi-objcopy', '-O', 'binary', 'threat.elf', 'threat.bin')
    sym = {}
    for line in run('arm-none-eabi-nm', 'threat.elf').splitlines():
        addr, _, name = line.split()
        sym[name] = int(addr, 16)
    with open(os.path.join(OBJ, 'threat.bin'), 'rb') as f:
        return f.read(), sym


def patch_word(rom, addr, expect, new, what):
    o = addr - ROM_START
    found = struct.unpack_from('<I', rom, o)[0]
    if found != expect:
        fail('%s at %#010x: expected %#010x, found %#010x' % (what, addr, expect, found))
    struct.pack_into('<I', rom, o, new)
    return (o, o + 4)


def add_rewind(rom, sym, code_end):
    """H5, H6 and the relocated map menu table T1. Returns the ranges of the ROM that were changed."""
    pos = config('REWIND_MENU_POS')
    if pos > MENU_ENTRIES - 1:
        fail('REWIND_MENU_POS must be 0..%d' % (MENU_ENTRIES - 1))
    o = H6_EXPECT - ROM_START
    table = bytes(rom[o:o + MENU_ENTRIES * 0x20])
    if hashlib.sha1(table).hexdigest() != MENU_SHA1:
        fail('the map menu table in the base ROM is not the expected one')
    select = 'Rewind_MenuSelect' if config('REWIND_CONFIRM') else 'Rewind_ConfirmYes'
    entry = struct.pack('<8I', MENU_ENTRY_ID, sym['Rewind_MenuState'] | 1, 0, 0, 0, sym[select] | 1,
                        MENU_CANCEL, sym['gRewind'] + LABEL_OFFSET)
    new = table[:pos * 0x20] + entry + table[pos * 0x20:]
    at = (code_end + 15) & ~15
    if rom[at:at + len(new)] != b'\xFF' * len(new):
        fail('no empty room for the new menu table')
    rom[at:at + len(new)] = new
    return [(at, at + len(new)),
            patch_word(rom, H5_SITE, H5_EXPECT, sym['RewindTurnVeneer'] & ~1, 'H5'),
            patch_word(rom, H6_SITE, H6_EXPECT, ROM_START + at, 'H6')]


def bl(site, target):
    """Thumb BL instruction at address `site` calling `target` (range +-4 MiB)."""
    off = (target & ~1) - (site + 4)
    if not -0x400000 <= off < 0x400000:
        fail('bl out of range: %#x -> %#x' % (site, target))
    return struct.pack('<HH', 0xF000 | ((off >> 12) & 0x7FF), 0xF800 | ((off >> 1) & 0x7FF))


def main():
    if len(sys.argv) > 2 or sys.argv[1:] in (['-h'], ['--help']):
        sys.exit(__doc__)
    base_path = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, 'base.gba')
    if not os.path.isfile(base_path):
        fail('base ROM not found: ' + base_path)
    with open(base_path, 'rb') as f:
        base = f.read()
    sha1 = hashlib.sha1(base).hexdigest()
    if sha1 != BASE_SHA1:
        hint = ''
        if base[0xAC:0xB0] == b'AWRE' and base[0xBC:0xBD] != b'\0':
            hint = ' This is revision %d of Advance Wars (USA); only Rev 0 is supported.' % base[0xBC]
        fail('wrong base ROM %s\n  SHA-1 %s\n  need  %s (Advance Wars (USA) Rev 0).%s'
             % (base_path, sha1, BASE_SHA1, hint))

    os.makedirs(OBJ, exist_ok=True)
    rewind = config('REWIND_ENABLE')
    code, sym = compile_code(rewind)

    rom = bytearray(base)
    at = CODE_ADDR - ROM_START
    if at + len(code) > len(rom):
        fail('new code (%d bytes) does not fit' % len(code))
    if rom[at:at + len(code)] != b'\xFF' * len(code):
        fail('destination of the new code is not empty (0xFF)')
    if VERSION_TEXT not in code:
        fail('version string missing from the new code')
    rom[at:at + len(code)] = code

    allowed = [(at, at + len(code))]
    for name, site, expect, target in HOOKS:
        o = site - ROM_START
        found = bytes(rom[o:o + 4])
        if found != bytes.fromhex(expect):
            fail('%s at %#010x: expected original bytes %s, found %s'
                 % (name, site, expect, found.hex().upper()))
        rom[o:o + 4] = bl(site, sym[target])
        allowed.append((o, o + 4))

    if rewind:
        allowed += add_rewind(rom, sym, at + len(code))

    # nothing else may differ from the base ROM
    masked = bytearray(rom)
    for a, b in allowed:
        masked[a:b] = base[a:b]
    if bytes(masked) != base or len(rom) != len(base):
        fail('patched ROM differs outside the hook sites, the menu table and the new code')

    out_rom = os.path.join(OUT, NAME + '.gba')
    with open(out_rom, 'wb') as f:
        f.write(rom)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'mkpatch.py'),
                        base_path, out_rom, os.path.join(OUT, NAME)])
    if r.returncode:
        fail('tools/mkpatch.py failed')

    print('new code: %d bytes at %#010x' % (len(code), CODE_ADDR))
    print('base   CRC32 %08X  MD5 %s  SHA-1 %s' % (zlib.crc32(base), hashlib.md5(base).hexdigest(), sha1))
    print('output SHA-1 %s  %s' % (hashlib.sha1(rom).hexdigest(), out_rom))


if __name__ == '__main__':
    main()
