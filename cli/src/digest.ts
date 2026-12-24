import { encodeAbiParameters, keccak256, stringToBytes, type Address, type Hex } from 'viem';

export const ACTION_WITHDRAW = keccak256(stringToBytes('LatchVault.Withdraw.v1'));
export const ACTION_ROTATE = keccak256(stringToBytes('LatchVault.RotateKey.v1'));
const DOMAIN = keccak256(stringToBytes('LatchVault.v1'));

export function withdrawParams(token: Address, to: Address, amount: bigint): Hex {
  return encodeAbiParameters([{ type: 'address' }, { type: 'address' }, { type: 'uint256' }], [token, to, amount]);
}
export function rotateParams(newPointer: Address): Hex {
  return encodeAbiParameters([{ type: 'address' }], [newPointer]);
}

/** The exact 32-byte message LatchVault.digest() builds; the key signs these 32 bytes. */
export function vaultDigest(a: { chainId: bigint; vault: Address; action: Hex; params: Hex; nonce: bigint; deadline: bigint }): Hex {
  return keccak256(
    encodeAbiParameters(
      [{ type: 'bytes32' }, { type: 'uint256' }, { type: 'address' }, { type: 'bytes32' }, { type: 'bytes32' }, { type: 'uint256' }, { type: 'uint256' }],
      [DOMAIN, a.chainId, a.vault, a.action, keccak256(a.params), a.nonce, a.deadline],
    ),
  );
}
