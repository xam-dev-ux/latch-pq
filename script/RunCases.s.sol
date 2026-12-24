// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script} from "forge-std/Script.sol";
import {BenchHarness} from "../src/BenchHarness.sol";

/// @notice Generic runner: one harness transaction per case of a fixture.
/// @dev Fixture cases carry `target`, `payload` and `expectedWord`. Env: HARNESS, FIXTURE (path under
///      bench/fixtures), optional OVERRIDE_<n> not supported. Run with `--account speedrun`. UNAUDITED research code.
contract RunCases is Script {
    function run() external {
        BenchHarness harness = BenchHarness(vm.envAddress("HARNESS"));
        string memory json = vm.readFile(vm.envString("FIXTURE"));
        bytes32 scheme = keccak256(bytes(vm.parseJsonString(json, ".scheme")));
        vm.startBroadcast();
        for (uint256 i = 0;; i++) {
            string memory p = string.concat(".cases[", vm.toString(i), "]");
            if (!vm.keyExistsJson(json, p)) break;
            address target = vm.parseJsonAddress(json, string.concat(p, ".target"));
            bytes memory payload = vm.parseJsonBytes(json, string.concat(p, ".payload"));
            bytes32 expectedWord = vm.parseJsonBytes32(json, string.concat(p, ".expectedWord"));
            harness.bench(scheme, target, payload, expectedWord);
        }
        vm.stopBroadcast();
    }
}
