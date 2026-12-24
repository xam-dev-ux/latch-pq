export function hexToBytes(h: string): Uint8Array {
  const s = h.trim().replace(/^0x/i, '');
  if (s.length % 2 || /[^0-9a-f]/i.test(s)) throw new Error('invalid hex');
  const out = new Uint8Array(s.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(s.slice(2 * i, 2 * i + 2), 16);
  return out;
}
export function bytesToHex(b: Uint8Array): `0x${string}` {
  let s = '';
  for (const x of b) s += x.toString(16).padStart(2, '0');
  return `0x${s}`;
}
