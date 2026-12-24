// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {BenchHarness} from "../src/BenchHarness.sol";
import {console2} from "forge-std/Script.sol";
import {RunCases} from "./RunCases.s.sol";

/// @notice Runs every ZKNox fixture in one broadcast (one keystore password). A fixture is skipped when its
///         verifier env var is unset, so a subset can be run. Order (and nonce order) is fixed:
///         dil_nist, dil_eth, falcon_nist, ethfalcon, epervier_nist, ethepervier — 20 txs each.
/// @dev Env: HARNESS, DIL_NIST_V, DIL_NIST_K, DIL_ETH_V, DIL_ETH_K, FALCON_V, ETHFALCON_V, EPERVIER_V, ETHEPERVIER_V.
///      Run with `--account speedrun` only. UNAUDITED research code.
contract RunZknoxAll is RunCases {
    function run() external virtual override {
        BenchHarness h = BenchHarness(vm.envAddress("HARNESS"));
        string memory c = vm.toString(block.chainid);
        string memory dil = _read(string.concat("bench/deployments/zknox_dilithium_", c, ".json"));
        string memory fal = _read(string.concat("bench/deployments/zknox_falcon_", c, ".json"));
        vm.startBroadcast();
        _maybe(
            h,
            "bench/fixtures/zknox_dilithium_nist.json",
            _addr(dil, ".dil_nist_verifier"),
            _addr(dil, ".dil_nist_key_pointer")
        );
        _maybe(
            h,
            "bench/fixtures/zknox_dilithium_eth.json",
            _addr(dil, ".dil_eth_verifier"),
            _addr(dil, ".dil_eth_key_pointer")
        );
        _maybe(h, "bench/fixtures/zknox_falcon_nist.json", _addr(fal, ".falcon_nist_verifier"), address(0));
        _maybe(h, "bench/fixtures/zknox_ethfalcon.json", _addr(fal, ".ethfalcon_verifier"), address(0));
        _maybe(h, "bench/fixtures/zknox_epervier_nist.json", _addr(fal, ".epervier_nist_verifier"), address(0));
        _maybe(h, "bench/fixtures/zknox_ethepervier.json", _addr(fal, ".ethepervier_verifier"), address(0));
        vm.stopBroadcast();
    }

    function _read(string memory path) internal view returns (string memory) {
        try vm.readFile(path) returns (string memory s) {
            return s;
        } catch {
            return "";
        }
    }

    function _addr(string memory json, string memory key) internal view returns (address) {
        if (bytes(json).length == 0 || !vm.keyExistsJson(json, key)) return address(0);
        return vm.parseJsonAddress(json, key);
    }

    /// @dev Skips a fixture (with a log line) unless the verifier, and the key pointer when one is needed, have code.
    function _maybe(BenchHarness h, string memory path, address v, address k) internal {
        if (v.code.length == 0) {
            console2.log("SKIP (no verifier code):", path);
            return;
        }
        if (
            keccak256(bytes(path)) == keccak256("bench/fixtures/zknox_dilithium_nist.json")
                || keccak256(bytes(path)) == keccak256("bench/fixtures/zknox_dilithium_eth.json")
        ) {
            if (k.code.length == 0) {
                console2.log("SKIP (no key pointer code):", path);
                return;
            }
        }
        _runFixture(h, path, v, k);
    }
}
