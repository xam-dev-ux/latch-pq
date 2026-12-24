import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ml_dsa44 } from '@noble/post-quantum/ml-dsa.js';
import { bytesToHex, hexToBytes } from '../src/util.ts';
import { prepareBlob, BLOB_SIZE } from '../src/blob.ts';

const root = new URL('../../', import.meta.url).pathname;

test('prepared blob equals Fireblocks prepare.py output for the Wycheproof key', () => {
  const fx = JSON.parse(readFileSync(root + 'bench/fixtures/fireblocks.json', 'utf8'));
  const expected = readFileSync(root + 'bench/fixtures/fireblocks_blob.hex', 'utf8').trim();
  const blob = prepareBlob(hexToBytes(fx.publicKey));
  assert.equal(blob.length, BLOB_SIZE);
  assert.equal(bytesToHex(blob).slice(2), expected.replace(/^0x/, ''));
});

test('prepared blob is deterministic and 20,545 bytes for a fresh key', () => {
  const { publicKey } = ml_dsa44.keygen(new Uint8Array(32).fill(7));
  const a = prepareBlob(publicKey);
  assert.equal(a.length, BLOB_SIZE);
  assert.deepEqual(a, prepareBlob(publicKey));
});
