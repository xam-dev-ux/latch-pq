#!/usr/bin/env node
// latch: signer for LatchVault. EXPERIMENTAL and UNAUDITED (including @noble/post-quantum and the on-chain verifier).
// ML-DSA-44, FIPS 204 pure mode, empty context. The secret key never leaves the encrypted keystore and is never printed.
import { parseArgs } from 'node:util';
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { encodeFunctionData, getAddress, keccak256, type Address, type Hex } from 'viem';
import { ml_dsa44 } from '@noble/post-quantum/ml-dsa.js';
import { bytesToHex, hexToBytes } from './util.ts';
import { BLOB_SIZE, dataContractInitCode, prepareBlob } from './blob.ts';
import { createKeystore, guardExisting, openKeystore, readPassphrase } from './keystore.ts';
import { ACTION_ROTATE, ACTION_WITHDRAW, rotateParams, vaultDigest, withdrawParams } from './digest.ts';
import { client, onchainDigest, vaultAbi, vaultState, verifyOnchain } from './chain.ts';

const USAGE = `latch <command> [options]    (experimental, unaudited; ML-DSA-44 FIPS 204 pure mode, empty context)

  keygen        --out FILE [--force] [--print-public-key]         new key, encrypted with a passphrase (scrypt + AES-GCM), outside the repo;
                                                          writes FILE.pub.hex and FILE.blob.hex (public data), prints the public key hash
  blob          --pk-file FILE [--out FILE]               prepared 20,545-byte key blob for a public key
  deploy-key    --blob-file FILE --rpc URL [--force] [--print]    deploys the blob as a data contract (cast send --create --account speedrun)
  sign-withdraw --keystore FILE --vault ADDR --to ADDR --amount WEI [--token ADDR] (--deadline TS | --ttl SECONDS) --rpc URL
  sign-rotate   --keystore FILE --vault ADDR --new-pointer ADDR --new-pk-file FILE (--deadline TS | --ttl SECONDS) --rpc URL
  submit        --vault ADDR --calldata HEX --rpc URL [--print]   sends through the Foundry keystore account "speedrun" (password asked by cast)
  interop       --rpc URL --verifier ADDR                 KATs + signer/verifier agreement, offline and against the deployed verifier (eth_call only)

Passphrase: hidden prompt on the terminal, or LATCH_PASSPHRASE for non-interactive use.`;

const need = (v: string | undefined, name: string): string => {
  if (!v) throw new Error(`missing --${name}`);
  return v;
};
const addr = (v: string | undefined, name: string): Address => getAddress(need(v, name));

async function deadlineOf(values: Record<string, unknown>, rpc: string): Promise<bigint> {
  if (values.deadline) return BigInt(values.deadline as string);
  if (!values.ttl) throw new Error('give --deadline or --ttl');
  const b = await client(rpc).getBlock();
  return b.timestamp + BigInt(values.ttl as string);
}

function sign(secretKey: Uint8Array, digest: Hex): Hex {
  return bytesToHex(ml_dsa44.sign(hexToBytes(digest), secretKey)); // pure mode, empty context (library defaults)
}

/** Account arguments for `cast send`: the Foundry keystore account "speedrun" unless LATCH_SENDER_ARGS overrides it (local testing with an unlocked anvil account). */
const senderArgs = (): string[] => (process.env.LATCH_SENDER_ARGS ? process.env.LATCH_SENDER_ARGS.split(' ') : ['--account', 'speedrun']);

const castCmd = (args: string[]) => `cast ${args.map((a) => (/^[\w./:=@+-]+$/.test(a) ? a : `'${a}'`)).join(' ')}`;

async function main() {
  const [cmd, ...rest] = process.argv.slice(2);
  const strings = ['out', 'pk-file', 'blob-file', 'rpc', 'keystore', 'vault', 'to', 'amount', 'token', 'deadline', 'ttl', 'new-pointer', 'new-pk-file', 'calldata', 'verifier'];
  const { values } = parseArgs({
    args: rest,
    allowPositionals: false,
    options: {
      ...Object.fromEntries(strings.map((k) => [k, { type: 'string' as const }])),
      print: { type: 'boolean' as const },
      force: { type: 'boolean' as const },
      'print-public-key': { type: 'boolean' as const },
    },
  });
  const v = values as Record<string, string | undefined> & { print?: boolean; force?: boolean; 'print-public-key'?: boolean };
  switch (cmd) {
    case 'keygen': {
      const out = resolve(need(v.out, 'out'));
      if (!v.force) guardExisting(out, false); // fail before asking for a passphrase; --force below is the only way past an existing keystore
      const pass = await readPassphrase('New passphrase (min 12 characters): ', true);
      const { publicKey, moved } = await createKeystore(out, pass, undefined, Boolean(v.force));
      if (moved.length) console.error(`kept the previous key files as: ${moved.join(', ')}`);
      writeFileSync(`${out}.pub.hex`, bytesToHex(publicKey) + '\n');
      const blob = prepareBlob(publicKey);
      writeFileSync(`${out}.blob.hex`, bytesToHex(blob).slice(2) + '\n');
      console.log(JSON.stringify({ keystore: out, publicKeyKeccak: keccak256(publicKey), blobCodehash: keccak256(blob), blobBytes: blob.length, publicKeyFile: `${out}.pub.hex`, blobFile: `${out}.blob.hex` }, null, 2));
      if (v['print-public-key']) console.log(bytesToHex(publicKey));
      return;
    }
    case 'blob': {
      const blob = prepareBlob(hexToBytes(readFileSync(need(v['pk-file'], 'pk-file'), 'utf8')));
      const hex = bytesToHex(blob).slice(2);
      if (v.out) writeFileSync(v.out, hex + '\n');
      else console.log(hex);
      return;
    }
    case 'deploy-key': {
      const blob = hexToBytes(readFileSync(need(v['blob-file'], 'blob-file'), 'utf8'));
      if (blob.length !== BLOB_SIZE) throw new Error(`blob must be ${BLOB_SIZE} bytes, got ${blob.length}`);
      const rpc = need(v.rpc, 'rpc');
      // one pointer per key and chain: a record next to the blob file stops a second deployment unless --force
      const record = `${resolve(v['blob-file']!)}.deployed-${await client(rpc).getChainId()}.json`;
      if (existsSync(record) && !v.force && !v.print) throw new Error(`this key already has a pointer on this chain (${record}); deploying again wastes gas and orphans the first one. Use --force only if you are sure`);
      const args = ['send', '--rpc-url', rpc, ...senderArgs(), '--json', '--create', bytesToHex(dataContractInitCode(blob))]; // --create must come last
      if (v.print) return console.log(castCmd(args).replace(/--create 0x[0-9a-f]+/, '--create <initcode>'), '\n(codehash of the deployed pointer must be', keccak256(blob) + ')');
      const r = spawnSync('cast', args, { stdio: ['inherit', 'pipe', 'inherit'], encoding: 'utf8' });
      if (r.status !== 0) throw new Error('cast send failed');
      const receipt = JSON.parse(r.stdout);
      const pointer = receipt.contractAddress as Address;
      const code = await client(rpc).getCode({ address: pointer });
      if (receipt.status !== '0x1' || !code || keccak256(code) !== keccak256(blob)) throw new Error(`deployed code at ${pointer} does not match the blob; do not use it`);
      const info = { pointer, transactionHash: receipt.transactionHash, codehash: keccak256(blob), gasUsed: receipt.gasUsed };
      writeFileSync(record, JSON.stringify(info, null, 2) + '\n');
      console.log(JSON.stringify(info, null, 2));
      return;
    }
    case 'sign-withdraw':
    case 'sign-rotate': {
      const rpc = need(v.rpc, 'rpc');
      const vault = addr(v.vault, 'vault');
      const st = await vaultState(rpc, vault);
      const deadline = await deadlineOf(v, rpc);
      const rotate = cmd === 'sign-rotate';
      let action: Hex, params: Hex, newPointer: Address | undefined;
      if (rotate) {
        newPointer = addr(v['new-pointer'], 'new-pointer');
        // refuse to sign a rotation to a blob that is not the prepared form of the stated new public key
        const expected = keccak256(prepareBlob(hexToBytes(readFileSync(need(v['new-pk-file'], 'new-pk-file'), 'utf8'))));
        const code = await client(rpc).getCode({ address: newPointer });
        if (!code || keccak256(code) !== expected) throw new Error(`code at ${newPointer} is not the prepared blob of the given new public key (expected codehash ${expected}); not signing`);
        action = ACTION_ROTATE;
        params = rotateParams(newPointer);
      } else {
        action = ACTION_WITHDRAW;
        params = withdrawParams(v.token ? getAddress(v.token) : '0x0000000000000000000000000000000000000000', addr(v.to, 'to'), BigInt(need(v.amount, 'amount')));
      }
      const digest = vaultDigest({ chainId: st.chainId, vault, action, params, nonce: st.nonce, deadline });
      const chainDigest = await onchainDigest(rpc, vault, action, params, deadline);
      if (chainDigest !== digest) throw new Error(`digest mismatch: local ${digest}, vault ${chainDigest}; not signing`);
      const pass = await readPassphrase('Passphrase: ');
      const { secretKey, publicKey } = await openKeystore(resolve(need(v.keystore, 'keystore')), pass);
      const code = await client(rpc).getCode({ address: st.pointer });
      if (!code || keccak256(code) !== keccak256(prepareBlob(publicKey))) throw new Error('this keystore is not the key that currently controls the vault; not signing');
      const signature = sign(secretKey, digest);
      if (!(await verifyOnchain(rpc, st.verifier, st.pointer, digest, signature))) throw new Error('the on-chain verifier rejects this signature; not outputting it');
      const calldata = rotate
        ? encodeFunctionData({ abi: vaultAbi, functionName: 'rotateKey', args: [newPointer!, deadline, signature] })
        : encodeFunctionData({ abi: vaultAbi, functionName: 'withdraw', args: [(v.token ? getAddress(v.token) : '0x0000000000000000000000000000000000000000') as Address, addr(v.to, 'to'), BigInt(v.amount!), deadline, signature] });
      console.log(JSON.stringify({ vault, chainId: String(st.chainId), nonce: String(st.nonce), deadline: String(deadline), action: rotate ? 'rotateKey' : 'withdraw', digest, signature, calldata }, null, 2));
      return;
    }
    case 'submit': {
      const args = ['send', addr(v.vault, 'vault'), '--data', need(v.calldata, 'calldata'), '--rpc-url', need(v.rpc, 'rpc'), ...senderArgs(), '--json'];
      if (v.print) return console.log(castCmd(args));
      const r = spawnSync('cast', args, { stdio: ['inherit', 'pipe', 'inherit'], encoding: 'utf8' });
      if (r.status !== 0) throw new Error('cast send failed');
      const receipt = JSON.parse(r.stdout);
      console.log(JSON.stringify({ transactionHash: receipt.transactionHash, status: receipt.status === '0x1' ? 'success' : 'failed', gasUsed: receipt.gasUsed, blockNumber: receipt.blockNumber }, null, 2));
      if (receipt.status !== '0x1') process.exitCode = 1;
      return;
    }
    case 'interop': {
      const { interop } = await import('./interop.ts');
      const ok = await interop(need(v.rpc, 'rpc'), addr(v.verifier, 'verifier'));
      process.exitCode = ok ? 0 : 1;
      return;
    }
    default:
      console.log(USAGE);
      process.exitCode = cmd ? 1 : 0;
  }
}

main().catch((e) => {
  console.error(`error: ${e instanceof Error ? e.message : e}`);
  process.exit(1);
});
