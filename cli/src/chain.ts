import { createPublicClient, http, parseAbi, type Address, type Hex } from 'viem';

export const vaultAbi = parseAbi([
  'function nonce() view returns (uint256)',
  'function publicKeyPointer() view returns (address)',
  'function VERIFIER() view returns (address)',
  'function digest(bytes32 action, bytes params, uint256 deadline) view returns (bytes32)',
  'function withdraw(address token, address to, uint256 amount, uint256 deadline, bytes pqSignature)',
  'function rotateKey(address newPublicKeyPointer, uint256 deadline, bytes pqSignature)',
]);
export const verifierAbi = parseAbi(['function verify(address pkBlob, bytes message, bytes signature) view returns (bool)']);

export const client = (rpc: string) => createPublicClient({ transport: http(rpc) });

export async function vaultState(rpc: string, vault: Address) {
  const c = client(rpc);
  const [chainId, nonce, pointer, verifier] = await Promise.all([
    c.getChainId(),
    c.readContract({ address: vault, abi: vaultAbi, functionName: 'nonce' }),
    c.readContract({ address: vault, abi: vaultAbi, functionName: 'publicKeyPointer' }),
    c.readContract({ address: vault, abi: vaultAbi, functionName: 'VERIFIER' }),
  ]);
  return { chainId: BigInt(chainId), nonce, pointer, verifier };
}

/** Asks the vault itself for the digest, to cross-check the locally computed one. */
export async function onchainDigest(rpc: string, vault: Address, action: Hex, params: Hex, deadline: bigint): Promise<Hex> {
  return client(rpc).readContract({ address: vault, abi: vaultAbi, functionName: 'digest', args: [action, params, deadline] });
}

/** eth_call of the pinned verifier against the pointer that currently controls the vault. */
export async function verifyOnchain(rpc: string, verifier: Address, pointer: Address, message: Hex, signature: Hex, blob?: Hex): Promise<boolean> {
  return client(rpc).readContract({
    address: verifier,
    abi: verifierAbi,
    functionName: 'verify',
    args: [pointer, message, signature],
    ...(blob ? { stateOverride: [{ address: pointer, code: blob }] } : {}),
  });
}
