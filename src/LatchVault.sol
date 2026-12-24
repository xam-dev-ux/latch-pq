// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {IMLDSAVerifier} from "fireblocks-mldsa/src/IMLDSAVerifier.sol";

/// @title LatchVault
/// @notice A minimal vault for ETH and ERC-20 tokens that can only be moved by an ML-DSA-44 signature.
/// @dev EXPERIMENTAL, UNAUDITED. The vault and the verifier it relies on (Fireblocks' research code) are unaudited. Do not
///      hold funds you cannot afford to lose. This is not a product, and nothing here makes an account "quantum-safe": funds
///      can only move with an ML-DSA-44 signature that unaudited research code accepts.
///
///      Hard rules:
///        - No owner, no admin, no upgrade path, no ECDSA fallback, no pause, no recovery: any of those would be a classical
///          back door. If the key is lost, the funds are lost.
///        - Anyone may relay a withdrawal or a rotation. Authorisation comes only from the post-quantum signature; the relaying
///          (ECDSA) account gains no power over the funds, it only pays gas.
///        - The signed message is a 32-byte digest binding: domain tag, chain id, vault address, action, all parameters, the
///          current nonce and a deadline. The verifier only checks bytes; domain separation and replay protection live here.
///        - The nonce increments on every successful action, before any external call. Expired deadlines are rejected.
///        - Key rotation is signed by the current key. The new key is given as a pointer to a "prepared" public-key blob
///          (the 20,545-byte data contract the verifier reads, see the Fireblocks `prepare.py`). The vault only checks the pointer's
///          code size; it cannot check that the blob is a genuine key, so rotating to a bad blob locks the vault forever. The
///          signer CLI validates the blob against the public key before signing a rotation.
contract LatchVault {
    /// @notice The pinned verifier. Immutable.
    IMLDSAVerifier public immutable VERIFIER;

    /// @notice Data contract holding the prepared ML-DSA-44 public key that currently controls the vault.
    address public publicKeyPointer;

    /// @notice Number of successful actions so far; the next signature must commit to this value.
    uint256 public nonce;

    /// @notice Code size the verifier requires of a key pointer (0x00 prefix + 20,544-byte payload).
    uint256 public constant PK_BLOB_SIZE = 20_545;

    /// @notice Action tags bound into the digest.
    bytes32 public constant ACTION_WITHDRAW = keccak256("LatchVault.Withdraw.v1");
    bytes32 public constant ACTION_ROTATE = keccak256("LatchVault.RotateKey.v1");
    bytes32 private constant DOMAIN = keccak256("LatchVault.v1");

    uint256 private _lock = 1;

    event Deposited(address indexed from, uint256 amount);
    event Withdrawn(address indexed token, address indexed to, uint256 amount, uint256 nonce);
    event KeyRotated(address indexed oldPointer, address indexed newPointer, uint256 nonce);

    error Expired();
    error BadSignature();
    error BadKeyPointer();
    error ZeroAddress();
    error TransferFailed();
    error Reentrancy();

    constructor(address verifier, address pointer) {
        if (verifier == address(0) || verifier.code.length == 0) revert ZeroAddress();
        if (pointer.code.length != PK_BLOB_SIZE) revert BadKeyPointer();
        VERIFIER = IMLDSAVerifier(verifier);
        publicKeyPointer = pointer;
    }

    receive() external payable {
        emit Deposited(msg.sender, msg.value);
    }

    modifier nonReentrant() {
        if (_lock != 1) revert Reentrancy();
        _lock = 2;
        _;
        _lock = 1;
    }

    /// @notice Moves `amount` of `token` (address(0) = ETH) to `to`, authorised by a signature of the current key.
    /// @param deadline unix timestamp after which the signature is void
    /// @param pqSignature ML-DSA-44 signature (2,420 bytes) of `digest(ACTION_WITHDRAW, abi.encode(token, to, amount), deadline)`
    function withdraw(address token, address to, uint256 amount, uint256 deadline, bytes calldata pqSignature)
        external
        nonReentrant
    {
        if (to == address(0)) revert ZeroAddress();
        _authorize(ACTION_WITHDRAW, abi.encode(token, to, amount), deadline, pqSignature);
        uint256 n = nonce++; // effects before interactions
        emit Withdrawn(token, to, amount, n);
        if (token == address(0)) {
            (bool ok,) = to.call{value: amount}("");
            if (!ok) revert TransferFailed();
        } else {
            (bool ok, bytes memory ret) = token.call(abi.encodeWithSelector(0xa9059cbb, to, amount)); // transfer(address,uint256)
            if (!ok || (ret.length != 0 && (ret.length != 32 || abi.decode(ret, (uint256)) != 1))) {
                revert TransferFailed();
            }
        }
    }

    /// @notice Replaces the controlling key, authorised by a signature of the CURRENT key.
    function rotateKey(address newPublicKeyPointer, uint256 deadline, bytes calldata pqSignature)
        external
        nonReentrant
    {
        if (newPublicKeyPointer.code.length != PK_BLOB_SIZE) revert BadKeyPointer();
        _authorize(ACTION_ROTATE, abi.encode(newPublicKeyPointer), deadline, pqSignature);
        address old = publicKeyPointer;
        uint256 n = nonce++;
        publicKeyPointer = newPublicKeyPointer;
        emit KeyRotated(old, newPublicKeyPointer, n);
    }

    /// @notice The 32-byte message the key must sign for `action` with `params`, at the vault's CURRENT nonce.
    function digest(bytes32 action, bytes memory params, uint256 deadline) public view returns (bytes32) {
        return keccak256(abi.encode(DOMAIN, block.chainid, address(this), action, keccak256(params), nonce, deadline));
    }

    function _authorize(bytes32 action, bytes memory params, uint256 deadline, bytes calldata sig) private view {
        if (block.timestamp > deadline) revert Expired();
        bytes32 d = digest(action, params, deadline);
        if (!VERIFIER.verify(publicKeyPointer, abi.encodePacked(d), sig)) revert BadSignature();
    }
}
