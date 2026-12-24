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

## Targeted measurements of the ZKNox verification entry points (local, simulated with the benchmark fixtures)

Gas = `gasleft()` before minus after the STATICCALL in `BenchHarness`, mean over 15 valid signatures; 0 of 5 tampered signatures accepted in every case.
Compiler settings: Fireblocks and ETHDILITHIUM use their own (solc 0.8.30, osaka, optimizer 10,000 runs; via-IR on for Fireblocks, off for ETHDILITHIUM). **ETHFALCON is the exception: it was built here with solc 0.8.30 / `osaka`, not its own 0.8.25 / `cancun`** (the repo-wide `solc_version` overrode it). The effect on gas was measured by running the same fixtures under ETHFALCON's own toolchain: 3,623,809 / 1,336,271 / 3,823,985 / 1,562,428 (Falcon, ETHFALCON, EPERVIER, ETHEPERVIER) against 3,623,466 / 1,335,927 / 3,825,337 / 1,563,779 here, i.e. within 0.1 %. The deployed bytecode is nevertheless not byte-identical to ETHFALCON's own build.

| Verifier | Variant | Entry point | Published | Reproduced (mean) | Delta | Status |
|---|---|---|---:|---:|---:|---|
| ETHDILITHIUM `ZKNOX_dilithium` | NIST ML-DSA-44 | `verify(bytes pk,bytes m,bytes sig,bytes ctx)`, key as SSTORE2 pointer | 8,094,831 (Fireblocks' baseline) | 8,086,764–8,091,764 | −0.1 % | reproduced; **accepts the standard Wycheproof ML-DSA-44 vectors (FIPS 204 pure mode, empty ctx)** |
| ETHDILITHIUM `ZKNOX_ethdilithium` | EVM-tuned (Keccak) | same | n/a (their test: 4,834,164) | 4,826,842 | −0.2 % vs their test | reproduced |
| ETHFALCON `ZKNOX_falcon` | NIST Falcon-512 | `verify(bytes,bytes,uint256[],uint256[])`, key in calldata | 3.8M | 3,623,466 | −4.6 % | reproduced within a few percent of a rounded figure |
| ETHFALCON `ZKNOX_ethfalcon` | EVM-tuned (Keccak) | same | 1.4M | 1,335,927 | −4.6 % | reproduced within a few percent of a rounded figure |
| ETHFALCON `ZKNOX_epervier` | EPERVIER, NIST hash | `recover(bytes,bytes,uint256[],uint256[],uint256)` | not published | 3,825,337 | n/a | measured; no published figure to compare |
| ETHFALCON `ZKNOX_ethepervier` | EPERVIER, Keccak | same | 1.6M | 1,563,779 | −2.3 % | reproduced |

Both EPERVIER variants recover the same address (`0x7f8d9596…b6e7`) from their respective signatures of the same key. The published Falcon figures are rounded to
one decimal of a million, so the comparison is only as precise as that. The earlier "mean over the gas-report" (5.85M for NIST Falcon) mixed entry points and is superseded.
Falcon and EPERVIER vectors are generated with ETHFALCON's own Python reference (needs the unpinned `polyntt` package from `ZKNoxHQ/NTT@main`, used only for fixture generation).

## `mldsa-verity` (ETHDILITHIUM V23/V25)

Pinned at `62886bc9dfc7dea9e0ae3a87039dd2f006a1f291` as `lib/ETHDILITHIUM-verity`. Not yet integrated or reproduced: it is a multi-contract system
(fused kernels, a shared SHAKE helper, a proxy; ~10.3M gas to deploy; 23.8 KB expanded key in calldata) with its own signing/key pipeline. The 465,544 gas (direct) /
805,695 (whole transaction) figures remain **unreproduced claims** until it is built and measured here.

## Archived measurement: Falcon family built with solc 0.8.30 / osaka (Base Sepolia, superseded)

The first Sepolia run of the four Falcon-family verifiers used the repo-wide toolchain (solc 0.8.30 / osaka) instead of the upstream one (0.8.25 / cancun). It is kept for the record in `bench/results/archive_osaka_build/` (CSVs and statistics), `bench/broadcasts/deploy_zknox_falcon_sepolia_osaka_build.json` and `bench/deployments/archive_zknox_falcon_84532_osaka_build.json`; those contracts remain deployed on Base Sepolia and verified on Basescan:

| variant | address (osaka build) | mean verify gas, 15 valid | tx gas | verify gas of the **upstream build** (current tables) | difference |
|---|---|---:|---:|---:|---:|
| Falcon-512 | `0x7d8D98B0c84f217Cd74b63f4080c5bdD9F61a7C6` | 3,625,967 | 3,683,754 | 3,625,795 | −0.005 % |
| ETHFALCON | `0x47842B4549169af1964776D459225E32654A8971` | 1,338,427 | 1,396,218 | 1,338,256 | −0.013 % |
| EPERVIER | `0xE8cE58Bc84689127352c8B303039e59EDD356d69` | 3,827,670 | 3,883,357 | 3,825,967 | −0.044 % |
| ETHEPERVIER | `0xE4bb09708916a10d1de44B749c991AD07bFD9195` | 1,566,113 | 1,621,726 | 1,564,411 | −0.109 % |

The upstream-toolchain deployment (current tables) is at `0x6feB9900A3e62c008aa3cD98d0C1f5bdb7816fa3` (Falcon-512), `0xF7C90d6c424580969e39417747A8e5C287507e32` (ETHFALCON), `0x186E2BD564B23b72D3C4F6E8361C4972BCD7Fe62` (EPERVIER) and `0x1E86C155eC460268caFCF08E84f0ad815F4B0690` (ETHEPERVIER). Its runtime bytecode equals what ETHFALCON's own `forge build` produces (compared without the metadata hash), and the same build is the one on Base mainnet.
The effect of the toolchain is a constant offset per variant (≈ 170 gas for Falcon-512 and ETHFALCON, ≈ 1,700 for EPERVIER and ETHEPERVIER), never more than 0.11 %, as the local check above had already shown. The note in the section above that "the deployed bytecode is nevertheless not byte-identical to ETHFALCON's own build" applies to the archived run only.
