// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Script} from "forge-std/Script.sol";

/// @notice Offline generator (no broadcast) for the ECDSA ecrecover baseline fixture. Uses a throwaway
///         deterministic test key derived from a label; it holds nothing and is not any real wallet.
contract GenEcdsaFixture is Script {
    function run() external {
        (address signer, uint256 pk) = makeAddrAndKey("latch-pq ecdsa baseline test key");
        string memory cases = "[";
        for (uint256 i = 0; i < 20; i++) {
            bytes32 d = keccak256(abi.encodePacked("latch-pq ecdsa baseline message", i));
            (uint8 v, bytes32 r, bytes32 s) = vm.sign(pk, d);
            bool valid = i < 15;
            // invalid cases: the signature is over a different digest, so ecrecover returns another address
            bytes32 sent = valid ? d : keccak256(abi.encodePacked("tampered", i));
            bytes memory payload = abi.encode(sent, uint256(v), r, s);
            cases = string.concat(
                cases,
                i == 0 ? "" : ",",
                '{"kind":"',
                valid ? "valid" : "tampered-digest",
                '","expected":',
                valid ? "true" : "false",
                ',"target":"0x0000000000000000000000000000000000000001","payload":"',
                vm.toString(payload),
                '","expectedWord":"',
                vm.toString(bytes32(uint256(uint160(signer)))),
                '"}'
            );
        }
        cases = string.concat(cases, "]");
        vm.writeFile(
            "bench/fixtures/ecdsa.json",
            string.concat('{"scheme":"ecdsa-secp256k1","source":"generated, throwaway test key","cases":', cases, "}")
        );
    }
}
