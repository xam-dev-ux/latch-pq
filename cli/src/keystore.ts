// Encrypted seed file: scrypt (N=2^17, r=8, p=1) -> AES-256-GCM. The ML-DSA-44 secret key is re-derived from the 32-byte seed.
import { createCipheriv, createDecipheriv, randomBytes, scrypt } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync, chmodSync, renameSync } from 'node:fs';
import { dirname, resolve, parse } from 'node:path';
import { ml_dsa44 } from '@noble/post-quantum/ml-dsa.js';
import { bytesToHex } from './util.ts';

const KDF = { N: 1 << 17, r: 8, p: 1 };

const derive = (pass: string, salt: Buffer, n = KDF.N, r = KDF.r, p = KDF.p): Promise<Buffer> =>
  new Promise((res, rej) => scrypt(pass.normalize('NFKC'), salt, 32, { N: n, r, p, maxmem: 512 * 1024 * 1024 }, (e, k) => (e ? rej(e) : res(k))));

/** True when `file` sits inside a git work tree (keys must live outside the repo). */
export function insideGitRepo(file: string): boolean {
  let d = dirname(resolve(file));
  for (;;) {
    if (existsSync(resolve(d, '.git'))) return true;
    const up = dirname(d);
    if (up === d || d === parse(d).root) return false;
    d = up;
  }
}

/** Files that belong to a keystore: the encrypted seed and the public companions written by `keygen`. */
const companions = (file: string) => [file, `${file}.pub.hex`, `${file}.blob.hex`];

/** Refuses to touch an existing keystore unless `force`; with `force` the old files are kept under a `.replaced-<time>` name, never deleted. */
export function guardExisting(file: string, force: boolean): string[] {
  if (insideGitRepo(file)) throw new Error(`refusing to write a key inside a git work tree: ${file}`);
  if (!existsSync(file)) return [];
  if (!force) throw new Error(`${file} already exists; refusing to overwrite it (if it controls a vault, overwriting means losing the funds). Use --force only if you are sure; the old files are then kept as .replaced-<time>`);
  const stamp = Date.now();
  const moved: string[] = [];
  for (const f of companions(file)) if (existsSync(f)) { renameSync(f, `${f}.replaced-${stamp}`); moved.push(`${f}.replaced-${stamp}`); }
  return moved;
}

export async function createKeystore(file: string, pass: string, seed: Uint8Array = randomBytes(32), force = false): Promise<{ publicKey: Uint8Array; moved: string[] }> {
  const moved = guardExisting(file, force);
  const { publicKey } = ml_dsa44.keygen(seed);
  const salt = randomBytes(16);
  const iv = randomBytes(12);
  const key = await derive(pass, salt);
  const header = { version: 1, scheme: 'ML-DSA-44', kdf: 'scrypt', ...KDF, salt: salt.toString('hex'), iv: iv.toString('hex') };
  const c = createCipheriv('aes-256-gcm', key, iv);
  c.setAAD(Buffer.from(JSON.stringify(header)));
  const ct = Buffer.concat([c.update(seed), c.final()]);
  const body = { ...header, ciphertext: ct.toString('hex'), tag: c.getAuthTag().toString('hex'), publicKeyHash: bytesToHex(publicKey).slice(0, 18) };
  mkdirSync(dirname(resolve(file)), { recursive: true });
  writeFileSync(file, JSON.stringify(body, null, 2), { mode: 0o600 });
  chmodSync(file, 0o600);
  return { publicKey, moved };
}

export async function openKeystore(file: string, pass: string): Promise<{ secretKey: Uint8Array; publicKey: Uint8Array }> {
  const j = JSON.parse(readFileSync(file, 'utf8'));
  if (j.version !== 1 || j.kdf !== 'scrypt') throw new Error('unsupported keystore');
  const { ciphertext, tag, publicKeyHash, ...header } = j;
  const key = await derive(pass, Buffer.from(j.salt, 'hex'), j.N, j.r, j.p);
  const d = createDecipheriv('aes-256-gcm', key, Buffer.from(j.iv, 'hex'));
  d.setAAD(Buffer.from(JSON.stringify(header)));
  d.setAuthTag(Buffer.from(tag, 'hex'));
  let seed: Buffer;
  try {
    seed = Buffer.concat([d.update(Buffer.from(ciphertext, 'hex')), d.final()]);
  } catch {
    throw new Error('wrong passphrase or corrupted keystore');
  }
  return ml_dsa44.keygen(new Uint8Array(seed));
}

/** Passphrase from LATCH_PASSPHRASE (non-interactive use) or a hidden prompt on the terminal. */
export async function readPassphrase(prompt: string, confirm = false): Promise<string> {
  if (process.env.LATCH_PASSPHRASE) return process.env.LATCH_PASSPHRASE;
  if (!process.stdin.isTTY) throw new Error('no terminal to ask the passphrase on; set LATCH_PASSPHRASE for non-interactive use');
  const ask = (q: string) =>
    new Promise<string>((res) => {
      process.stderr.write(q);
      const stdin = process.stdin;
      let s = '';
      stdin.setRawMode(true);
      stdin.resume();
      stdin.setEncoding('utf8');
      const on = (ch: string) => {
        for (const c of ch) {
          if (c === '\r' || c === '\n' || c === '\u0004') {
            stdin.setRawMode(false);
            stdin.pause();
            stdin.off('data', on);
            process.stderr.write('\n');
            return res(s);
          }
          if (c === '\u0003') process.exit(130);
          if (c === '\u007f') s = s.slice(0, -1);
          else s += c;
        }
      };
      stdin.on('data', on);
    });
  const p = await ask(prompt);
  if (confirm && (await ask('Repeat passphrase: ')) !== p) throw new Error('passphrases differ');
  if (p.length < 12) throw new Error('passphrase too short (min 12 characters)');
  return p;
}
