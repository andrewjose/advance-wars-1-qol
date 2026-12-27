#!/usr/bin/env python3
"""build.py [BASE.gba] : build "Advance Wars 1 QoL v0.1.1 - threat range".

BASE defaults to base.gba next to this script; it must be Advance Wars (USA) Rev 0.
Needs Python 3 and the arm-none-eabi gcc/binutils on PATH (Debian/Ubuntu/WSL: gcc-arm-none-eabi).
Writes out/aw1-qol-v0.1.1-threat-range.gba plus .ips and .bps patches. Intermediates go to out/obj/.
The output is byte-identical between runs with the same compiler version."""
import hashlib, os, struct, subprocess, sys, zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'src')
OUT = os.path.join(ROOT, 'out')
OBJ = os.path.join(OUT, 'obj')
NAME = 'aw1-qol-v0.1.1-threat-range'
BASE_SHA1 = 'd0a0a4cfe9b95ac7118f7ef476f014ca0242eb65'
ROM_START = 0x08000000
CODE_ADDR = 0x083F7B80
VERSION_TEXT = b'AW1QoL v0.1.1\0'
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


def compile_code():
    """Returns (code bytes, {symbol: address})."""
    run('arm-none-eabi-gcc', *CFLAGS, '-c', os.path.join(SRC, 'threat.c'), '-o', 'threat.o')
    run('arm-none-eabi-as', '-mcpu=arm7tdmi', os.path.join(SRC, 'hooks.s'), '-o', 'hooks.o')
    # no writable static data: the game would never initialise it
    for obj in ('threat.o', 'hooks.o'):
        for line in run('arm-none-eabi-size', '-A', obj).splitlines():
            f = line.split()
            if len(f) == 3 and f[0].startswith(('.data', '.bss')) and int(f[1]):
                fail('%s has %s bytes of %s; all state must live in gThreat' % (obj, f[1], f[0]))
        for line in run('arm-none-eabi-nm', obj).splitlines():
            f = line.split()
            if f[-2] == 'C':
                fail('%s has a common (.bss) symbol: %s' % (obj, f[-1]))
            if f[-2] == 'U' and f[-1].startswith('__'):
                fail('%s needs compiler library symbol %s (libgcc is not linked)' % (obj, f[-1]))
    run('arm-none-eabi-ld', '-T', os.path.join(SRC, 'link.ld'), 'hooks.o', 'threat.o', '-o', 'threat.elf')
    run('arm-none-eabi-objcopy', '-O', 'binary', 'threat.elf', 'threat.bin')
    sym = {}
    for line in run('arm-none-eabi-nm', 'threat.elf').splitlines():
        addr, _, name = line.split()
        sym[name] = int(addr, 16)
    with open(os.path.join(OBJ, 'threat.bin'), 'rb') as f:
        return f.read(), sym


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
    code, sym = compile_code()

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

    # nothing else may differ from the base ROM
    masked = bytearray(rom)
    for a, b in allowed:
        masked[a:b] = base[a:b]
    if bytes(masked) != base or len(rom) != len(base):
        fail('patched ROM differs outside the five hook sites and the new code')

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
