// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Test, Vm} from "forge-std/Test.sol";
import {BenchHarness} from "../src/BenchHarness.sol";

contract Yes {
    fallback() external {
        assembly {
            mstore(0, 1)
            return(0, 32)
        }
    }
}

contract Reverts {
    fallback() external {
        revert();
    }
}

contract BenchHarnessTest is Test {
    BenchHarness h = new BenchHarness();

    function test_ecrecover_baseline() public {
        (address signer, uint256 pk) = makeAddrAndKey("s");
        bytes32 d = keccak256("m");
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(pk, d);
        bool ok =
            h.bench(keccak256("ecdsa"), address(1), abi.encode(d, uint256(v), r, s), bytes32(uint256(uint160(signer))));
        assertTrue(ok);
        assertFalse(
            h.bench(
                keccak256("ecdsa"),
                address(1),
                abi.encode(keccak256("x"), uint256(v), r, s),
                bytes32(uint256(uint160(signer)))
            )
        );
    }

    function test_reports_gas_and_failure() public {
        address y = address(new Yes());
        vm.recordLogs();
        assertTrue(h.bench("y", y, hex"", bytes32(uint256(1))));
        assertFalse(h.bench("r", address(new Reverts()), hex"", bytes32(uint256(1))));
        Vm.Log[] memory l = vm.getRecordedLogs();
        assertEq(l.length, 2);
        (bool ok, uint256 a, uint256 b) = abi.decode(l[0].data, (bool, uint256, uint256));
        assertTrue(ok);
        assertGt(a, b);
    }
}
