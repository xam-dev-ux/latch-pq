// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {BenchHarness} from "../src/BenchHarness.sol";
import {RunZknoxAll} from "./RunZknoxAll.s.sol";

/// @notice Runs only the four Falcon-family fixtures (falcon_nist, ethfalcon, epervier_nist, ethepervier; 20 txs each, 80 in total),
///         against the verifiers in bench/deployments/zknox_falcon_<chainid>.json. Used to repeat the Sepolia measurement with the
///         upstream-toolchain build. Env: none (the harness address is read from bench/deployments/bench_<chainid>.json).
/// @dev Run with `--account speedrun` only. UNAUDITED research code.
contract RunFalcon is RunZknoxAll {
    function run() external override {
        string memory c = vm.toString(block.chainid);
        BenchHarness h = BenchHarness(_addr(_read(string.concat("bench/deployments/bench_", c, ".json")), ".harness"));
        string memory fal = _read(string.concat("bench/deployments/zknox_falcon_", c, ".json"));
        vm.startBroadcast();
        _maybe(h, "bench/fixtures/zknox_falcon_nist.json", _addr(fal, ".falcon_nist_verifier"), address(0));
        _maybe(h, "bench/fixtures/zknox_ethfalcon.json", _addr(fal, ".ethfalcon_verifier"), address(0));
        _maybe(h, "bench/fixtures/zknox_epervier_nist.json", _addr(fal, ".epervier_nist_verifier"), address(0));
        _maybe(h, "bench/fixtures/zknox_ethepervier.json", _addr(fal, ".ethepervier_verifier"), address(0));
        vm.stopBroadcast();
    }
}
