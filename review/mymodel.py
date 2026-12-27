#!/usr/bin/env python3
"""Reviewer's independent threat checker (written from the game's rules and ROM data tables, not from test/threat_model.py).
threat(e, i, sid) -> H x W grid of 0/1 for the selected unit id `sid`, using EWRAM/IWRAM dumps e, i."""
import struct, heapq, os
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rom = open(os.path.join(A, 'base.gba'), 'rb').read()
M = 0x157F8; U = 0x19F34; ARM = 0x1AB34
def r32(o): return struct.unpack_from('<I', rom, o)[0]
def s8(v): return v - 256 if v > 127 else v
def threat(e, i, sid, self_blocks=False, power_expires=True, resupply=True, olaf=True):
    W, H = struct.unpack_from('<HH', e, M)
    vis = e[M + 0x12:M + 0x12 + W * H]; ter = [b & 31 for b in e[M + 0x1432:M + 0x1432 + W * H]]
    unit = lambda u: e[U + u * 12:U + u * 12 + 12]
    army = lambda u: (u >> 6) + 1
    team = lambda a: e[ARM + a * 0x68 + 0x26]
    co_on = i[0x4310 + 8]; weather = i[0x4310 + 0x2C]
    def cob(a):
        co = e[ARM + a * 0x68 + 0x1D] if co_on else 1
        power = e[ARM + a * 0x68 + 0x1E] if (not power_expires or a == struct.unpack_from('<H', i, 0x36AC)[0]) else 0
        return 0x284980 + co * 0x124 + power * 0x80
    S = unit(sid); sx, sy = S[2], S[3]; dived = S[1] & 0x20
    cur = struct.unpack_from('<H', i, 0x36AC)[0]; day = struct.unpack_from('<H', i, 0x4420)[0]
    terraw = e[M + 0x1432:M + 0x1432 + W * H]
    base_w = i[0x4310 + 0x2F]; snow_end = None
    if weather == 1 and base_w != 1 and i[0x4310 + 0x2D] != 2:
        for a in range(1, 5):
            if e[ARM + a * 0x68 + 0x1D] == 3 and e[ARM + a * 0x68 + 0x1E]:
                t_ = (a - cur - 1) & 3
                snow_end = t_ if snow_end is None else max(snow_end, t_)
    def weather_for(a):
        return base_w if (snow_end is not None and ((a - cur - 1) & 3) >= snow_end) else weather
    def refilled(E, uid, a):       # turn start: burn/crash, own supplying property, own APC next to it
        t = E[0]; ut = 0x282FCC + t * 0x70; c = E[3] * W + E[2]; tr = terraw[c] & 31
        if (terraw[c] >> 5) == a and rom[ut + 0x24 + tr]: return True
        if rom[ut + 0x14] & 0x30 and not (day == 1 and a > cur):
            burn = 5 if E[1] & 0x20 else rom[ut + 0x38 + tr]
            burn += s8(rom[r32(cob(a) + 0x40 + t * 4) - 0x08000000 + 10])
            if (E[6] & 0x7F) <= max(burn, 0): return False
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = E[2] + dx, E[3] + dy
            if 0 <= x < W and 0 <= y < H:
                o = vis[y * W + x]
                if o and army(o) == a and unit(o)[0] == 7: return True
        return False
    out = [[0] * W for _ in range(H)]
    for uid in range(1, 256):
        slot = uid & 63
        if not 1 <= slot <= 50: continue
        a = army(uid)
        if team(a) == team(army(sid)): continue
        E = unit(uid); t = E[0]
        if t == 0 or E[2] >= W or E[3] >= H or vis[E[3] * W + E[2]] != uid: continue
        ut = 0x282FCC + t * 0x70
        ammo = (struct.unpack_from('<H', E, 4)[0] >> 7) & 15; fuel = E[6] & 0x7F
        if resupply and refilled(E, uid, a): ammo = rom[ut + 0xD]; fuel = rom[ut + 0x12]
        mod = r32(cob(a) + 0x40 + t * 4) - 0x08000000
        prim = rom[0x283F3C + t - 1] if dived else rom[0x283ABC + (t - 1) * 24 + S[0] - 1]
        sec = 0 if dived else rom[0x283CFC + (t - 1) * 24 + S[0] - 1]
        rmin, rmax = rom[ut + 0x10], rom[ut + 0x11]
        if rmax > 1:                                  # indirect: fires from where it stands, primary weapon only
            rmax += s8(rom[mod + 9])
            if not (ammo and prim): continue
            for y in range(H):
                for x in range(W):
                    if rmin <= abs(x - E[2]) + abs(y - E[3]) <= rmax: out[y][x] = 1
            continue
        if not (sec or (ammo and prim)) or rmax < 1: continue
        mp = min(fuel, rom[ut + 0xC] + s8(rom[mod + 7]))
        costs = r32(cob(a) + 0x34 + (weather_for(a) if olaf else weather) * 4) - 0x08000000
        mt = rom[ut + 0x60]
        dist = {(E[2], E[3]): 0}; pq = [(0, E[2], E[3])]
        while pq:
            d, x, y = heapq.heappop(pq)
            if d > dist[(x, y)]: continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < W and 0 <= ny < H): continue
                c = rom[costs + mt * 20 + ter[ny * W + nx]]
                if c == 255: continue
                o = vis[ny * W + nx]
                if o and team(army(o)) != team(a) and not (o == sid and not self_blocks): continue
                nd = d + c
                if nd > mp or nd >= dist.get((nx, ny), 999): continue
                dist[(nx, ny)] = nd; heapq.heappush(pq, (nd, nx, ny))
        for (x, y) in dist:
            o = vis[y * W + x]
            if o and o != uid and not (o == sid and not self_blocks): continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < W and 0 <= ny < H: out[ny][nx] = 1
    return out
