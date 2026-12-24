// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {DeployBase} from "fireblocks-mldsa/script/DeployBase.sol";
import {MLDSA44Verifier} from "fireblocks-mldsa/src/MLDSA44Verifier.sol";
import {BenchHarness} from "../src/BenchHarness.sol";

/// @notice Deploys the benchmark harness and the Fireblocks ML-DSA-44 stack (helper, key blob, verifier).
/// @dev Run with `--account speedrun` only. UNAUDITED research code.
///      Usage: forge script script/DeployBench.s.sol:DeployBench --rpc-url <rpc> --account speedrun --broadcast
contract DeployBench is DeployBase {
    function run() external returns (address harness, address helper, address blob, address verifier) {
        bytes memory runtime = readHexArtifact("lib/fireblocks-mldsa/helpers/f1600_170.hex");
        bytes memory blobBytes = readHexArtifact("bench/fixtures/fireblocks_blob.hex");
        vm.startBroadcast();
        harness = address(new BenchHarness());
        helper = deployHelperRuntime(runtime);
        blob = deployPkBlob(blobBytes);
        verifier = address(new MLDSA44Verifier(helper));
        vm.stopBroadcast();
        string memory k = "bench";
        vm.serializeAddress(k, "harness", harness);
        vm.serializeAddress(k, "fireblocks_helper", helper);
        vm.serializeAddress(k, "fireblocks_key_blob", blob);
        string memory json = vm.serializeAddress(k, "fireblocks_verifier", verifier);
        vm.writeJson(json, string.concat("bench/deployments/bench_", vm.toString(block.chainid), ".json"));
        emit log_named_address("harness", harness);
        emit log_named_address("fireblocks_helper", helper);
        emit log_named_address("fireblocks_key_blob", blob);
        emit log_named_address("fireblocks_verifier", verifier);
    }
    event log_named_address(string key, address val);
}
