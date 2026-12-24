// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script, console2} from "forge-std/Script.sol";
import {LatchVault} from "../src/LatchVault.sol";

/// @notice Deploys a LatchVault wired to an existing Fireblocks verifier and an existing key pointer.
/// @dev Env: VERIFIER (the pinned MLDSA44Verifier), POINTER (data contract holding the prepared key), BLOB_CODEHASH (keccak256 of the
///      prepared blob printed by `latch keygen`; the script refuses to deploy if the pointer's code differs).
///      Run with `--account speedrun` only. UNAUDITED research code. Writes bench/deployments/vault_<chainid>.json.
contract DeployVault is Script {
    function run() external {
        address verifier = vm.envAddress("VERIFIER");
        address pointer = vm.envAddress("POINTER");
        require(pointer.codehash == vm.envBytes32("BLOB_CODEHASH"), "pointer code is not the expected prepared blob");
        vm.startBroadcast();
        LatchVault vault = new LatchVault(verifier, pointer);
        vm.stopBroadcast();
        string memory k = "v";
        vm.serializeAddress(k, "verifier", verifier);
        vm.serializeAddress(k, "key_pointer", pointer);
        string memory json = vm.serializeAddress(k, "vault", address(vault));
        vm.writeJson(json, string.concat("bench/deployments/vault_", vm.toString(block.chainid), ".json"));
        console2.log("LatchVault", address(vault));
    }
}
