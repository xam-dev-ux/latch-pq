// Port of Fireblocks' prepare/prepare.py: standard 1,312-byte ML-DSA-44 public key -> the 20,545-byte "prepared" key blob that the
// on-chain MLDSA44Verifier reads from a data contract. Checked byte-for-byte against prepare.py's output in test/blob.test.ts.
import { shake128, shake256 } from '@noble/hashes/sha3.js';

const Q = 8380417;
const N = 256;
const D = 13;
const ZETA = 1753;
export const PK_SIZE = 1312;
export const BLOB_SIZE = 20545;

const mulmod = (a: number, b: number): number => Number((BigInt(a) * BigInt(b)) % BigInt(Q));
const powmod = (b: number, e: number): number => {
  let r = 1;
  let x = b % Q;
  for (let k = e; k > 0; k >>= 1) {
    if (k & 1) r = mulmod(r, x);
    x = mulmod(x, x);
  }
  return r;
};
const brv8 = (i: number): number => parseInt(i.toString(2).padStart(8, '0').split('').reverse().join(''), 2);
const ZETAS = Array.from({ length: 256 }, (_, i) => powmod(ZETA, brv8(i)));

/** FIPS 204 Algorithm 41 (NTT), standard coefficient order. */
function ntt(a: number[]): number[] {
  const w = a.slice();
  let m = 0;
  for (let len = 128; len >= 1; len >>= 1) {
    for (let start = 0; start < N; start += 2 * len) {
      const z = ZETAS[++m];
      for (let j = start; j < start + len; j++) {
        const t = mulmod(z, w[j + len]);
        w[j + len] = (w[j] - t + Q) % Q;
        w[j] = (w[j] + t) % Q;
      }
    }
  }
  return w;
}

/** FIPS 204 Algorithm 30 (RejNTTPoly). */
function rejNttPoly(seed: Uint8Array): number[] {
  let want = 3 * N + 96;
  for (;;) {
    const buf = shake128(seed, { dkLen: want });
    const out: number[] = [];
    for (let i = 0; i + 3 <= buf.length && out.length < N; i += 3) {
      const v = buf[i] | (buf[i + 1] << 8) | ((buf[i + 2] & 0x7f) << 16);
      if (v < Q) out.push(v);
    }
    if (out.length === N) return out;
    want *= 2;
  }
}

/** 32 words of 8 x 32-bit coefficient fields (coefficient 8w+s at bit 32*s), serialised big-endian. */
function compact32(c: number[]): Uint8Array {
  const out = new Uint8Array(32 * 32);
  for (let w = 0; w < 32; w++) {
    let word = 0n;
    for (let s = 0; s < 8; s++) word |= BigInt(c[8 * w + s]) << BigInt(32 * s);
    for (let b = 31; b >= 0; b--) {
      out[w * 32 + b] = Number(word & 0xffn);
      word >>= 8n;
    }
  }
  return out;
}

/** Builds the prepared blob for a standard FIPS 204 ML-DSA-44 public key (rho || t1, 1,312 bytes). */
export function prepareBlob(pk: Uint8Array): Uint8Array {
  if (pk.length !== PK_SIZE) throw new Error(`ML-DSA-44 public key must be ${PK_SIZE} bytes, got ${pk.length}`);
  const rho = pk.slice(0, 32);
  const t1: number[][] = [];
  for (let k = 0; k < 4; k++) {
    const chunk = pk.slice(32 + 320 * k, 32 + 320 * (k + 1));
    let bits = 0n;
    for (let i = chunk.length - 1; i >= 0; i--) bits = (bits << 8n) | BigInt(chunk[i]);
    t1.push(Array.from({ length: N }, (_, i) => Number((bits >> BigInt(10 * i)) & 0x3ffn)));
  }
  const parts: Uint8Array[] = [new Uint8Array([0]), shake256(pk, { dkLen: 64 })];
  for (let i = 0; i < 4; i++) parts.push(compact32(ntt(t1[i].map((c) => (c * (1 << D)) % Q))));
  for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) parts.push(compact32(rejNttPoly(new Uint8Array([...rho, j, i]))));
  const blob = new Uint8Array(BLOB_SIZE);
  let off = 0;
  for (const p of parts) {
    blob.set(p, off);
    off += p.length;
  }
  if (off !== BLOB_SIZE) throw new Error(`blob size ${off} != ${BLOB_SIZE}`);
  return blob;
}

/** Init code that deploys `blob` verbatim as contract code (the 14-byte stub of Fireblocks' DeployBase.deployDataContract). */
export function dataContractInitCode(blob: Uint8Array): Uint8Array {
  const len = blob.length;
  const head = [0x61, len >> 8, len & 0xff, 0x60, 0x0e, 0x60, 0x00, 0x39, 0x61, len >> 8, len & 0xff, 0x60, 0x00, 0xf3];
  const out = new Uint8Array(head.length + len);
  out.set(head, 0);
  out.set(blob, head.length);
  return out;
}
