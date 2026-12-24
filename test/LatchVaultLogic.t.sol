// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Test} from "forge-std/Test.sol";
import {LatchVault} from "../src/LatchVault.sol";
import {Token, NoReturnToken, FalseToken} from "./LatchVault.t.sol";

/// @dev Stand-in verifier for the logic and fuzz tests: accepts iff the signature is exactly keccak256(message), so any change to
///      a bound parameter (which changes the digest) makes the "signature" fail, as with the real verifier.
contract MockVerifier {
    function verify(address, bytes calldata message, bytes calldata signature) external pure returns (bool) {
        return signature.length == 32 && bytes32(signature) == keccak256(message);
    }
}

contract LatchVaultLogicTest is Test {
    LatchVault vault;
    MockVerifier mock;
    address pointer = address(0xb10b);
    address pointerB = address(0xb10c);
    uint256 deadline = 2_000_000_000;

    function setUp() public {
        vm.warp(1_900_000_000);
        mock = new MockVerifier();
        vm.etch(pointer, new bytes(20_545));
        vm.etch(pointerB, new bytes(20_545));
        vault = new LatchVault(address(mock), pointer);
        vm.deal(address(vault), 1000 ether);
    }

    function _sign(bytes32 action, bytes memory params, uint256 dl) internal view returns (bytes memory) {
        bytes32 d = vault.digest(action, params, dl);
        return abi.encodePacked(keccak256(abi.encodePacked(d)));
    }

    function _plainRecipient(address a) internal view {
        vm.assume(
            uint160(a) > 0xffff && a.code.length == 0 && a != address(vault) && a != address(this) && a != address(vm)
        );
        vm.assume(a != 0x000000000000000000636F6e736F6c652e6c6f67);
    }

    // ---------------------------------------------------------------- fuzz: the digest binds every field

    function testFuzz_digestBindsEveryField(
        bytes memory params,
        uint256 dl,
        bytes32 action,
        bytes memory params2,
        uint256 dl2
    ) public {
        bytes32 d = vault.digest(action, params, dl);
        if (keccak256(params2) != keccak256(params)) assertTrue(vault.digest(action, params2, dl) != d, "params");
        if (dl2 != dl) assertTrue(vault.digest(action, params, dl2) != d, "deadline");
        assertTrue(vault.digest(action ^ bytes32(uint256(1)), params, dl) != d, "action");
        vm.chainId(block.chainid + 1);
        assertTrue(vault.digest(action, params, dl) != d, "chain id");
        vm.chainId(block.chainid - 1);
        LatchVault other = new LatchVault(address(mock), pointer);
        assertTrue(other.digest(action, params, dl) != d, "vault address");
    }

    function testFuzz_digestBindsNonce(address to, uint96 amount) public {
        _plainRecipient(to);
        amount = uint96(bound(amount, 1, 1000 ether));
        bytes memory p = abi.encode(address(0), to, uint256(amount));
        bytes32 d0 = vault.digest(vault.ACTION_WITHDRAW(), p, deadline);
        vault.withdraw(address(0), to, amount, deadline, _sign(vault.ACTION_WITHDRAW(), p, deadline));
        assertTrue(vault.digest(vault.ACTION_WITHDRAW(), p, deadline) != d0);
    }

    // ---------------------------------------------------------------- fuzz: logic with the stand-in verifier

    function testFuzz_withdrawEth(address to, uint96 amount) public {
        _plainRecipient(to);
        amount = uint96(bound(amount, 0, 1000 ether));
        bytes memory p = abi.encode(address(0), to, uint256(amount));
        uint256 vb = address(vault).balance;
        vault.withdraw(address(0), to, amount, deadline, _sign(vault.ACTION_WITHDRAW(), p, deadline));
        assertEq(to.balance, amount);
        assertEq(address(vault).balance, vb - amount);
        assertEq(vault.nonce(), 1);
    }

    function testFuzz_anyChangedParamRejected(address to, uint96 amount, address to2, uint96 amount2) public {
        _plainRecipient(to);
        vm.assume(to2 != address(0));
        vm.assume(to != to2 || amount != amount2);
        bytes memory sig = _sign(vault.ACTION_WITHDRAW(), abi.encode(address(0), to, uint256(amount)), deadline);
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), to2, amount2, deadline, sig);
    }

    function testFuzz_expiredAlwaysRejected(uint256 dl, uint256 t) public {
        t = bound(t, 1, type(uint64).max);
        dl = bound(dl, 0, t - 1);
        vm.warp(t);
        vm.expectRevert(LatchVault.Expired.selector);
        vault.withdraw(address(0), address(0xbeef), 1, dl, "");
    }

    function testFuzz_nonceStrictlyIncreases(uint8 n) public {
        n = uint8(bound(n, 1, 20));
        for (uint256 i; i < n; i++) {
            bytes memory p = abi.encode(address(0), address(0xbeef), uint256(1));
            vault.withdraw(address(0), address(0xbeef), 1, deadline, _sign(vault.ACTION_WITHDRAW(), p, deadline));
            assertEq(vault.nonce(), i + 1);
        }
    }

    function testFuzz_rotationOnlyToSignedPointer(address other) public {
        vm.assume(
            other != pointerB && uint160(other) > 0xffff && other != address(vm) && other != address(vault)
                && other != address(this)
        );
        vm.assume(other != 0x000000000000000000636F6e736F6c652e6c6f67);
        vm.etch(other, new bytes(20_545));
        bytes memory sig = _sign(vault.ACTION_ROTATE(), abi.encode(pointerB), deadline);
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.rotateKey(other, deadline, sig);
        vault.rotateKey(pointerB, deadline, sig);
        assertEq(vault.publicKeyPointer(), pointerB);
    }

    // ---------------------------------------------------------------- token behaviours

    function test_tokenWithoutReturnValue() public {
        NoReturnToken t = new NoReturnToken();
        t.mint(address(vault), 100);
        bytes memory p = abi.encode(address(t), address(0xbeef), uint256(40));
        vault.withdraw(address(t), address(0xbeef), 40, deadline, _sign(vault.ACTION_WITHDRAW(), p, deadline));
        assertEq(t.balanceOf(address(0xbeef)), 40);
    }

    function test_tokenReturningFalseReverts() public {
        FalseToken t = new FalseToken();
        bytes memory p = abi.encode(address(t), address(0xbeef), uint256(1));
        bytes memory sig = _sign(vault.ACTION_WITHDRAW(), p, deadline);
        vm.expectRevert(LatchVault.TransferFailed.selector);
        vault.withdraw(address(t), address(0xbeef), 1, deadline, sig);
        assertEq(vault.nonce(), 0);
    }

    function test_withdrawMoreThanBalanceRevertsWithoutConsumingNonce() public {
        bytes memory p = abi.encode(address(0), address(0xbeef), uint256(2000 ether));
        bytes memory sig = _sign(vault.ACTION_WITHDRAW(), p, deadline);
        vm.expectRevert(LatchVault.TransferFailed.selector);
        vault.withdraw(address(0), address(0xbeef), 2000 ether, deadline, sig);
        assertEq(vault.nonce(), 0);
    }

    function test_depositEmitsEvent() public {
        vm.expectEmit(true, false, false, true);
        emit LatchVault.Deposited(address(this), 1 ether);
        (bool ok,) = address(vault).call{value: 1 ether}("");
        assertTrue(ok);
    }

    function test_constructorRejectsBadVerifier() public {
        vm.expectRevert(LatchVault.ZeroAddress.selector);
        new LatchVault(address(0), pointer);
        vm.expectRevert(LatchVault.ZeroAddress.selector);
        new LatchVault(address(0x1234), pointer); // no code
    }
}
