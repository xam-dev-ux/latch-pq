#!/usr/bin/env python3
"""Check the bimodal gas of the SHAKE (NIST) Falcon/EPERVIER verifiers against the number of SHAKE256 blocks that hash-to-point needs.
Falcon hash-to-point: SHAKE256(salt || msg), 16-bit big-endian samples, accept if < 5q = 61445, until 512 coefficients.
blocks = ceil(bytes consumed / 136). Independent of the contract: it predicts which gas mode each case should fall in."""
import json, csv, hashlib, math, sys
NET = sys.argv[1] if len(sys.argv) > 1 else 'sepolia'   # sepolia | mainnet
def blocks(salt, msg):
    d = hashlib.shake_256(salt + msg).digest(2000); got = i = 0
    while got < 512:
        v = int.from_bytes(d[i:i + 2], 'big'); i += 2; got += v < 61445
    return math.ceil(i / 136)
for fx in ('zknox_falcon_nist', 'zknox_epervier_nist'):
    cases = json.load(open(f'bench/fixtures/{fx}.json'))['cases']; rows = list(csv.DictReader(open(f'bench/results/{fx}_sepolia.csv' if NET == 'sepolia' else f'bench/results/mainnet/{fx}_mainnet.csv')))
    cases = [cases[int(r['case'])] for r in rows]
    pts = [(blocks(bytes.fromhex(c['sig'][2:]), bytes.fromhex(c['msg'][2:])), int(r['verify_gas']), r['kind']) for c, r in zip(cases, rows) if r['kind'] != 'tampered-hint']
    print(NET, fx, f'({len(pts)} cases; the wrong-hint case reverts early and is excluded)')
    by = {}
    for b, g, k in pts: by.setdefault(b, []).append(g)
    for b in sorted(by): print(f'  blocks={b}: n={len(by[b])}  gas {min(by[b]):,} .. {max(by[b]):,}')
    lo, hi = min(by), max(by)
    print(f'  ranges overlap: {max(by[lo]) >= min(by[hi])};  mean gap {sum(by[hi])//len(by[hi]) - sum(by[lo])//len(by[lo]):,} gas per extra 136-byte block')
