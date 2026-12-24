# Phase 0 — reproduction of upstream results

Run locally with Foundry 1.7.1 on copies of the pinned submodules (the pinned trees are not modified).
All upstream code is unaudited research code by its authors' own description.

## Pins and licenses

| Upstream | Commit | License |
|---|---|---|
| fireblocks-labs/evm-ml-dsa-verifier | `cca262b537a5ac2ee55efb427e5c61de0308e566` | MIT (Fireblocks Ltd.; third-party test data keeps its own terms) |
| ZKNoxHQ/ETHFALCON | `70ba38a006fd1d4b7cb916cdc6cc13b898fe02a3` | MIT |
| ZKNoxHQ/ETHDILITHIUM | `a48fde4de05c80ad94a2355e13c6608f4c3aba7a` | MIT |

## Upstream test suites

| Upstream | Result |
|---|---|
| Fireblocks | **320 passed, 0 failed** (full `forge test`). A first run excluded the `ZZZ*` files (254 passed); they were then run too, see below. |
| ETHFALCON | 123 passed, 0 failed |
| ETHDILITHIUM (main) | 49 passed, 0 failed (needs its Python venv for ffi tests) |

## Gas reproduction (execution gas of `verify`, excludes tx base cost and calldata)

| Verifier | Variant | Published | Reproduced | Status |
|---|---|---:|---:|---|
| Fireblocks `MLDSA44Verifier.verify` | NIST ML-DSA-44 | 1,226,311 | 1,226,311 | exact |
| ETHDILITHIUM main, `ZKNOX_dilithium` | NIST ML-DSA-44 | 8,094,831 (per Fireblocks' post) | 8,101,001 | within 0.1 % |
| ETHDILITHIUM main, `ZKNOX_ethdilithium` | EVM-tuned (Keccak) | not stated | 4,834,164 | n/a |
| ETHFALCON `ZKNOX_ethfalcon.verify` | EVM-tuned (Keccak) | 1.4M | ~1.34M (mean of gas-report over tests) | consistent, needs a dedicated measurement |
| ETHFALCON `ZKNOX_falcon.verify` | NIST Falcon-512 | 3.8M | not isolated yet (gas-report mean mixes entry points) | pending |
| ETHFALCON EPERVIER / ETHEPERVIER | recovery variants | 1.6M (eth) | pending | pending |

## Important finding: ETHDILITHIUM has moved beyond `main`'s 8.1M

ETHDILITHIUM's current README reports, for its `mldsa-verity` branch (V23/V25), **465,544 gas direct / 805,695 gas whole tx**
for ML-DSA-44 with the expanded key passed in calldata (~23.8 KB). That is far below Fireblocks' 1.23M, but it moves the
cost into calldata, which is exactly what is expensive on Base. These figures have **not** been reproduced yet; that branch
is a separate pin and would be a distinct row in the benchmark.

## Interfaces

| Verifier | Function | Public key | Signature | Message |
|---|---|---|---|---|
| Fireblocks | `verify(address pkBlob, bytes message, bytes signature) returns (bool)` | prepared 20,545-byte blob deployed as contract code (`prepare/prepare.py`, from the standard 1,312-byte key); plus a shared Keccak-f1600 helper contract | standard 2,420-byte FIPS 204 | arbitrary bytes |
| ETHDILITHIUM main | `verify(bytes pk, bytes m, bytes sig, bytes ctx) returns (bool)`; `verify(bytes pk, bytes32 m, bytes sig) returns (bytes4)` | `setKey` expands to contract code (SSTORE2) | NIST or Keccak variant | bytes / bytes32 |
| ETHFALCON | `verify(bytes h, bytes salt, uint256[] s2, uint256[] ntth)`; `verify(bytes pubkey, bytes32 digest, bytes sig) returns (bytes4)` | NTT-domain `ntth` (compact uint256[32]) | compact encoding | bytes / bytes32 |

NIST-standard vs EVM-tuned: Fireblocks is NIST FIPS 204 (SHAKE). `ZKNOX_dilithium` / `ZKNOX_falcon` are NIST;
`ZKNOX_ethdilithium` / `ZKNOX_ethfalcon` / EPERVIER use Keccak and are **not** interoperable with standard signers.

## Fireblocks `ZZZ*` files

A first run used `--no-match-path 'test/ZZZ*'` to save time; that excluded 66 tests. Per upstream's `test/README.md`, `ZZZ_` files are
independent reference implementations and variant kernel copies used as differential oracles (plus the tests that exercise them) and
`ZZZR_`, `ZZZR2_`, `ZZZR3_` are probes and adversarial cases layered on top. They were excluded only to shorten the first run; the
**full suite was then run: 320 passed, 0 failed.**

Files excluded in the first run: ZZZ_calib.t.sol, ZZZ_decode2.t.sol, ZZZ_decode.t.sol, ZZZ_E2ERef.sol, ZZZ_e2eref.t.sol,
ZZZ_FastKeccak170.sol, ZZZ_fastkeccak170.t.sol, ZZZ_FastKeccak.sol, ZZZ_fastkeccak.t.sol, ZZZ_fuzzdecode.t.sol, ZZZ_InvNtt.sol,
ZZZ_invntt.t.sol, ZZZ_LibKeccak_OP.sol, ZZZ_NttVariants.sol, ZZZ_nttvariants.t.sol, ZZZ_opkeccak.t.sol, ZZZR2_shake_probes.t.sol,
ZZZR3_adversarial.t.sol, ZZZR_shapes2.t.sol, ZZZR_shapes.t.sol, ZZZR_size.t.sol.

## Osaka compatibility on Base (no transaction sent)

Upstream builds target `evm_version = osaka`. Checked, not assumed:

- `eth_call` running the Osaka opcode CLZ (EIP-7939) via state override returns 255 for CLZ(1) on **Base Sepolia and Base mainnet**.
- The Fireblocks stack (helper, key blob, verifier built for Osaka) was injected via `eth_call` state override into the real Base Sepolia
  and mainnet nodes and fed the standard Wycheproof ML-DSA-44 vector `tcId 1` (FIPS 204 pure mode, empty context): the valid
  signature returns `true`; a tampered signature and a tampered message return `false`. Same on a local anvil.
- This is a precheck. The real-deployment `eth_call` check is repeated after the actual deployment, and on mainnet before measuring there.

Fallback if a real deployment fails: recompile with the highest `evm_version` Base supports and document the gas difference.

## P-256 precompile (RIP-7212 / EIP-7951) on Base

`eth_call` to `0x0000000000000000000000000000000000000100` with a freshly generated valid P-256 vector (hash, r, s, x, y; 160 bytes)
returns `0x...01` on **both Base Sepolia and mainnet**; a vector with one flipped hash bit returns empty. `eth_estimateGas` on
the raw call gives 30,775 on both, i.e. about 7,251 above intrinsic gas (an upper bound: the estimator can overshoot), closer to
EIP-7951's 6,900 than RIP-7212's 3,450. To be confirmed with a measured harness transaction before it is reported as fact.

## Falcon NIST and EPERVIER

Not reproduced yet. ETHFALCON's gas-report averages across entry points with different key encodings (min 2.4M, max 8.9M for NIST
`verify(bytes,bytes,uint256[],uint256[])`; mean 5.85M) versus the published 3.8M. Targeted measurement of the single verification entry
point is pending; until it reproduces, these rows stay out of the main benchmark table.
