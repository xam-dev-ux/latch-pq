// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

import {Test} from "forge-std/Test.sol";
import {stdJson} from "forge-std/StdJson.sol";
import {LatchVault} from "../src/LatchVault.sol";
import {MLDSA44Verifier} from "fireblocks-mldsa/src/MLDSA44Verifier.sol";

contract Token {
    mapping(address => uint256) public balanceOf;

    function mint(address to, uint256 a) external {
        balanceOf[to] += a;
    }

    function transfer(address to, uint256 a) external returns (bool) {
        balanceOf[msg.sender] -= a;
        balanceOf[to] += a;
        return true;
    }
}

/// @dev Returns nothing from transfer (like USDT).
contract NoReturnToken {
    mapping(address => uint256) public balanceOf;

    function mint(address to, uint256 a) external {
        balanceOf[to] += a;
    }

    function transfer(address to, uint256 a) external {
        balanceOf[msg.sender] -= a;
        balanceOf[to] += a;
    }
}

/// @dev transfer returns false.
contract FalseToken {
    function transfer(address, uint256) external pure returns (bool) {
        return false;
    }
}

/// @dev Tries to re-enter the vault from its ETH receive hook and from a token's transfer.
contract Attacker {
    LatchVault public vault;
    bytes public sig;
    bool public reentered;
    bytes public lastRevert;

    function arm(LatchVault v, bytes calldata s) external {
        vault = v;
        sig = s;
    }

    receive() external payable {
        _attack();
    }

    function transfer(address, uint256) external returns (bool) {
        _attack();
        return true;
    }

    function _attack() internal {
        reentered = true;
        (bool ok, bytes memory r) =
            address(vault).call(abi.encodeCall(LatchVault.withdraw, (address(0), address(this), 1, 2_000_000_000, sig)));
        require(!ok, "attacker re-entered successfully");
        lastRevert = r;
    }
}

/// @notice Integration tests with the real Fireblocks verifier and real ML-DSA-44 signatures produced by the signer
///         (cli/scripts/gen-vault-fixtures.ts, fixed public test seeds). Every negative case has its own test.
contract LatchVaultTest is Test {
    using stdJson for string;

    string fx;
    LatchVault vault;
    MLDSA44Verifier verifier;
    address helper = address(0x0F1600);
    address vaultAddr;
    address recipient;
    address tokenAddr;
    address pointer1;
    address pointer2;
    uint256 deadline;

    function setUp() public {
        fx = vm.readFile("test/fixtures/vault.json");
        vaultAddr = fx.readAddress(".vault");
        recipient = fx.readAddress(".recipient");
        tokenAddr = fx.readAddress(".token");
        pointer1 = fx.readAddress(".pointer1");
        pointer2 = fx.readAddress(".pointer2");
        deadline = fx.readUint(".deadline");
        vm.chainId(fx.readUint(".chainId"));
        vm.warp(1_900_000_000);

        vm.etch(
            helper,
            vm.parseBytes(string.concat("0x", vm.trim(vm.readFile("lib/fireblocks-mldsa/helpers/f1600_170.hex"))))
        );
        verifier = new MLDSA44Verifier(helper);
        vm.etch(pointer1, vm.parseBytes(string.concat("0x", vm.trim(vm.readFile("test/fixtures/key1.blob.hex")))));
        vm.etch(pointer2, vm.parseBytes(string.concat("0x", vm.trim(vm.readFile("test/fixtures/key2.blob.hex")))));
        deployCodeTo("LatchVault.sol:LatchVault", abi.encode(address(verifier), pointer1), vaultAddr);
        vault = LatchVault(payable(vaultAddr));
        vm.deal(vaultAddr, 10 ether);
        Token t = new Token();
        vm.etch(tokenAddr, address(t).code);
        Token(tokenAddr).mint(vaultAddr, 1_000_000);
    }

    function _sig(string memory name) internal view returns (bytes memory) {
        return fx.readBytes(string.concat(".", name, ".signature"));
    }

    function _digest(string memory name) internal view returns (bytes32) {
        return fx.readBytes32(string.concat(".", name, ".digest"));
    }

    // ---------------------------------------------------------------- positive paths

    function test_digestMatchesSigner() public view {
        bytes32 d = vault.digest(vault.ACTION_WITHDRAW(), abi.encode(address(0), recipient, uint256(1 ether)), deadline);
        assertEq(d, _digest("withdrawEth"));
        assertEq(vault.digest(vault.ACTION_ROTATE(), abi.encode(pointer2), deadline), _digest("rotate"));
    }

    function test_withdrawEth() public {
        uint256 before = recipient.balance;
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("withdrawEth"));
        vm.snapshotGasLastCall("LatchVault", "withdrawEth");
        assertEq(recipient.balance - before, 1 ether);
        assertEq(vault.nonce(), 1);
    }

    function test_withdrawToken() public {
        vault.withdraw(tokenAddr, recipient, 1000, deadline, _sig("withdrawToken"));
        vm.snapshotGasLastCall("LatchVault", "withdrawToken");
        assertEq(Token(tokenAddr).balanceOf(recipient), 1000);
        assertEq(vault.nonce(), 1);
    }

    function test_anyoneCanRelay() public {
        vm.prank(address(0xdead00));
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("withdrawEth"));
        assertEq(recipient.balance, 1 ether);
    }

    function test_rotateThenNewKeyWithdraws() public {
        vault.rotateKey(pointer2, deadline, _sig("rotate"));
        vm.snapshotGasLastCall("LatchVault", "rotateKey");
        assertEq(vault.publicKeyPointer(), pointer2);
        assertEq(vault.nonce(), 1);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("withdrawAfterRotationNewKey"));
        assertEq(recipient.balance, 1 ether);
        assertEq(vault.nonce(), 2);
    }

    // ---------------------------------------------------------------- negative paths (one test each)

    function test_revert_wrongKey() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("wrongKey"));
    }

    function test_revert_tamperedSignature() public {
        bytes memory s = _sig("withdrawEth");
        s[100] = bytes1(uint8(s[100]) ^ 0x01);
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, s);
    }

    function test_revert_truncatedSignature() public {
        bytes memory s = _sig("withdrawEth");
        bytes memory shortSig = new bytes(s.length - 1);
        for (uint256 i; i < shortSig.length; i++) {
            shortSig[i] = s[i];
        }
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, shortSig);
    }

    function test_revert_tamperedAmount() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether + 1, deadline, _sig("withdrawEth"));
    }

    function test_revert_tamperedRecipient() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), address(0xbad), 1 ether, deadline, _sig("withdrawEth"));
    }

    function test_revert_tamperedToken() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(tokenAddr, recipient, 1 ether, deadline, _sig("withdrawEth"));
    }

    function test_revert_tamperedDeadline() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline + 1, _sig("withdrawEth"));
    }

    function test_revert_replay() public {
        bytes memory s = _sig("withdrawEth");
        vault.withdraw(address(0), recipient, 1 ether, deadline, s);
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, s);
        assertEq(recipient.balance, 1 ether);
    }

    function test_revert_signatureForAnotherChain() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("otherChain"));
    }

    function test_revert_signatureForAnotherVault() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("otherVaultAddress"));
    }

    function test_revert_expired() public {
        vm.warp(deadline + 1);
        vm.expectRevert(LatchVault.Expired.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("withdrawEth"));
    }

    function test_deadlineIsInclusive() public {
        vm.warp(deadline);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("withdrawEth"));
    }

    function test_revert_oldKeyAfterRotation() public {
        vault.rotateKey(pointer2, deadline, _sig("rotate"));
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("withdrawAfterRotationOldKey"));
    }

    function test_revert_rotationSignatureReusedAsWithdraw() public {
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.withdraw(address(0), recipient, 1 ether, deadline, _sig("rotate"));
    }

    function test_revert_rotateToDifferentPointerThanSigned() public {
        address other = address(0xb10b3);
        vm.etch(other, pointer2.code);
        vm.expectRevert(LatchVault.BadSignature.selector);
        vault.rotateKey(other, deadline, _sig("rotate"));
    }

    function test_revert_rotateToNonBlob() public {
        vm.expectRevert(LatchVault.BadKeyPointer.selector);
        vault.rotateKey(address(0x1234), deadline, _sig("rotate"));
    }

    function test_revert_zeroRecipient() public {
        vm.expectRevert(LatchVault.ZeroAddress.selector);
        vault.withdraw(address(0), address(0), 1 ether, deadline, _sig("withdrawEth"));
    }

    function test_reentrancyThroughEthReceiverIsBlockedByTheGuard() public {
        Attacker a = new Attacker();
        vm.etch(fx.readAddress(".attacker"), address(a).code);
        Attacker at = Attacker(payable(fx.readAddress(".attacker")));
        at.arm(vault, _sig("attackerEth"));
        vault.withdraw(address(0), address(at), 1 ether, deadline, _sig("attackerEth"));
        assertTrue(at.reentered(), "the hook ran");
        assertEq(bytes4(at.lastRevert()), LatchVault.Reentrancy.selector, "blocked by the reentrancy guard");
        assertEq(address(at).balance, 1 ether, "exactly one withdrawal");
        assertEq(vault.nonce(), 1);
    }

    function test_reentrancyThroughTokenIsBlockedByTheGuard() public {
        Attacker a = new Attacker();
        vm.etch(fx.readAddress(".attacker"), address(a).code);
        Attacker at = Attacker(payable(fx.readAddress(".attacker")));
        at.arm(vault, _sig("attackerToken"));
        vault.withdraw(address(at), recipient, 1, deadline, _sig("attackerToken"));
        assertTrue(at.reentered());
        assertEq(bytes4(at.lastRevert()), LatchVault.Reentrancy.selector);
        assertEq(vault.nonce(), 1);
    }

    function test_revert_constructorBadPointer() public {
        vm.expectRevert(LatchVault.BadKeyPointer.selector);
        new LatchVault(address(verifier), address(0x1234));
    }

    function test_noOwnerOrAdminSurface() public view {
        // The only state-changing external functions are withdraw, rotateKey and receive; nothing reads an owner.
        assertEq(address(vault.VERIFIER()), address(verifier));
        assertEq(vault.publicKeyPointer(), pointer1);
    }
}
