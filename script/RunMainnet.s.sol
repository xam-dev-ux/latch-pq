// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {BenchHarness} from "../src/BenchHarness.sol";
import {MLDSA44Verifier} from "fireblocks-mldsa/src/MLDSA44Verifier.sol";
import {console2} from "forge-std/Script.sol";
import {RunZknoxAll} from "./RunZknoxAll.s.sol";

/// @notice Mainnet measurement run: for each of the nine schemes, 5 valid signatures (fixture cases 0-4) and 1 invalid
///         (case 15) through the BenchHarness, in one broadcast (one keystore password). 54 transactions.
/// @dev Aborts before sending anything if `block.basefee` exceeds MAX_GAS_PRICE_WEI (default 12,000,000 wei); pass the same
///      cap to forge as `--with-gas-price` so no transaction can pay more. Reads the addresses deployed on this chain from
///      bench/deployments/{bench,zknox_dilithium,zknox_falcon}_<chainid>.json. UNAUDITED research code.
///      Run with `--account speedrun --slow` only.
contract RunMainnet is RunZknoxAll {
    function run() external virtual override {
        _guard();
        string memory c = vm.toString(block.chainid);
        string memory b = _read(string.concat("bench/deployments/bench_", c, ".json"));
        BenchHarness h = BenchHarness(_addr(b, ".harness"));
        require(address(h).code.length > 0, "no harness");
        vm.startBroadcast();
        _all(h, b, c);
        vm.stopBroadcast();
    }

    function _guard() internal view {
        uint256 cap = vm.envOr("MAX_GAS_PRICE_WEI", uint256(12_000_000));
        require(block.basefee <= cap, "gas price above cap: nothing sent");
        console2.log("basefee (wei)", block.basefee);
        console2.log("cap (wei)", cap);
    }

    function _all(BenchHarness h, string memory b, string memory c) internal {
        string memory dil = _read(string.concat("bench/deployments/zknox_dilithium_", c, ".json"));
        string memory fal = _read(string.concat("bench/deployments/zknox_falcon_", c, ".json"));
        _runFixture(h, "bench/fixtures/ecdsa.json", address(0), address(0));
        _runFixture(h, "bench/fixtures/p256_cases.json", address(0), address(0));
        _fireblocks(h, _addr(b, ".fireblocks_verifier"), _addr(b, ".fireblocks_key_blob"));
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
    }

    /// @dev Cases 0-4 are valid, 15 is the first invalid one (every fixture has 15 valid + 5 tampered cases).
    function _include(uint256 i) internal view virtual override returns (bool) {
        return i < 5 || i == 15;
    }

    function _fireblocks(BenchHarness h, address verifier, address blob) internal {
        if (verifier.code.length == 0 || blob.code.length == 0) {
            console2.log("SKIP (no fireblocks code)");
            return;
        }
        string memory json = vm.readFile("bench/fixtures/fireblocks.json");
        for (uint256 i = 0; i < 20; i++) {
            if (!_include(i)) continue;
            string memory p = string.concat(".cases[", vm.toString(i), "]");
            bytes memory msg_ = vm.parseJsonBytes(json, string.concat(p, ".msg"));
            bytes memory sig = vm.parseJsonBytes(json, string.concat(p, ".sig"));
            bool expected = vm.parseJsonBool(json, string.concat(p, ".expected"));
            _dispatch(
                h,
                keccak256("fireblocks-mldsa44"),
                verifier,
                abi.encodeCall(MLDSA44Verifier.verify, (blob, msg_, sig)),
                bytes32(uint256(1)),
                expected
            );
        }
    }
}
