#!/usr/bin/env python3
"""Generate ETHDILITHIUM (main) fixtures: expanded keys and signature cases for the NIST and Keccak (EVM-tuned) variants.
Run with ETHDILITHIUM's own venv: <repo>/pythonref/myenv/bin/python gen_zknox_dilithium.py <ETHDILITHIUM repo> <wycheproof json> <out dir>
"""
import sys, json, subprocess, hashlib
repo, wyche, out = sys.argv[1:4]
sys.path.insert(0, repo + '/pythonref')
from dilithium_py.dilithium.default_parameters import Dilithium2 as D
from dilithium_py.shake.shake_wrapper import shake128, shake256
from dilithium_py.keccak_prng.keccak_prng_wrapper import Keccak256PRNG
from eth_abi import encode
import importlib.util
spec = importlib.util.spec_from_file_location('prep', repo + '/pythonref/prepare_pk_for_deployment.py')
src = open(repo + '/pythonref/prepare_pk_for_deployment.py').read().split("if sys.argv[1] == 'ETH':")[0]
ns = {}; exec(compile(src, 'prep', 'exec'), ns)
SENT = '11' * 20  # pointer sentinel, replaced by the runner

def expand(pk, xof, xof2):
    rho, t1 = D._unpack_pk(pk)
    A_hat = D._expand_matrix_from_seed(rho, _xof=xof2)
    tr = D._h(pk, 64, _xof=xof)
    t1 = t1.scale(1 << D.d).to_ntt()
    return ns['prepare_public_key_for_deployment'](A_hat.compact_256(32), tr.hex(), [r[0] for r in t1.compact_256(32)])

SEL = subprocess.check_output(['cast', 'sig', 'verify(bytes,bytes,bytes,bytes)']).decode().strip()[2:]
def payload(msg, sig):
    return '0x' + SEL + encode(['bytes', 'bytes', 'bytes', 'bytes'], [bytes.fromhex(SENT), msg, sig, b'']).hex()
def flip(b, i): b = bytearray(b); b[i] ^= 1; return bytes(b)

def build(name, scheme, variant, pk, msgsigs, xof, xof2):
    key = expand(pk, xof, xof2)
    open(f'{out}/{name}_key.hex', 'w').write(key.hex())
    cases = []
    for m, s in msgsigs[:15]:
        cases.append(dict(kind='valid', expected=True, target='POINTER_VERIFIER', msg='0x' + m.hex(), sig='0x' + s.hex(), payload=payload(m, s), expectedWord='0x' + '00' * 31 + '01'))
    m0, s0 = msgsigs[0]; m1, s1 = msgsigs[1]; m2, s2 = msgsigs[2]; m3, s3 = msgsigs[3]; m4, s4 = msgsigs[4]
    for m, s, k in ((m0, flip(s0, 100), 'tampered-sig'), (m0, flip(s0, 2000), 'tampered-sig'), (flip(m1, 0), s1, 'tampered-msg'), (flip(m2, 3), s2, 'tampered-msg'), (m3, flip(s3, 5), 'tampered-sig')):
        cases.append(dict(kind=k, expected=False, target='POINTER_VERIFIER', msg='0x' + m.hex(), sig='0x' + s.hex(), payload=payload(m, s), expectedWord='0x' + '00' * 31 + '01'))
    json.dump(dict(scheme=scheme, variant=variant, pointerSentinel='0x' + SENT, keyFile=f'{name}_key.hex', cases=cases), open(f'{out}/{name}.json', 'w'))
    print(name, 'key bytes', len(key), 'sig bytes', len(msgsigs[0][1]), 'cases', len(cases))

# NIST: standard FIPS 204 vectors (Wycheproof), same key as the Fireblocks run
w = json.load(open(wyche)); g = w['testGroups'][0]; pk = bytes.fromhex(g['publicKey'])
ms = [(bytes.fromhex(t['msg']), bytes.fromhex(t['sig'])) for t in g['tests'] if t['result'] == 'valid' and not t.get('ctx')][:15]
build('zknox_dilithium_nist', 'zknox-dilithium-nist', 'NIST', pk, ms, shake256, shake128)

# EVM-tuned (Keccak): throwaway key from a fixed seed, deterministic signatures
seed = hashlib.sha256(b'latch-pq ethdilithium test seed').digest()
pk2, sk2 = D.key_derive(seed, _xof=Keccak256PRNG, _xof2=Keccak256PRNG)
ms2 = []
for i in range(15):
    m = hashlib.sha256(b'latch-pq ethdilithium message %d' % i).digest()
    s = D.sign(sk2, m, deterministic=True, _xof=Keccak256PRNG, _xof2=Keccak256PRNG)
    assert D.verify(pk2, m, s, _xof=Keccak256PRNG, _xof2=Keccak256PRNG)
    ms2.append((m, s))
build('zknox_dilithium_eth', 'zknox-dilithium-eth', 'EVM-tuned (Keccak)', pk2, ms2, Keccak256PRNG, Keccak256PRNG)
