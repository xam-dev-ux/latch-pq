// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script, console2} from "forge-std/Script.sol";
import {ZKNOX_falcon} from "lib/ETHFALCON/src/ZKNOX_falcon.sol";
import {ZKNOX_ethfalcon} from "lib/ETHFALCON/src/ZKNOX_ethfalcon.sol";
import {ZKNOX_epervier} from "lib/ETHFALCON/src/ZKNOX_epervier.sol";
import {ZKNOX_ethepervier} from "lib/ETHFALCON/src/ZKNOX_ethepervier.sol";

/// @notice Deploys the ZKNox Falcon-512 (NIST), ETHFALCON, EPERVIER (NIST) and ETHEPERVIER (Keccak) verifiers. The key travels in calldata
///         (entry point `verify(bytes,bytes,uint256[],uint256[])`), so no per-key setup is needed.
/// @dev UNAUDITED research code (upstream and this script). Run with `--account speedrun` only.
///      Compiled with ETHFALCON's own settings (optimizer 10000 runs, no via-IR).
contract DeployZknoxFalcon is Script {
    function run() external {
        vm.startBroadcast();
        ZKNOX_falcon nist = new ZKNOX_falcon();
        ZKNOX_ethfalcon eth = new ZKNOX_ethfalcon();
        ZKNOX_epervier ep = new ZKNOX_epervier();
        ZKNOX_ethepervier eep = new ZKNOX_ethepervier();
        vm.stopBroadcast();
        string memory k = "zf";
        vm.serializeAddress(k, "falcon_nist_verifier", address(nist));
        vm.serializeAddress(k, "ethfalcon_verifier", address(eth));
        vm.serializeAddress(k, "epervier_nist_verifier", address(ep));
        string memory json = vm.serializeAddress(k, "ethepervier_verifier", address(eep));
        vm.writeJson(json, string.concat("bench/deployments/zknox_falcon_", vm.toString(block.chainid), ".json"));
        console2.log("zknox_falcon_nist_verifier", address(nist));
        console2.log("zknox_ethfalcon_verifier", address(eth));
        console2.log("zknox_epervier_nist_verifier", address(ep));
        console2.log("zknox_ethepervier_verifier", address(eep));
    }
}
