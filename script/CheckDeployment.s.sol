// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {BenchHarness} from "../src/BenchHarness.sol";
import {console2} from "forge-std/Script.sol";
import {RunMainnet} from "./RunMainnet.s.sol";

/// @notice Read-only check of what is deployed on this chain: for each scheme, fixture case 0 (valid) must be accepted and
///         case 15 (tampered) rejected by a plain STATICCALL (nothing is broadcast; do NOT pass --broadcast).
/// @dev Usage: forge script script/CheckDeployment.s.sol --rpc-url <rpc>. Reverts on the first mismatch.
contract CheckDeployment is RunMainnet {
    uint256 public checked;

    function run() external override {
        string memory c = vm.toString(block.chainid);
        string memory b = _read(string.concat("bench/deployments/bench_", c, ".json"));
        _all(BenchHarness(address(0)), b, c);
        console2.log("cases checked", checked);
    }

    function _include(uint256 i) internal view override returns (bool) {
        return i == 0 || i == 15;
    }

    function _dispatch(
        BenchHarness,
        bytes32,
        address target,
        bytes memory payload,
        bytes32 expectedWord,
        bool expectedOk
    ) internal override {
        (bool ok, bytes memory ret) = target.staticcall(payload);
        bool accepted = ok && ret.length >= 32 && bytes32(ret) == expectedWord;
        require(accepted == expectedOk, "verifier result differs from fixture expectation");
        checked++;
    }
}
