// Interoperability check: the signer and the on-chain Fireblocks verifier must agree, and both must agree with the known-answer vectors.
// KATs: Wycheproof ML-DSA-44 verify vectors (FIPS 204 pure mode, empty context) kept in bench/fixtures/fireblocks.json; the same
// vectors are the ones the on-chain verifier is exercised with in the benchmark. Nothing is sent: eth_call with the key blob injected
// through a state override.
import { readFileSync } from 'node:fs';
import { keccak256, type Address, type Hex } from 'viem';
import { ml_dsa44 } from '@noble/post-quantum/ml-dsa.js';
import { bytesToHex, hexToBytes } from './util.ts';
import { prepareBlob } from './blob.ts';
import { verifyOnchain } from './chain.ts';

const root = new URL('../../', import.meta.url).pathname;
const POINTER = '0x00000000000000000000000000000000000b10b0' as Address; // arbitrary address that only exists in the eth_call override

export async function interop(rpc: string, verifier: Address): Promise<boolean> {
  let failures = 0;
  const check = (name: string, ok: boolean) => {
    console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`);
    if (!ok) failures++;
  };
  const fx = JSON.parse(readFileSync(root + 'bench/fixtures/fireblocks.json', 'utf8'));
  const pk = hexToBytes(fx.publicKey);
  const blob = bytesToHex(prepareBlob(pk));
  console.log(`verifier ${verifier}; Wycheproof key blob codehash ${keccak256(blob)}`);
  // 1. known-answer vectors: library vs expected
  let n = 0;
  for (const c of fx.cases) {
    const lib = ml_dsa44.verify(hexToBytes(c.sig), hexToBytes(c.msg), pk);
    check(`KAT ${c.kind} (tc ${c.tc}): @noble/post-quantum ${lib ? 'accepts' : 'rejects'}, expected ${c.expected ? 'accept' : 'reject'}`, lib === c.expected);
    n++;
  }
  // 2. known-answer vectors: on-chain verifier vs expected
  for (const c of fx.cases) {
    const on = await verifyOnchain(rpc, verifier, POINTER, c.msg as Hex, c.sig as Hex, blob);
    check(`KAT ${c.kind} (tc ${c.tc}): on-chain verifier ${on ? 'accepts' : 'rejects'}`, on === c.expected);
  }
  // 3. our signer's output against the on-chain verifier, fresh key, several message lengths
  const { secretKey, publicKey } = ml_dsa44.keygen(new Uint8Array(32).fill(0x5a));
  const myBlob = bytesToHex(prepareBlob(publicKey));
  for (const len of [0, 32, 100]) {
    const msg = bytesToHex(new Uint8Array(len).map((_, i) => (i * 7 + len) & 0xff));
    const sig = bytesToHex(ml_dsa44.sign(hexToBytes(msg), secretKey));
    const ok = await verifyOnchain(rpc, verifier, POINTER, msg, sig, myBlob);
    const bad = await verifyOnchain(rpc, verifier, POINTER, (msg + '00') as Hex, sig, myBlob);
    check(`own signature, ${len}-byte message: on-chain accepts valid`, ok);
    check(`own signature, ${len}-byte message: on-chain rejects altered message`, !bad);
  }
  console.log(failures ? `\n${failures} FAILED of ${n * 2 + 6} checks` : `\nall ${n * 2 + 6} checks passed`);
  return failures === 0;
}
