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
| Fireblocks | 254 passed, 0 failed (`forge test --no-match-path 'test/ZZZ*'`; the exploratory `ZZZ*` files were excluded, upstream advertises 320 tests in total) |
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
