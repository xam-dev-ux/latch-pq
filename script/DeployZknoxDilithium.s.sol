// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script, console2} from "forge-std/Script.sol";
import {ZKNOX_dilithium} from "lib/ETHDILITHIUM/src/ZKNOX_dilithium.sol";
import {ZKNOX_ethdilithium} from "lib/ETHDILITHIUM/src/ZKNOX_ethdilithium.sol";

/// @notice Deploys ZKNox ETHDILITHIUM verifiers (NIST and Keccak/EVM-tuned) and registers one expanded key in each.
/// @dev UNAUDITED research code (upstream and this script). Run with `--account speedrun` only.
///      Verifiers are compiled with ETHDILITHIUM's own settings (optimizer 10000 runs, no via-IR).
contract DeployZknoxDilithium is Script {
    function run() external {
        bytes memory nistKey =
            vm.parseBytes(string.concat("0x", vm.trim(vm.readFile("bench/fixtures/zknox_dilithium_nist_key.hex"))));
        bytes memory ethKey =
            vm.parseBytes(string.concat("0x", vm.trim(vm.readFile("bench/fixtures/zknox_dilithium_eth_key.hex"))));
        vm.startBroadcast();
        ZKNOX_dilithium nist = new ZKNOX_dilithium();
        ZKNOX_ethdilithium eth = new ZKNOX_ethdilithium();
        bytes memory nistPtr = nist.setKey(nistKey);
        bytes memory ethPtr = eth.setKey(ethKey);
        vm.stopBroadcast();
        string memory k = "zk";
        vm.serializeAddress(k, "dil_nist_verifier", address(nist));
        vm.serializeAddress(k, "dil_nist_key_pointer", address(bytes20(nistPtr)));
        vm.serializeAddress(k, "dil_eth_verifier", address(eth));
        string memory json = vm.serializeAddress(k, "dil_eth_key_pointer", address(bytes20(ethPtr)));
        vm.writeJson(json, string.concat("bench/deployments/zknox_dilithium_", vm.toString(block.chainid), ".json"));
        console2.log("zknox_dilithium_nist_verifier", address(nist));
        console2.log("zknox_dilithium_nist_key_pointer", address(bytes20(nistPtr)));
        console2.log("zknox_dilithium_eth_verifier", address(eth));
        console2.log("zknox_dilithium_eth_key_pointer", address(bytes20(ethPtr)));
    }
}
