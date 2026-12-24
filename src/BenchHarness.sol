// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

/// @title BenchHarness
/// @notice Pays real gas for signature verifications so their cost can be measured onchain.
/// @dev EXPERIMENTAL, UNAUDITED benchmarking code. It has no owner and holds no funds. The verifiers it
///      calls are third-party unaudited research code. The adapter (which function, which arguments) is
///      encoded offchain into `payload`; the harness only measures.
///
///      `expected` is compared with the first 32-byte word returned by the target:
///        - bool-returning verifier:      bytes32(uint256(1))
///        - bytes4-returning verifier:    the success selector, left-aligned (ABI word of a bytes4)
///        - ecrecover precompile (0x01):  bytes32(uint256(uint160(signer)))
///        - RIP-7212 P-256 (0x100):       bytes32(uint256(1))
contract BenchHarness {
    /// @notice Emitted once per measured verification.
    /// @param scheme       caller-chosen label, e.g. keccak256("fireblocks-mldsa44")
    /// @param ok           the call succeeded and returned the expected word
    /// @param gasLeftBefore gasleft() immediately before the call
    /// @param gasLeftAfter  gasleft() immediately after the call
    event Verified(bytes32 indexed scheme, bool ok, uint256 gasLeftBefore, uint256 gasLeftAfter);

    /// @notice Call `target` with `payload` via STATICCALL and report the gas it consumed.
    function bench(bytes32 scheme, address target, bytes calldata payload, bytes32 expected)
        external
        returns (bool ok)
    {
        uint256 gasBefore;
        uint256 gasAfter;
        bool success;
        bytes32 word;
        bytes memory data = payload;
        assembly ("memory-safe") {
            gasBefore := gas()
            success := staticcall(gas(), target, add(data, 0x20), mload(data), 0, 0)
            gasAfter := gas()
            if and(success, iszero(lt(returndatasize(), 0x20))) {
                returndatacopy(0, 0, 0x20)
                word := mload(0)
            }
        }
        ok = success && word == expected;
        emit Verified(scheme, ok, gasBefore, gasAfter);
    }
}
