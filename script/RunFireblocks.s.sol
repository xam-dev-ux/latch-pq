// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script} from "forge-std/Script.sol";
import {BenchHarness} from "../src/BenchHarness.sol";
import {MLDSA44Verifier} from "fireblocks-mldsa/src/MLDSA44Verifier.sol";

/// @notice Sends one harness transaction per fixture case (valid and invalid signatures).
/// @dev Env: HARNESS, FB_VERIFIER, FB_BLOB. Run with `--account speedrun`. UNAUDITED research code.
contract RunFireblocks is Script {
    function run() external {
        BenchHarness harness = BenchHarness(vm.envAddress("HARNESS"));
        address verifier = vm.envAddress("FB_VERIFIER");
        address blob = vm.envAddress("FB_BLOB");
        string memory json = vm.readFile("bench/fixtures/fireblocks.json");
        bytes32 scheme = keccak256("fireblocks-mldsa44");
        uint256 n = vm.envOr("N", uint256(100));
        vm.startBroadcast();
        for (uint256 i = 0; i < n; i++) {
            string memory p = string.concat(".cases[", vm.toString(i), "]");
            if (!vm.keyExistsJson(json, p)) break;
            bytes memory msg_ = vm.parseJsonBytes(json, string.concat(p, ".msg"));
            bytes memory sig = vm.parseJsonBytes(json, string.concat(p, ".sig"));
            bool expected = vm.parseJsonBool(json, string.concat(p, ".expected"));
            bytes memory payload = abi.encodeCall(MLDSA44Verifier.verify, (blob, msg_, sig));
            harness.bench(scheme, verifier, payload, bytes32(uint256(1)));
            expected; // the offchain analysis compares `ok` with the expected value from the fixture
        }
        vm.stopBroadcast();
    }
}
