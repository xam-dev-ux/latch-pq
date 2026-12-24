#!/usr/bin/env python3
"""Generate ETHFALCON fixtures (Falcon-512 NIST variant and EVM-tuned ETHFALCON, same key) with ETHFALCON's own Python reference.
Run with its venv from <ETHFALCON>/pythonref:  myenv/bin/python gen_zknox_falcon.py <out dir>
Key is derived from a fixed throwaway seed; signing is deterministic.
"""
import sys, json, hashlib, subprocess
sys.path.insert(0, '.')
from eth_abi import encode
from falcon import HEAD_LEN, SALT_LEN, PublicKey, SecretKey, decompress
from shake import SHAKE
from ntrugen import ntru_gen
from keccak_prng import KeccakPRNG
from common import falcon_compact, q
from polyntt.poly import Poly
out = sys.argv[1]
SEL = subprocess.check_output(['cast', 'sig', 'verify(bytes,bytes,uint256[],uint256[])']).decode().strip()[2:]
seed = hashlib.sha256(b'latch-pq falcon test seed').digest()
prng = SHAKE.new(seed); prng.flip()
f, g, F, G = ntru_gen(512, randombytes=prng.read)
sk = SecretKey(512, [f, g, F, G]); pk = PublicKey(512, sk.h)
ntth = falcon_compact(Poly(sk.h, q).ntt())
open(f'{out}/zknox_falcon_key.json', 'w').write(json.dumps({'ntth': [hex(x) for x in ntth], 'pk_bytes_compact': 32 * 32}))

def sign(msg, xof, i):
    p = SHAKE.new(seed + b'_sign%d' % i); p.flip()
    sig = sk.sign(msg, randombytes=p.read, xof=xof)
    assert pk.verify(msg, sig, xof=xof)
    salt = sig[HEAD_LEN:HEAD_LEN + SALT_LEN]
    s2 = [e % q for e in decompress(sig[HEAD_LEN + SALT_LEN:], sk.sig_bytelen - HEAD_LEN - SALT_LEN, sk.n)]
    return salt, falcon_compact(s2)

def payload(msg, salt, s2): return '0x' + SEL + encode(['bytes', 'bytes', 'uint256[]', 'uint256[]'], [msg, salt, s2, ntth]).hex()
def flip(b, i): b = bytearray(b); b[i] ^= 1; return bytes(b)

for name, scheme, variant, xof, target in (('zknox_falcon_nist', 'zknox-falcon512-nist', 'NIST', SHAKE, 'ZKNOX_falcon'), ('zknox_ethfalcon', 'zknox-ethfalcon', 'EVM-tuned (Keccak)', KeccakPRNG, 'ZKNOX_ethfalcon')):
    sigs = []
    for i in range(15):
        m = hashlib.sha256(b'latch-pq falcon message %d' % i).digest()
        sigs.append((m,) + sign(m, xof, i))
    cases = []
    for m, salt, s2 in sigs:
        cases.append(dict(kind='valid', expected=True, target='VERIFIER', msg='0x' + m.hex(), sig='0x' + salt.hex(), payload=payload(m, salt, s2), expectedWord='0x' + '00' * 31 + '01'))
    m0, salt0, s20 = sigs[0]; m1, salt1, s21 = sigs[1]; m2, salt2, s22 = sigs[2]
    s2bad = list(s20); s2bad[7] = (s2bad[7] ^ 1) % (1 << 256)
    for m, salt, s2, k in ((m0, flip(salt0, 3), s20, 'tampered-salt'), (m0, salt0, s2bad, 'tampered-s2'), (flip(m1, 0), salt1, s21, 'tampered-msg'), (flip(m2, 5), salt2, s22, 'tampered-msg'), (m1, flip(salt1, 20), s21, 'tampered-salt')):
        cases.append(dict(kind=k, expected=False, target='VERIFIER', msg='0x' + m.hex(), sig='0x' + salt.hex(), payload=payload(m, salt, s2), expectedWord='0x' + '00' * 31 + '01'))
    json.dump(dict(scheme=scheme, variant=variant, contract=target, cases=cases), open(f'{out}/{name}.json', 'w'))
    print(name, len(cases))
