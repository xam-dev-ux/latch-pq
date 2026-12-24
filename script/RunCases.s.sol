// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script} from "forge-std/Script.sol";
import {BenchHarness} from "../src/BenchHarness.sol";

/// @notice Generic runner: one harness transaction per case of a fixture.
/// @dev Fixture cases carry `target`, `payload` and `expectedWord`. Env: HARNESS, FIXTURE (path under
///      bench/fixtures), optional OVERRIDE_<n> not supported. Run with `--account speedrun`. UNAUDITED research code.
contract RunCases is Script {
    function run() external virtual {
        BenchHarness harness = BenchHarness(vm.envAddress("HARNESS"));
        vm.startBroadcast();
        _runFixture(harness, vm.envString("FIXTURE"), vm.envOr("VERIFIER", address(0)), vm.envOr("POINTER", address(0)));
        vm.stopBroadcast();
    }

    /// @dev Sends one harness tx per case. Must be called inside an open broadcast.
    function _runFixture(BenchHarness harness, string memory path, address verifier, address pointer) internal {
        string memory json = vm.readFile(path);
        bytes32 scheme = keccak256(bytes(vm.parseJsonString(json, ".scheme")));
        for (uint256 i = 0;; i++) {
            string memory p = string.concat(".cases[", vm.toString(i), "]");
            if (!vm.keyExistsJson(json, p)) break;
            if (!_include(i)) continue;
            string memory t = vm.parseJsonString(json, string.concat(p, ".target"));
            address target = (keccak256(bytes(t)) == keccak256("POINTER_VERIFIER")
                    || keccak256(bytes(t)) == keccak256("VERIFIER"))
                ? verifier
                : vm.parseJsonAddress(json, string.concat(p, ".target"));
            bytes memory payload = vm.parseJsonBytes(json, string.concat(p, ".payload"));
            if (vm.keyExistsJson(json, ".pointerSentinel")) {
                payload = _replace(payload, vm.parseJsonAddress(json, ".pointerSentinel"), pointer);
            }
            bytes32 expectedWord = vm.parseJsonBytes32(json, string.concat(p, ".expectedWord"));
            bool expectedOk = vm.keyExistsJson(json, string.concat(p, ".expected"))
                ? vm.parseJsonBool(json, string.concat(p, ".expected"))
                : true;
            _dispatch(harness, scheme, target, payload, expectedWord, expectedOk);
        }
    }

    /// @dev Which fixture cases to send; all by default (subclasses restrict it).
    function _include(uint256) internal view virtual returns (bool) {
        return true;
    }

    /// @dev What to do with one case: send a harness transaction (default).
    function _dispatch(
        BenchHarness harness,
        bytes32 scheme,
        address target,
        bytes memory payload,
        bytes32 expectedWord,
        bool
    ) internal virtual {
        harness.bench(scheme, target, payload, expectedWord);
    }

    /// @dev Replaces the first occurrence of the 20-byte `sentinel` in `data` with `pointer` (fixtures embed a
    ///      sentinel because the key pointer is only known after deployment).
    function _replace(bytes memory data, address sentinel, address pointer) internal pure returns (bytes memory) {
        bytes20 s = bytes20(sentinel);
        bytes20 p = bytes20(pointer);
        for (uint256 i = 0; i + 20 <= data.length; i++) {
            bytes20 w;
            assembly ("memory-safe") { w := mload(add(add(data, 32), i)) }
            if (w == s) {
                assembly ("memory-safe") {
                    let slot := add(add(data, 32), i)
                    mstore(slot, or(p, and(mload(slot), 0xffffffffffffffffffffffff)))
                }
                return data;
            }
        }
        revert("sentinel not found");
    }
}
