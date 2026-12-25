# Benchmark report (v0.1)

> Experimental research. All verifiers measured here are unaudited. The reference numbers are from **Base mainnet** (next section); the Base Sepolia runs that preceded them follow.
> Dollar figures are secondary and dated; gas and ETH are the primary units.

## Introduction

**Question.** Ethereum signatures (ECDSA secp256k1) are not expected to survive a sufficiently large quantum computer. The NIST post-quantum standards (ML-DSA, FIPS 204) and Falcon-class schemes are candidates to replace them, but today no EVM chain has a precompile for them, so a contract that wants to check one has to do it in Solidity/Yul at the price of ordinary gas. This report measures **what that costs on Base today**: how much gas a verification uses, what the account actually pays once Base's L1 data fee is included, and what one-time setup each scheme needs.

**What was measured.** Nine verification schemes, run through one common harness with the same fixtures: two classical baselines (ECDSA via `ecrecover`, P-256 via the 0x100 precompile) and seven post-quantum verifiers from three upstream projects: Fireblocks' ML-DSA-44, and ZKNox's ETHDILITHIUM (NIST mode and an EVM-tuned Keccak variant), Falcon-512, ETHFALCON, EPERVIER and ETHEPERVIER. Each scheme was sent as real transactions (5 valid signatures and 1 invalid one per scheme on Base mainnet, 15 valid per scheme on Base Sepolia) and the cost is read from the receipts, not estimated.

**Headline results (Base mainnet, 2026-12-24, gas price ≈ 0.005 gwei).**
- Verifying one signature in the EVM costs between **1.2M gas (Fireblocks ML-DSA-44) and 8.1M gas (ZKNox ETHDILITHIUM, NIST mode)**, against about 3k for ECDSA. In fees that is roughly **1 to 6 US cents** per verification at that gas price and ETH/USD, 43× to 271× the ECDSA transaction.
- **Execution gas dominates**: the L1 data fee is 0.06–0.39 % of the fee for the post-quantum verifiers, so signature size is not today's bottleneck on Base; verification compute is.
- **Sepolia gas matches mainnet gas** case by case (0 gas difference over 54 cases), so the testnet runs are a valid proxy for gas, though not for fees in ETH.
- Some schemes need a **per-key setup transaction** (ML-DSA-44 public keys are stored as contract code, about 4.4M gas for Fireblocks) that does not recur per signature.

**What this is not.** All verifiers are upstream research code and unaudited; this report measures cost, not security. The EVM-tuned Keccak variants are not interoperable with the NIST standards. The sections titled *Projections* are calculations from published proposals, not measurements, and are labelled as such. Dollar figures are secondary and depend on the gas price and ETH/USD rate stated next to them.

**How to read it.** *Methodology* explains how fees were taken and validated. *Base mainnet* holds the reference table and findings. The *Base Sepolia* sections are the earlier testnet runs, with the baselines, setup costs and the two disclosures. *Projections* follows, then *Scope and limitations*. Raw data, scripts and transaction hashes are under `bench/results/`, `bench/scripts/` and `bench/broadcasts/`.

## Methodology

**Ground truth is what the account paid.** For every measured transaction the fee is taken from the receipt, with every fee field Base exposes:

```
total fee = gasUsed × effectiveGasPrice   (L2 execution)
          + l1Fee                          (L1 data fee, from the receipt)
```

Fields seen in Base Sepolia receipts: `l1Fee`, `l1GasUsed`, `l1GasPrice`, `l1BaseFeeScalar`, `l1BlobBaseFee`, `l1BlobBaseFeeScalar`,
`daFootprintGasScalar`, and `blobGasUsed` (which on Base carries the transaction's DA footprint, a block-capacity accounting
quantity, not an extra charge). No operator-fee field appears in these receipts. See the network fees specification at docs.base.org.

forge's own "Paid" line is `gasUsed × gasPrice` only and **omits the L1 data fee**; it is not used here.

**Validation against the balance.** Per-transaction balance deltas are impossible when several transactions share a block (balance is
queryable per block only), so the check is on the range: Σ(receipt fees of all measured txs) must equal
`balance(pre-block) − balance(post-block)` for the sender, with the sender's nonce delta confirming no other transaction from the
account fell in the range (all benchmark txs have value 0).

**Order.** forge lists transactions in confirmation order, not send order. The analysis sorts by nonce (send order = fixture order) and
checks that each transaction's calldata contains the fixture case's message and signature before trusting any pairing.

**Harness.** `BenchHarness.bench(scheme, target, payload, expected)` STATICCALLs the verifier and emits
`Verified(scheme, ok, gasLeftBefore, gasLeftAfter)`. `verify gas` below is `gasLeftBefore − gasLeftAfter` (includes ~50 gas of call overhead).

## Base mainnet (reference measurement, 2026-12-24)

9 schemes × (5 valid + 1 invalid signature) = 54 harness transactions, sent in blocks 74750378–74750872 from one wallet, after 12 deployment transactions (blocks 74749040–74749877). Same harness, same fixtures (cases 0–4 and 15) and same method as the Sepolia runs; every transaction succeeded, every `ok` event matches the fixture expectation, and before any measurement the read-only `CheckDeployment` accepted the valid vector and rejected the tampered one for all nine schemes (18 cases).
**Whole-range balance check: Σ receipt fees = balance(74749039) − balance(74750872) = 9.34942312596949e-4 ETH, difference 0 wei, sender nonce delta 66 = the 66 analysed transactions** (`bench/results/mainnet/validation.json`, `bench/scripts/analyze_mainnet.py`).
Gas-price cap: no transaction could pay more than 12,000,000 wei per gas (all paid 5.000–5.016M wei, ≈ 0.005 gwei).

| scheme | variant | security level | verify gas, mainnet (in call) | verify gas, Sepolia | tx gas, mainnet | tx gas, Sepolia | calldata B | L1 data units | mainnet fee (ETH) | mainnet fee (USD)¹ | × ECDSA fee | data share of fee | per-key setup (mainnet) | one-time deploy (mainnet) | first / last tx (mainnet) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ECDSA secp256k1 (ecrecover) | classical baseline | classical | 3,116 | 3,116 | 29,710 | 29,708 | 292 | 3,400 | 1.509e-07 | $0.00023 | 1.0× | 1.51 % | none | none (precompile) | `0x4626ace2…` / `0xcefd6ddc…` |
| P-256 (precompile 0x100) | classical baseline | classical | 7,016 | 7,016 | 34,260 | 34,256 | 324 | 3,869 | 1.739e-07 | $0.00027 | 1.2× | 1.50 % | none | none (precompile) | `0x1ee87d61…` / `0x76d721d0…` |
| ML-DSA-44, Fireblocks | NIST FIPS 204 | NIST cat. 2 | 1,226,545 | 1,226,356 | 1,291,739 | 1,291,482 | 2,820 | 36,239 | 6.487e-06 | $0.00995 | 43.0× | 0.39 % | 4,434,501 gas / 2.23e-05 ETH | 9,891,350 gas / 4.96e-05 ETH | `0xcaf031ef…` / `0xae46175b…` |
| ML-DSA-44, ZKNox ETHDILITHIUM | NIST FIPS 204 | NIST cat. 2 | 8,089,083 | 8,091,765 | 8,154,862 | 8,157,488 | 2,948 | 36,387 | 4.087e-05 | $0.06272 | 270.8× | 0.06 % | 4,837,711 gas / 2.44e-05 ETH | 3,178,493 gas / 1.60e-05 ETH | `0x580968ba…` / `0x0d1ef1e1…` |
| ML-DSA-44, ZKNox ETHDILITHIUM (Keccak) | EVM-tuned | NIST cat. 2 (not interoperable) | 4,832,841 | 4,831,843 | 4,898,956 | 4,897,931 | 2,948 | 36,780 | 2.452e-05 | $0.03763 | 162.5× | 0.11 % | 4,837,771 gas / 2.44e-05 ETH | 2,483,551 gas / 1.25e-05 ETH | `0x3f23e54d…` / `0x1e97f03f…` |
| Falcon-512, ZKNox | NIST (SHAKE) | NIST level 1 | 3,688,210 | 3,625,795 | 3,745,942 | 3,683,558 | 2,596 | 31,852 | 1.876e-05 | $0.02878 | 124.3× | 0.12 % | none | 2,355,612 gas / 1.18e-05 ETH | `0x9216ab0a…` / `0x7fab429a…` |
| ETHFALCON (Keccak) | EVM-tuned | level 1 (not interoperable) | 1,338,241 | 1,338,256 | 1,395,978 | 1,396,047 | 2,596 | 31,817 | 7.003e-06 | $0.01075 | 46.4× | 0.32 % | none | 1,587,216 gas / 7.98e-06 ETH | `0xd0a19336…` / `0xe519f218…` |
| EPERVIER (recovery) | NIST (SHAKE) | level 1 | 3,762,703 | 3,825,967 | 3,818,448 | 3,881,654 | 2,628 | 31,847 | 1.912e-05 | $0.02933 | 126.7× | 0.12 % | none | 1,825,945 gas / 9.18e-06 ETH | `0x9bc9b76f…` / `0xcaa2b54c…` |
| ETHEPERVIER (recovery, Keccak) | EVM-tuned | level 1 (not interoperable) | 1,564,588 | 1,564,411 | 1,620,194 | 1,620,024 | 2,628 | 31,812 | 8.124e-06 | $0.01247 | 53.8× | 0.28 % | none | 991,615 gas / 4.99e-06 ETH | `0x6d0e4bcb…` / `0xf7337782…` |

¹ ETH/USD = 1534.57 (Coinbase spot, 2026-12-24T19:31Z). Mainnet means are over the 5 valid-signature transactions per scheme (cases 0–4); Sepolia means are over 15. Fee = gasUsed × effectiveGasPrice + L1 data fee from each receipt; mainnet effective gas price was 5.000–5.016M wei (≈ 0.005 gwei), L1 data price ≈ 0.11–0.12 gwei. The Falcon-family contracts are built with their upstream toolchain (solc 0.8.25 / cancun) on both networks; the others with solc 0.8.30 / osaka.


Per-scheme CSVs with all transaction hashes: `bench/results/mainnet/*_mainnet.csv`; deployment costs: `bench/results/mainnet/deploy_costs_mainnet.csv`. Figures are for the contracts deployed at the addresses listed in the README; Falcon-512, ETHFALCON, EPERVIER and ETHEPERVIER were built with their upstream toolchain (solc 0.8.25 / cancun), the others with solc 0.8.30 / osaka.

### What the mainnet data say
1. **Cost in dollars, today.** At 5.0M wei (≈ 0.005 gwei) a verification transaction costs $0.010 (Fireblocks ML-DSA-44, the cheapest ML-DSA-44) to $0.063 (ZKNox NIST ML-DSA-44), against $0.0002 for ECDSA; ETHFALCON, ETHEPERVIER and Fireblocks are ≈ 1 cent, the NIST-mode Falcon/EPERVIER ≈ 3 cents. So on Base today a post-quantum signature verified in the EVM costs between about one and six US cents — the hypothesis ("cents") holds at this gas price, 43× to 271× the ECDSA fee. It is proportional to the gas price: at the 12M-wei cap used above the same transactions would cost 2.4× as much.
2. **Execution dominates; the data fee is ≈ 0.2 % of the total.** Measured from the receipts: data fee / total fee is 0.06–0.39 % for the seven PQ verifiers, 0.14 % over the 54 measurement transactions, 1.5 % for the two classical baselines, and 0.22 % over everything paid (deployments included: 2.06e-6 of 9.349e-4 ETH). The pre-launch estimate from the fee oracle (0.2–0.7 %) is confirmed by real transactions: calldata is not what makes PQ verification expensive on Base today; execution gas is.
3. **Sepolia gas transfers to mainnet exactly.** Per-case verification gas on mainnet equals Sepolia's for all nine schemes (0 gas difference in all 54 cases) now that both networks run the same builds. The projection and cost conclusions from Sepolia stand; Sepolia fees in ETH do not (testnet gas prices, different L1 price). Whole-transaction gas differs by a few tens of gas between networks (+24 Falcon, −12 ETHEPERVIER) only because the zero/non-zero byte mix of the verifier address in the calldata differs.
4. **The two gas modes of the SHAKE (NIST) Falcon and EPERVIER verifiers also appear on mainnet**, in the same places predicted from the hash-to-point block count (`results/mainnet/h2p_blocks_mainnet.txt`): Falcon 8 blocks 3,453,700 (n = 1) vs 9 blocks 3,687,573–3,689,533 (n = 5), gap ≈ 234.5k; EPERVIER 8 blocks 3,713,294–3,715,499 (n = 4) vs 9 blocks 3,951,517–3,954,457 (n = 2), gap ≈ 238.2k; the ranges do not overlap, and Sepolia gaps were ≈ 234.2k and ≈ 237.9k.
5. **Rejecting an invalid signature costs the same as accepting one** on every verifier measured on mainnet (one invalid case per scheme: Fireblocks 1,226,262 vs 1,226,262–1,227,736 valid; ETHFALCON 1,338,315 vs 1,337,485–1,339,833; the two NIST-mode verifiers fall in the gas mode their hash-to-point predicts). The EPERVIER early revert on a wrong hint was only measured on Sepolia (n = 1 per variant).
6. **Real cost of the whole mainnet programme: 9.349e-4 ETH ($1.43 at ETH/USD 1534.57)** — 12 deployments 1.840e-4 ETH, 54 measurements 7.510e-4 ETH — against the 1.121e-3 ETH estimated beforehand at the then-current 6.0M wei (the price paid was 5.0M wei; execution gas was within 0.1 % of the estimate).

# Base Sepolia runs (testnet, preceding the mainnet measurement)

## Fireblocks ML-DSA-44 on Base Sepolia (NIST FIPS 204, pure mode, empty context)

Setup (once): helper 4,716,322 gas, expanded-key blob 4,434,501 gas (per key), verifier 5,175,028 gas, harness 159,479 gas.

20 transactions (15 valid, 5 invalid), blocks 76032853–76032854, sender nonces 261–280. Raw data: `bench/results/fireblocks_mldsa44_sepolia.csv`,
statistics: `bench/results/fireblocks_mldsa44_sepolia.stats.txt`.

| | valid (n=15) | invalid (n=5) |
|---|---:|---:|
| gasUsed, mean (min–max) | 1,291,482 (1,290,456–1,293,014) | 1,291,479 (1,290,885–1,291,997) |
| verify gas, mean | 1,226,356 | 1,226,302 |
| total fee, mean (ETH) | 9.185e-6 | 9.188e-6 |
| of which L1 data fee, mean (ETH) | 1.43e-7 (1.55 %) | 1.43e-7 (1.56 %) |
| calldata | 2,820 bytes | 2,820 bytes |

- **Balance validation:** Σ receipt fees = 183,711,657,252,398 wei = `balance(76032852) − balance(76032854)`; difference **0 wei**; sender nonce advanced by exactly 20.
- **Invalid signatures cost the same as valid ones** (no early exit in the verifier), so rejection is not cheaper.
- At ETH/USD 1,580.74 (Coinbase spot, 2026-12-24T16:09Z) a mean transaction is ≈ $0.0145. Testnet gas prices; mainnet figures pending.
- On Sepolia, execution is ≈ 98.4 % of the fee and the L1 data fee ≈ 1.6 %.

## Baselines and comparison (Base Sepolia, same harness, same method)

All three runs: 20 transactions (15 valid + 5 invalid), analysed identically (sorted by nonce, calldata matched to the fixture case,
`Verified.ok` equal to the fixture's expectation for all 20, fee = `gasUsed × effectiveGasPrice + l1Fee`). Balance validation, per run:
Σ receipt fees equals `balance(pre) − balance(post)` with **0 wei difference** and a sender nonce delta of exactly 20
(ECDSA blocks 76035302–03, P-256 blocks 76035362–63, ML-DSA-44 blocks 76032853–54). Raw data and tx hashes: `bench/results/*.csv`; forge
broadcasts: `bench/broadcasts/`.

| scheme | variant | gas per tx | gas in call | calldata (B) | total fee (ETH) | data fee share | total fee (USD)¹ | × ECDSA fee | × ECDSA gas |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ecdsa-secp256k1 | baseline | 29,708 | 3,116 | 292 | 1.911e-07 | 6.7 % | $0.000302 | 1.0× | 1.0× |
| p256-precompile | baseline | 34,256 | 7,016 | 324 | 2.195e-07 | 6.4 % | $0.000347 | 1.1× | 1.2× |
| fireblocks-mldsa44 | NIST | 1,291,482 | 1,226,356 | 2,820 | 9.185e-06 | 1.6 % | $0.014519 | 48.1× | 43.5× |

¹ ETH/USD = 1580.74 (Coinbase spot, 2026-12-24T16:09Z). Means over the valid-signature transactions (n=15); invalid signatures cost the same within noise. Base Sepolia (testnet gas prices).

Every row includes the same harness overhead (≈2.5–3.0k gas outside the verifier call plus the 21,000 base gas), so the multiples are for a
whole transaction calling the harness, not for the bare verification. An ordinary account sending an ECDSA transaction would not pay the
harness or the `ecrecover` call; the ECDSA row is a like-for-like baseline, not the cost of a normal transfer.

### P-256 precompile: which price does Base charge?

Gas inside the call (`gasLeftBefore − gasLeftAfter` around the STATICCALL): `ecrecover` 3,116 and P-256 at `0x100` 7,016, identical for valid and invalid inputs.
`ecrecover` costs a flat 3,000, so the call overhead is 116 gas (warm-account access plus gas reads). Subtracting that same overhead from P-256:

**7,016 − 116 = 6,900 gas, the EIP-7951 price. It is not the RIP-7212 price of 3,450.**

The same numbers come out of a local revm run (7,016), and the earlier `eth_estimateGas` figure (~7,251 above intrinsic) was only an upper bound.
This assumes both precompiles are warm and incur the same call overhead, which holds here (same harness, same call path). Failing inputs are charged the full price.
Address: `0x0000000000000000000000000000000000000100` on Base Sepolia (and answers valid vectors on mainnet, see `bench/reproduction.md`; mainnet gas is not yet measured).

### Where the gas of a transaction goes

| | ECDSA | P-256 | ML-DSA-44 (Fireblocks) |
|---|---:|---:|---:|
| gasUsed | 29,712 | 34,262 | 1,291,504 |
| base 21,000 + calldata (16/4 gas per byte) | 24,040 | 24,684 | 62,196 |
| call incl. precompile / verifier | 3,116 | 7,016 | 1,226,262 |
| harness dispatch, calldata copy, event | 2,556 | 2,562 | 3,046 |
| EIP-7623 calldata floor (not binding) | 28,600 | 30,210 | 123,990 |

(First transaction of each run. `gasUsed` is above the floor in all three, so the calldata floor does not set the gas used.)


## ZKNox verifiers on Base Sepolia (120 transactions)

One broadcast of 120 transactions (six fixtures × 15 valid + 5 tampered), blocks 76068374–76068468, sender nonces 329–448 (nonce delta 120). Same method as above:
sorted by nonce, calldata of every transaction matched to its fixture case, `Verified.ok` equal to the expectation in all 120 (no mismatches), fee from the receipt with `l1Fee`.
**Whole-run balance validation: Σ fees = balance(76068373) − balance(76068468), difference 0 wei.** Per-tandem statistics in `bench/results/zknox_*_sepolia.stats.txt`.
(Slices share blocks, so the balance check is done once over the whole run by `bench/scripts/validate_run.py`.)

### Main table (nine schemes)

| scheme | variant | security level | sig bytes (sent) | key bytes | verify gas (in call) | data bytes (tx calldata) | L1 data gas (units)² | tx gas | measured fee (ETH) | measured fee (USD)¹ | data share of fee² | per-key setup | one-time deploy | first / last tx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ECDSA secp256k1 (ecrecover) | classical baseline | classical | 96 | 20 (address) | 3,116 | 292 | 3,453 | 29,708 | 1.911e-07 | $0.00030 | 6.7 % | none | none (precompile) | `0x7e8f4070…` / `0x41a9689c…` |
| P-256 (precompile 0x100) | classical baseline | classical | 64 | 64 (x,y) in calldata | 7,016 | 324 | 3,922 | 34,256 | 2.195e-07 | $0.00035 | 6.4 % | none | none (precompile) | `0x50a4e853…` / `0x0be16a19…` |
| ML-DSA-44, Fireblocks | NIST FIPS 204 | NIST cat. 2 | 2,420 | 20,545 stored as code | 1,226,356 | 2,820 | 36,242 | 1,291,482 | 9.185e-06 | $0.01452 | 1.6 % | 4,434,501 gas / 2.77e-05 ETH | 9,891,350 gas / 6.01e-05 ETH | `0xff68ad05…` / `0xa6de6b6c…` |
| ML-DSA-44, ZKNox ETHDILITHIUM | NIST FIPS 204 | NIST cat. 2 | 2,420 | 22,401 stored as code | 8,091,765 | 2,948 | 36,387 | 8,157,488 | 4.910e-05 | $0.07761 | 0.0 % | 4,837,711 gas / 2.91e-05 ETH | 3,178,493 gas / 1.91e-05 ETH | `0x43e041ea…` / `0xa0381a9e…` |
| ML-DSA-44, ZKNox ETHDILITHIUM (Keccak) | EVM-tuned | NIST cat. 2 (not interoperable) | 2,420 | 22,401 stored as code | 4,831,843 | 2,948 | 36,818 | 4,897,931 | 2.965e-05 | $0.04687 | 0.0 % | 4,837,771 gas / 2.91e-05 ETH | 2,483,551 gas / 1.49e-05 ETH | `0xc6bc3dd7…` / `0x1ad0abfe…` |
| Falcon-512, ZKNox | NIST (SHAKE) | NIST level 1 | 1,064 | 1,024 in calldata | 3,625,795 | 2,596 | 31,911 | 3,683,558 | 2.210e-05 | $0.03494 | 0.0 % | none | 2,355,612 gas / 1.41e-05 ETH | `0xb3e20fe0…` / `0x94364887…` |
| ETHFALCON (Keccak) | EVM-tuned | level 1 (not interoperable) | 1,064 | 1,024 in calldata | 1,338,256 | 2,596 | 31,914 | 1,396,047 | 8.376e-06 | $0.01324 | 0.0 % | none | 1,587,216 gas / 9.52e-06 ETH | `0xe7ddda44…` / `0xa9bb3525…` |
| EPERVIER (recovery) | NIST (SHAKE) | level 1 | 2,120 | none (recovers address) | 3,825,967 | 2,628 | 31,861 | 3,881,654 | 2.329e-05 | $0.03682 | 0.0 % | none | 1,825,945 gas / 1.10e-05 ETH | `0x3aa105be…` / `0x841125b0…` |
| ETHEPERVIER (recovery, Keccak) | EVM-tuned | level 1 (not interoperable) | 2,120 | none (recovers address) | 1,564,411 | 2,628 | 31,875 | 1,620,024 | 9.720e-06 | $0.01537 | 0.0 % | none | 991,615 gas / 5.95e-06 ETH | `0x722706a4…` / `0xe31fa5e8…` |

¹ ETH/USD = 1580.74 (Coinbase spot, 2026-12-24T16:09Z). Means over the 15 valid-signature transactions per scheme (Base Sepolia, testnet gas prices ≈ 0.006–0.007 gwei). All tx hashes in `bench/results/*.csv`.
² The L1 data fee is `l1GasUsed × L1 price`; the L1 price of Sepolia fell ~12× between the Fireblocks/baseline runs (≈0.97 gwei, 16:07–16:15Z) and the ZKNox runs (≈0.079 gwei, 18:05Z), so the *data share* and the *total fee* are **not comparable across runs made at different times**. `L1 data gas (units)` is stable per byte count and is the comparable data-cost measure; execution gas and `verify gas` are unaffected.


Sizes: "sig bytes (sent)" is what the harness transaction carries, not the standard encoding: ECDSA is three 32-byte words; Falcon is the 40-byte salt plus 32 words of the expanded `s2`
(the NIST Falcon-512 signature is up to 666 bytes compressed); EPERVIER adds a second 32-word vector and a hint. Standard ML-DSA-44 is 2,420 B signature / 1,312 B public key; the
verifiers need the key *expanded* (≈20–22 KB) and store it as contract code. `verify gas` is `gasleft()` before minus after the call and includes ≈116 gas of call overhead.

### Findings from these runs (Sepolia, testnet gas prices)

1. **Cost of rejecting an invalid signature.** For Fireblocks, ZKNox Dilithium (both variants), Falcon and ETHFALCON, an invalid signature costs the same as a valid one (differences within ≈ 1 %, which is the spread between valid signatures too).
   **Exception: EPERVIER with a wrong recovery hint reverts early**: 3,388,534 vs ≈ 3.72M gas (−9 %) on NIST and 1,024,140 vs ≈ 1.564M (−35 %) on the Keccak variant. This is one tampered case of each
   kind (n = 1), so the size of the saving is indicative.
2. **The SHAKE (NIST) Falcon and EPERVIER verifiers have two gas modes**, ≈ 3.45M and ≈ 3.69M for Falcon-512 and ≈ 3.71M and ≈ 3.95M for EPERVIER (a gap of ≈ 235–240k), for valid and invalid inputs alike
   (so it depends on the input, not on validity). The Keccak variants do not (standard deviation 735 and 467 gas) and neither do the Dilithium variants. The gap is the size of one extra Keccak-f permutation,
   The cause was tested by prediction, not by tracing the contract: `bench/scripts/h2p_blocks.py` recomputes, for each input, how many 136-byte SHAKE256 blocks the hash-to-point step needs to obtain 512 samples below 61445 (rejection sampling).
   Cases needing 8 blocks cost 3,452,475–3,455,415 gas (Falcon, n = 7) and 3,713,294–3,715,989 (EPERVIER, n = 10); cases needing 9 blocks cost 3,687,573–3,689,533 (n = 13) and 3,951,517–3,954,457 (n = 9). The two groups do not overlap in any of the 39 cases,
   and the gap (≈ 234k and ≈ 238k gas) is the cost of one extra squeezed block (one more Keccak-f permutation plus sampling). The split is fully explained by the block count (`bench/results/h2p_blocks.txt`); I did not count permutations inside an execution trace.
3. **Execution dominates the fee on Base.** At the testnet prices seen, execution is > 98 % of the fee for every verifier above 1M gas. The data share depends on the L1 price at the time of the run
   (Sepolia's L1 price fell ~12× between the first and the ZKNox runs), so use `L1 data gas (units)` to compare data cost across runs; mainnet L1 data fees from the oracle are much smaller than execution (see the mainnet section).
4. **Calldata is not the discriminating factor between these schemes today**: all nine schemes' transactions carry 0.3–2.9 KB. Setup cost is: the per-key expanded-key deposit costs 4.4–4.8M gas for both ML-DSA verifiers; the Falcon/EPERVIER verifiers need no per-key setup but take the 1 KB key in calldata.

### Two disclosures

- **forge's records and console mislabel contracts.** In the Falcon deployment, forge printed (and saved in its broadcast file) names and gas figures paired with the wrong addresses. The deployed contracts are correct: runtime code at all six verifier addresses is byte-identical
  to the freshly compiled artifact, the two key pointers hold exactly `0x00 ‖ expanded key`, and `eth_call`s with valid vectors accept in the right verifier and reject in the cross-variant one. Setup costs are therefore taken from the receipt's own `contractAddress` (`bench/scripts/setup_costs.py`), not from forge's labels.
- **Toolchain of the Falcon family.** The first Sepolia run built the four Falcon-family verifiers with solc 0.8.30 / osaka instead of their upstream 0.8.25 / cancun (effect on gas ≤ 0.11 %). They were redeployed on Sepolia with the upstream toolchain, remeasured (80 transactions, whole-range balance check 0 wei), and the tables below use the new run; the earlier run is archived in `bench/results/archive_osaka_build/` and described in `reproduction.md`. Since then Sepolia and mainnet share the build, and per-case verification gas is identical on both networks (0 gas difference in all 24 mainnet cases of the four variants).

### Setup costs measured on Sepolia (`bench/results/setup_costs_sepolia.csv`)

| item | gas | fee (ETH) |
|---|---:|---:|
| Fireblocks Keccak helper (once per chain) | 4,716,322 | 2.86e-5 |
| Fireblocks verifier | 5,175,028 | 3.15e-5 |
| Fireblocks key (20,545 B as code, per key) | 4,434,501 | 2.77e-5 |
| ZKNox Dilithium NIST verifier / `setKey` (per key) | 3,178,493 / 4,837,711 | 1.91e-5 / 2.91e-5 |
| ZKNox Dilithium Keccak verifier / `setKey` (per key) | 2,483,551 / 4,837,771 | 1.49e-5 / 2.91e-5 |
| ZKNox Falcon-512 / ETHFALCON verifier | 2,355,612 / 1,587,216 | 1.41e-5 / 9.52e-6 |
| ZKNox EPERVIER / ETHEPERVIER verifier | 1,825,945 / 991,615 | 1.10e-5 / 5.95e-6 |

Total of the 12 setup transactions: 2.22e-4 ETH (the Falcon-family rows are from the upstream-toolchain redeployment).

### Measured verification cost (chart)

![measured verification gas](results/chart_measured_verify_gas.svg)

Generated by `bench/scripts/projections.py` from the CSVs. ECDSA and P-256 are too small to show at this scale; their values are printed.

## PROJECTIONS (not measurements)

Method: take the measured transaction and replace only the cost of the verification call by the price a proposal specifies; keep calldata and every other overhead as measured, add the calldata a precompile needs that the contract-based verifiers don't (the public key travels in the call), and apply the EIP-7623 calldata floor, which becomes the binding constraint once verification is cheap (it is active on Base: `eth_estimateGas` for 10 kB of non-zero calldata to an EOA returns ≈ 425k, not the 181k of the standard formula, on Base Sepolia and mainnet; for the first valid transaction of each of the nine schemes the floor, computed from the actual calldata, is below the gas used, so it did not apply to the measurements; ECDSA is the closest case, 28,570 vs 29,700).
`projected tx gas = max( measured tx gas − measured verify gas + calls × 116 + proposed gas + 16 × extra key bytes ,  21,000 + 10 × calldata tokens )`, extra key bytes priced as non-zero (so the floor is an upper estimate if the real key has zero bytes).
Each EIP was read in full on 2026-12-24 (all Drafts; prices and addresses can change). Rows: `results/projections.csv`; fee projections in `results/projections.txt` (execution at the mainnet price actually paid, 5.0M wei, and the L1 data fee at the mainnet price per data-gas unit measured in the 54 transactions, with the extra key bytes at 16 units each).

**EIP-8051 changed on 2026-12-10, and both revisions matter.** Until commit [`1ccf659daf`](https://github.com/ethereum/EIPs/commit/1ccf659daf5f874b7b56b49c3f2cfafcd2e47605) (2026-02-06) it specified ML-DSA-44 (`VERIFY_MLDSA` 0x12) and the Keccak variant ML-DSA-ETH (`VERIFY_MLDSA_ETH` 0x13) at 4,500 gas each, input `message(32) ‖ signature(2420) ‖ expanded public key(20,512)` ("this EIP only covers NIST level II"; EIP-8355 and arXiv 2611.08108 still describe it that way).
Since commit [`bdec619add`](https://github.com/ethereum/EIPs/commit/bdec619add117cc7d79d21a0d6551216016b4104) (2026-12-10, "Eip 8051 mldsa65 87") it covers **ML-DSA-65 and ML-DSA-87 only** (17,000 / 27,000 gas, standard compressed keys) and states "ML-DSA-44 … is left out on purpose". So there is no current EIP-8051 price for ML-DSA-44; the superseded one is shown for comparison and labelled as such.

| proposal | what it prices (as written) | applies to | projected tx gas | binding term | measured tx gas |
|---|---|---|---:|---|---:|
| EIP-8355 | ML-DSA-44 at 0x12: 6500 + 6·⌈msg/32⌉ = 6,506 for our short messages; input `pubkey(1,312) ‖ sig ‖ message`, standard compressed key | ML-DSA-44 NIST | Fireblocks 175,670 / ZKNox 177,100 | calldata floor (standard formula gives 92,420 / 93,017) | 1,291,482 / 8,157,488 |
| EIP-8051 (superseded revision) | ML-DSA-44 and ML-DSA-ETH at 4,500 gas, 20,512 B expanded key in calldata | ML-DSA-44 NIST / Keccak | 943,670 (Fireblocks), 945,100 (ZKNox NIST), 945,850 (ZKNox Keccak) | calldata floor (standard formula ≈ 398k) | 1,291,482 / 8,157,488 / 4,897,931 |
| EIP-8051 (current revision) | ML-DSA-65 / 87, 17,000 / 27,000 gas | not ML-DSA-44 | – | – | – |
| EIP-8052 | Falcon-512: hash-to-point (SHAKE256) 1,000 + core 2,000 = 3,000, two calls; Keccak-PRNG hash-to-point alternative unspecified in detail | Falcon-512 (SHAKE) | 105,430 | calldata floor (standard formula gives 60,995) | 3,683,558 |

![projection](results/chart_projection_tx_gas.svg)

Reading it correctly:

- **With cheap verification, the transaction is priced by its calldata, not by verification**: the EIP-7623 floor binds in every projected row. The 8355 proposal makes a ML-DSA-44 transaction 7× (Fireblocks) to 46× (ZKNox NIST) cheaper in gas than today's contract verifiers; the superseded 8051 revision, which needed the 20.5 kB expanded key in calldata, would be only ≈ 1.4× (Fireblocks) to 8.6× (ZKNox NIST) cheaper, since carrying the key costs about as much as verifying in Fireblocks' contract.
- **A change of regime, with numbers (mainnet prices, ETH/USD 1534.57 @ 2026-12-24T19:31Z).** Today execution is 99.6 % of a Fireblocks ML-DSA-44 verification's fee (6.49e-6 ETH, $0.0100). Under EIP-8355's price the projected fee is 9.18e-7 ETH ($0.0014, 7.1× lower), of which the L1 data fee is 4.3 % and the rest is execution that is now set by the calldata floor, not by verification (ZKNox NIST: 4.09e-5 → 9.26e-7 ETH, 44×; Falcon-512 under EIP-8052, lower bound: 1.88e-5 → 5.50e-7 ETH, 34×). Under the superseded 8051 revision the 20.5 kB key would have kept the fee at ≈ 5.0e-6 ETH ($0.0076) for all three ML-DSA-44 variants, 1.3× lower than Fireblocks today. So a cheap precompile moves the cost from verification to bytes (calldata floor and data fee): once verification costs ≈ 6.5k gas, what remains is what the transaction carries, and the size of the key or signature the precompile takes as input decides the cost.
- Falcon is a **lower bound**: two precompile calls are counted, but the proposal's native signature/key encodings (compressed signature, 896-byte key) differ from the measured 1,064 B / 1,024 B payloads and the measured calldata is left unchanged (so the floor shown is that of the measured transaction).
- No projection for EPERVIER/ETHEPERVIER or ETHFALCON (no proposal prices them; EIP-8052 leaves the Keccak-PRNG counter details unspecified).
- These are proposals' prices, not benchmarked client implementations.

## Scope and limitations of this report

- Measured on 2026-12-24 at one gas price (≈ 0.005 gwei on mainnet) and one ETH price; all USD figures carry their date and source and scale with both. L1 data prices vary over time (Sepolia's moved 12× within two hours), so use gas and `L1 data gas (units)` to compare across runs.
- Mainnet: 5 valid + 1 invalid signature per scheme, one key per scheme, public throwaway test keys. Sepolia: 20 per scheme. Statistics over so few mainnet cases are descriptive; the Sepolia runs carry the distributions.
- The EPERVIER early revert on a wrong hint is measured once per variant on Sepolia only. Invalid-signature costs on mainnet are n = 1 per scheme.
- The hash-to-point explanation of the two Falcon/EPERVIER gas modes is by off-chain prediction of the SHAKE block count, not by an on-chain trace.
- Projections apply the prices written in Draft EIPs to measured transactions; no client has benchmarked those prices. The superseded EIP-8051 revision is shown for comparison only.
- Not measured: `mldsa-verity` (pinned, not integrated), ML-DSA-65/87, any account abstraction or wallet flow. The vault is not part of this report.
