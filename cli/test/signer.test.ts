import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, mkdtempSync, rmSync, existsSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { ml_dsa44 } from '@noble/post-quantum/ml-dsa.js';
import { keccak256 } from 'viem';
import { hexToBytes, bytesToHex } from '../src/util.ts';
import { createKeystore, openKeystore, insideGitRepo } from '../src/keystore.ts';
import { prepareBlob } from '../src/blob.ts';
import { ACTION_ROTATE, ACTION_WITHDRAW, rotateParams, vaultDigest, withdrawParams } from '../src/digest.ts';

const root = new URL('../../', import.meta.url).pathname;
const fx = JSON.parse(readFileSync(root + 'test/fixtures/vault.json', 'utf8'));
const ZERO = '0x0000000000000000000000000000000000000000';

test('TypeScript digests equal the ones the Solidity tests verify on-chain (cross-language check)', () => {
  const base = { chainId: BigInt(fx.chainId), vault: fx.vault, nonce: 0n, deadline: BigInt(fx.deadline) };
  assert.equal(vaultDigest({ ...base, action: ACTION_WITHDRAW, params: withdrawParams(ZERO, fx.recipient, BigInt(fx.ethAmount)) }), fx.withdrawEth.digest);
  assert.equal(vaultDigest({ ...base, action: ACTION_WITHDRAW, params: withdrawParams(fx.token, fx.recipient, 1000n) }), fx.withdrawToken.digest);
  assert.equal(vaultDigest({ ...base, action: ACTION_ROTATE, params: rotateParams(fx.pointer2) }), fx.rotate.digest);
});

test('fixture signatures verify under the fixture keys (pure mode, empty context) and not under another key', () => {
  const k1 = ml_dsa44.keygen(new Uint8Array(32).fill(0x11));
  const k3 = ml_dsa44.keygen(new Uint8Array(32).fill(0x33));
  assert.equal(keccak256(k1.publicKey), fx.publicKeyHash1);
  for (const n of ['withdrawEth', 'withdrawToken', 'rotate']) {
    const sig = hexToBytes(fx[n].signature);
    assert.equal(sig.length, 2420);
    assert.ok(ml_dsa44.verify(sig, hexToBytes(fx[n].digest), k1.publicKey), n);
    assert.ok(!ml_dsa44.verify(sig, hexToBytes(fx[n].digest), k3.publicKey), n + ' under wrong key');
  }
});

test('keystore: round trip, wrong passphrase, permissions, no overwrite, refuses to live inside a git work tree', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'latch-'));
  try {
    const file = join(dir, 'k.json');
    const seed = new Uint8Array(32).fill(9);
    const { publicKey } = await createKeystore(file, 'correct horse battery staple', seed);
    assert.equal(statSync(file).mode & 0o777, 0o600);
    const opened = await openKeystore(file, 'correct horse battery staple');
    assert.deepEqual(opened.publicKey, publicKey);
    const text = readFileSync(file, 'utf8');
    assert.ok(!text.includes(bytesToHex(seed).slice(2)), 'seed must not appear in the file');
    assert.ok(!text.includes(bytesToHex(opened.secretKey).slice(2, 80)), 'secret key must not appear in the file');
    await assert.rejects(openKeystore(file, 'wrong passphrase!!'), /wrong passphrase/);
    await assert.rejects(createKeystore(file, 'correct horse battery staple'), /refusing to overwrite/);
    // --force keeps the old file under another name instead of destroying it
    const before = readFileSync(file, 'utf8');
    const replaced = await createKeystore(file, 'another long passphrase', undefined, true);
    assert.equal(replaced.moved.length, 1);
    assert.equal(readFileSync(replaced.moved[0], 'utf8'), before);
    assert.notEqual(readFileSync(file, 'utf8'), before);
    // a sign/verify cycle with the re-opened key
    const msg = new Uint8Array(32).fill(1);
    assert.ok(ml_dsa44.verify(ml_dsa44.sign(msg, opened.secretKey), msg, publicKey));
    assert.ok(insideGitRepo(join(root, 'x.json')));
    await assert.rejects(createKeystore(join(root, 'cli', 'should-not-exist.json'), 'correct horse battery staple'), /git work tree/);
    assert.ok(!existsSync(join(root, 'cli', 'should-not-exist.json')));
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('the prepared blob of a keystore key has the codehash the vault pointer must have', async () => {
  const k = ml_dsa44.keygen(new Uint8Array(32).fill(0x11));
  const blob = prepareBlob(k.publicKey);
  assert.equal(keccak256(blob), keccak256(readFileSyncHex(root + 'test/fixtures/key1.blob.hex')));
});

function readFileSyncHex(p: string) {
  return hexToBytes(readFileSync(p, 'utf8'));
}
