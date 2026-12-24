#!/usr/bin/env python3
"""Generate EPERVIER / ETHEPERVIER fixtures (Falcon with key recovery) with ETHFALCON's Python reference.
Run from <ETHFALCON>/pythonref with its venv: myenv/bin/python gen_zknox_epervier.py <out dir>
Uses the public test key embedded in upstream's generate_epervier_test_vectors.py (TEST VECTORS ONLY).
The expected recovered address is filled in later (fill_expected.py) by calling the deployed verifier once on the first valid case.
"""
import sys, json, hashlib, subprocess
sys.path.insert(0, '.')
src = open('generate_epervier_test_vectors.py').read().split('sk = EpervierSecretKey')[0]
ns = {}; exec(compile(src, 'gen', 'exec'), ns)
from falcon_epervier import EpervierPublicKey, EpervierSecretKey, HEAD_LEN, SALT_LEN, decompress
from keccak_prng import KeccakPRNG
from polyntt.poly import Poly
from polyntt.utils import inv_mod
from common import falcon_compact, q
from shake import SHAKE
from eth_abi import encode
out = sys.argv[1]; n = 512
sk = EpervierSecretKey(n, [ns['f'], ns['g'], ns['F'], ns['G']]); pk = EpervierPublicKey(n, sk.pk)
SEL = subprocess.check_output(['cast', 'sig', 'recover(bytes,bytes,uint256[],uint256[],uint256)']).decode().strip()[2:]
def flip(b, i): b = bytearray(b); b[i] ^= 1; return bytes(b)
for name, scheme, variant, XOF in (('zknox_epervier_nist', 'zknox-epervier-nist', 'NIST (SHAKE)', SHAKE), ('zknox_ethepervier', 'zknox-ethepervier', 'EVM-tuned (Keccak)', KeccakPRNG)):
    rng = SHAKE.new(b'latch-pq epervier ' + name.encode()); rng.flip()
    sigs = []
    for i in range(15):
        m = hashlib.sha256(b'latch-pq epervier message %d' % i).digest()
        sig = sk.sign(m, randombytes=rng.read, xof=XOF)
        salt = sig[HEAD_LEN:HEAD_LEN + SALT_LEN]
        s = decompress(sig[HEAD_LEN + SALT_LEN:-sk.n * 3], sk.sig_bytelen * 2 - HEAD_LEN - SALT_LEN, sk.n * 2)
        mid = len(s) // 2; s = [e % q for e in s]; s1, s2 = s[:mid], s[mid:]
        t = Poly(s2, q).ntt(); hint = 1
        for j in range(sk.n): hint = (hint * t[j]) % q
        hint = inv_mod(hint, q) % q
        assert sk.pk == pk.recover(m, sig, xof=XOF)
        sigs.append((m, salt, falcon_compact(s1), falcon_compact(s2), hint))
    def payload(m, salt, c1, c2, h): return '0x' + SEL + encode(['bytes', 'bytes', 'uint256[]', 'uint256[]', 'uint256'], [m, salt, c1, c2, h]).hex()
    cases = []
    for m, salt, c1, c2, h in sigs:
        cases.append(dict(kind='valid', expected=True, target='VERIFIER', msg='0x' + m.hex(), sig='0x' + salt.hex(), payload=payload(m, salt, c1, c2, h), expectedWord='EXPECTED'))
    m0, salt0, c10, c20, h0 = sigs[0]; m1, salt1, c11, c21, h1 = sigs[1]; m2, salt2, c12, c22, h2 = sigs[2]
    bad1 = list(c10); bad1[3] ^= 1
    for m, salt, c1, c2, h, k in ((flip(m0, 0), salt0, c10, c20, h0, 'tampered-msg'), (m0, flip(salt0, 3), c10, c20, h0, 'tampered-salt'), (m1, salt1, bad1 if False else list(c11)[:3] + [c11[3] ^ 1] + list(c11)[4:], c21, h1, 'tampered-s1'), (m2, salt2, c12, c22, (h2 + 1) % q, 'tampered-hint'), (flip(m1, 5), salt1, c11, c21, h1, 'tampered-msg')):
        cases.append(dict(kind=k, expected=False, target='VERIFIER', msg='0x' + m.hex(), sig='0x' + salt.hex(), payload=payload(m, salt, c1, c2, h), expectedWord='EXPECTED'))
    json.dump(dict(scheme=scheme, variant=variant, cases=cases), open(f'{out}/{name}.json', 'w'))
    print(name, len(cases))
