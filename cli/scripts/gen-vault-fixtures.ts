// Generates the real ML-DSA-44 signatures used by the Foundry tests (test/LatchVault.t.sol).
// The keys come from fixed, PUBLIC seeds: they are test keys, never to hold value. Run: npx tsx scripts/gen-vault-fixtures.ts
import { writeFileSync } from 'node:fs';
import { ml_dsa44 } from '@noble/post-quantum/ml-dsa.js';
import { keccak256, type Address, type Hex } from 'viem';
import { bytesToHex, hexToBytes } from '../src/util.ts';
import { prepareBlob } from '../src/blob.ts';
import { ACTION_ROTATE, ACTION_WITHDRAW, rotateParams, vaultDigest, withdrawParams } from '../src/digest.ts';

const out = new URL('../../test/fixtures/', import.meta.url).pathname;
const CHAIN = 84532n;
const VAULT = '0x1a7c400000000000000000000000000000000001' as Address;
const OTHER_VAULT = '0x1a7c400000000000000000000000000000000002' as Address;
const TOKEN = '0x7000000000000000000000000000000000000001' as Address;
const RECIPIENT = '0x00000000000000000000000000000000000be00f' as Address;
const POINTER1 = '0x00000000000000000000000000000000000b10b1' as Address;
const POINTER2 = '0x00000000000000000000000000000000000b10b2' as Address;
const ATTACKER = '0xa77ac4e7a77ac4e7a77ac4e7a77ac4e7a77ac4e7' as Address;
const ZERO = '0x0000000000000000000000000000000000000000' as Address;
const DEADLINE = 2_000_000_000n;
const seed = (b: number) => new Uint8Array(32).fill(b);
const k1 = ml_dsa44.keygen(seed(0x11));
const k2 = ml_dsa44.keygen(seed(0x22));
const k3 = ml_dsa44.keygen(seed(0x33));
writeFileSync(out + 'key1.blob.hex', bytesToHex(prepareBlob(k1.publicKey)).slice(2));
writeFileSync(out + 'key2.blob.hex', bytesToHex(prepareBlob(k2.publicKey)).slice(2));

const sig = (sk: Uint8Array, chainId: bigint, vault: Address, action: Hex, params: Hex, nonce: bigint) => {
  const d = vaultDigest({ chainId, vault, action, params, nonce, deadline: DEADLINE });
  return { digest: d, signature: bytesToHex(ml_dsa44.sign(hexToBytes(d), sk)) };
};
const W = (token: Address, to: Address, amt: bigint) => withdrawParams(token, to, amt);
const ETH1 = 10n ** 18n;
const fx = {
  chainId: Number(CHAIN), vault: VAULT, otherVault: OTHER_VAULT, token: TOKEN, recipient: RECIPIENT, pointer1: POINTER1, pointer2: POINTER2,
  attacker: ATTACKER, deadline: Number(DEADLINE), tokenAmount: '1000', ethAmount: ETH1.toString(),
  publicKeyHash1: keccak256(k1.publicKey), publicKeyHash2: keccak256(k2.publicKey),
  withdrawEth: sig(k1.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(ZERO, RECIPIENT, ETH1), 0n),
  withdrawToken: sig(k1.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(TOKEN, RECIPIENT, 1000n), 0n),
  rotate: sig(k1.secretKey, CHAIN, VAULT, ACTION_ROTATE, rotateParams(POINTER2), 0n),
  withdrawAfterRotationNewKey: sig(k2.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(ZERO, RECIPIENT, ETH1), 1n),
  withdrawAfterRotationOldKey: sig(k1.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(ZERO, RECIPIENT, ETH1), 1n),
  otherChain: sig(k1.secretKey, 1n, VAULT, ACTION_WITHDRAW, W(ZERO, RECIPIENT, ETH1), 0n),
  otherVaultAddress: sig(k1.secretKey, CHAIN, OTHER_VAULT, ACTION_WITHDRAW, W(ZERO, RECIPIENT, ETH1), 0n),
  wrongKey: sig(k3.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(ZERO, RECIPIENT, ETH1), 0n),
  attackerEth: sig(k1.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(ZERO, ATTACKER, ETH1), 0n),
  attackerToken: sig(k1.secretKey, CHAIN, VAULT, ACTION_WITHDRAW, W(ATTACKER, RECIPIENT, 1n), 0n),
};
writeFileSync(out + 'vault.json', JSON.stringify(fx, null, 2) + '\n');
console.log('written', Object.keys(fx).length, 'fields');
