# Benchmark report (draft, in progress)

> Experimental research. All verifiers measured here are unaudited. Numbers below are Base **Sepolia** only; no mainnet transaction has been sent.
> Dollar figures are secondary and dated; gas and ETH are the primary units.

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
| Falcon-512, ZKNox | NIST (SHAKE) | NIST level 1 | 1,064 | 1,024 in calldata | 3,625,967 | 2,596 | 31,911 | 3,683,754 | 2.245e-05 | $0.03549 | 0.0 % | none | 2,366,071 gas / 1.42e-05 ETH | `0x158b30d6…` / `0xb6c6af8c…` |
| ETHFALCON (Keccak) | EVM-tuned | level 1 (not interoperable) | 1,064 | 1,024 in calldata | 1,338,427 | 2,596 | 31,914 | 1,396,218 | 8.519e-06 | $0.01347 | 0.1 % | none | 1,597,673 gas / 9.61e-06 ETH | `0xacfb7e94…` / `0x2af32029…` |
| EPERVIER (recovery) | NIST (SHAKE) | level 1 | 2,120 | none (recovers address) | 3,827,670 | 2,628 | 31,888 | 3,883,357 | 2.363e-05 | $0.03736 | 0.0 % | none | 1,830,697 gas / 1.10e-05 ETH | `0xb5773d2b…` / `0xf3ff9870…` |
| ETHEPERVIER (recovery, Keccak) | EVM-tuned | level 1 (not interoperable) | 2,120 | none (recovers address) | 1,566,113 | 2,628 | 31,879 | 1,621,726 | 9.741e-06 | $0.01540 | 0.1 % | none | 996,374 gas / 5.99e-06 ETH | `0xb56fbf65…` / `0x01b783a8…` |

¹ ETH/USD = 1580.74 (Coinbase spot, 2026-12-24T16:09Z). Means over the 15 valid-signature transactions per scheme (Base Sepolia, testnet gas prices ≈ 0.006–0.007 gwei). All tx hashes in `bench/results/*.csv`.
² The L1 data fee is `l1GasUsed × L1 price`; the L1 price of Sepolia fell ~12× between the Fireblocks/baseline runs (≈0.97 gwei, 16:07–16:15Z) and the ZKNox runs (≈0.079 gwei, 18:05Z), so the *data share* and the *total fee* are **not comparable across runs made at different times**. `L1 data gas (units)` is stable per byte count and is the comparable data-cost measure; execution gas and `verify gas` are unaffected.


Sizes: "sig bytes (sent)" is what the harness transaction carries, not the standard encoding: ECDSA is three 32-byte words; Falcon is the 40-byte salt plus 32 words of the expanded `s2`
(the NIST Falcon-512 signature is up to 666 bytes compressed); EPERVIER adds a second 32-word vector and a hint. Standard ML-DSA-44 is 2,420 B signature / 1,312 B public key; the
verifiers need the key *expanded* (≈20–22 KB) and store it as contract code. `verify gas` is `gasleft()` before minus after the call and includes ≈116 gas of call overhead.

### Findings from these runs (Sepolia, testnet gas prices)

1. **Cost of rejecting an invalid signature.** For Fireblocks, ZKNox Dilithium (both variants), Falcon and ETHFALCON, an invalid signature costs the same as a valid one (differences within ≈ 1 %, which is the spread between valid signatures too).
   **Exception: EPERVIER with a wrong recovery hint reverts early**: 3,388,706 vs ≈ 3.72M gas (−9 %) on NIST and 1,024,311 vs ≈ 1.566M (−35 %) on the Keccak variant. This is one tampered case of each
   kind (n = 1), so the size of the saving is indicative.
2. **The SHAKE (NIST) Falcon and EPERVIER verifiers have two gas modes**, ≈ 3.45M and ≈ 3.69M for Falcon-512 and ≈ 3.71M and ≈ 3.95M for EPERVIER (a gap of ≈ 235–240k), for valid and invalid inputs alike
   (so it depends on the input, not on validity). The Keccak variants do not (standard deviation 735 and 467 gas) and neither do the Dilithium variants. The gap is the size of one extra Keccak-f permutation,
   The cause was tested by prediction, not by tracing the contract: `bench/scripts/h2p_blocks.py` recomputes, for each input, how many 136-byte SHAKE256 blocks the hash-to-point step needs to obtain 512 samples below 61445 (rejection sampling).
   Cases needing 8 blocks cost 3,452,647–3,455,587 gas (Falcon, n = 7) and 3,714,997–3,717,692 (EPERVIER, n = 10); cases needing 9 blocks cost 3,687,745–3,689,705 (n = 13) and 3,953,220–3,956,160 (n = 9). The two groups do not overlap in any of the 39 cases,
   and the gap (≈ 234k and ≈ 238k gas) is the cost of one extra squeezed block (one more Keccak-f permutation plus sampling). The split is fully explained by the block count (`bench/results/h2p_blocks.txt`); I did not count permutations inside an execution trace.
3. **Execution dominates the fee on Base.** At the testnet prices seen, execution is > 98 % of the fee for every verifier above 1M gas. The data share depends on the L1 price at the time of the run
   (Sepolia's L1 price fell ~12× between the first and the ZKNox runs), so use `L1 data gas (units)` to compare data cost across runs; mainnet L1 data fees from the oracle are much smaller than execution (see `mainnet_estimate_*.txt`).
4. **Calldata is not the discriminating factor between these schemes today**: all nine schemes' transactions carry 0.3–2.9 KB. Setup cost is: the per-key expanded-key deposit costs 4.4–4.8M gas for both ML-DSA verifiers; the Falcon/EPERVIER verifiers need no per-key setup but take the 1 KB key in calldata.

### Two disclosures

- **forge's records and console mislabel contracts.** In the Falcon deployment, forge printed (and saved in its broadcast file) names and gas figures paired with the wrong addresses. The deployed contracts are correct: runtime code at all six verifier addresses is byte-identical
  to the freshly compiled artifact, the two key pointers hold exactly `0x00 ‖ expanded key`, and `eth_call`s with valid vectors accept in the right verifier and reject in the cross-variant one. Setup costs are therefore taken from the receipt's own `contractAddress` (`bench/scripts/setup_costs.py`), not from forge's labels.
- **ETHFALCON was compiled with solc 0.8.30 / osaka instead of its own 0.8.25 / cancun** (see `reproduction.md`; effect on gas ≤ 0.1 %).

### Setup costs measured on Sepolia (`bench/results/setup_costs_sepolia.csv`)

| item | gas | fee (ETH) |
|---|---:|---:|
| Fireblocks Keccak helper (once per chain) | 4,716,322 | 2.86e-5 |
| Fireblocks verifier | 5,175,028 | 3.15e-5 |
| Fireblocks key (20,545 B as code, per key) | 4,434,501 | 2.77e-5 |
| ZKNox Dilithium NIST verifier / `setKey` (per key) | 3,178,493 / 4,837,711 | 1.91e-5 / 2.91e-5 |
| ZKNox Dilithium Keccak verifier / `setKey` (per key) | 2,483,551 / 4,837,771 | 1.49e-5 / 2.91e-5 |
| ZKNox Falcon-512 / ETHFALCON verifier | 2,366,071 / 1,597,673 | 1.42e-5 / 9.61e-6 |
| ZKNox EPERVIER / ETHEPERVIER verifier | 1,830,697 / 996,374 | 1.10e-5 / 5.99e-6 |

Total of the 12 setup transactions: 2.22e-4 ETH.

### Measured verification cost (chart)

![measured verification gas](results/chart_measured_verify_gas.svg)

Generated by `bench/scripts/projections.py` from the CSVs. ECDSA and P-256 are too small to show at this scale; their values are printed.

## PROJECTIONS (not measurements)

Method: take the measured transaction and replace only the cost of the verification call by the price a proposal specifies; keep calldata and every other overhead as measured, add the calldata a precompile needs that the contract-based verifiers don't (the public key travels in the call), and apply the EIP-7623 calldata floor, which becomes the binding constraint once verification is cheap (it is active on Base: `eth_estimateGas` for 10 kB of non-zero calldata to an EOA returns ≈ 425k, not the 181k of the standard formula, on Base Sepolia and mainnet; for the first valid transaction of each of the nine schemes the floor, computed from the actual calldata, is below the gas used, so it did not apply to the measurements; ECDSA is the closest case, 28,570 vs 29,700).
`projected tx gas = max( measured tx gas − measured verify gas + calls × 116 + proposed gas + 16 × extra key bytes ,  21,000 + 10 × calldata tokens )`, extra key bytes priced as non-zero (so the floor is an upper estimate if the real key has zero bytes).
Each EIP was read in full on 2026-12-24 (all Drafts; prices and addresses can change). Rows: `results/projections.csv`; execution-fee figures at 6.0M and 19.8M wei: `results/projections.txt`.

**EIP-8051 changed on 2026-12-10, and both revisions matter.** Until commit [`1ccf659daf`](https://github.com/ethereum/EIPs/commit/1ccf659daf5f874b7b56b49c3f2cfafcd2e47605) (2026-02-06) it specified ML-DSA-44 (`VERIFY_MLDSA` 0x12) and the Keccak variant ML-DSA-ETH (`VERIFY_MLDSA_ETH` 0x13) at 4,500 gas each, input `message(32) ‖ signature(2420) ‖ expanded public key(20,512)` ("this EIP only covers NIST level II"; EIP-8355 and arXiv 2611.08108 still describe it that way).
Since commit [`bdec619add`](https://github.com/ethereum/EIPs/commit/bdec619add117cc7d79d21a0d6551216016b4104) (2026-12-10, "Eip 8051 mldsa65 87") it covers **ML-DSA-65 and ML-DSA-87 only** (17,000 / 27,000 gas, standard compressed keys) and states "ML-DSA-44 … is left out on purpose". So there is no current EIP-8051 price for ML-DSA-44; the superseded one is shown for comparison and labelled as such.

| proposal | what it prices (as written) | applies to | projected tx gas | binding term | measured tx gas |
|---|---|---|---:|---|---:|
| EIP-8355 | ML-DSA-44 at 0x12: 6500 + 6·⌈msg/32⌉ = 6,506 for our short messages; input `pubkey(1,312) ‖ sig ‖ message`, standard compressed key | ML-DSA-44 NIST | Fireblocks 175,670 / ZKNox 177,100 | calldata floor (standard formula gives 92,420 / 93,017) | 1,291,482 / 8,157,488 |
| EIP-8051 (superseded revision) | ML-DSA-44 and ML-DSA-ETH at 4,500 gas, 20,512 B expanded key in calldata | ML-DSA-44 NIST / Keccak | 943,670 (Fireblocks), 945,100 (ZKNox NIST), 945,850 (ZKNox Keccak) | calldata floor (standard formula ≈ 398k) | 1,291,482 / 8,157,488 / 4,897,931 |
| EIP-8051 (current revision) | ML-DSA-65 / 87, 17,000 / 27,000 gas | not ML-DSA-44 | – | – | – |
| EIP-8052 | Falcon-512: hash-to-point (SHAKE256) 1,000 + core 2,000 = 3,000, two calls; Keccak-PRNG hash-to-point alternative unspecified in detail | Falcon-512 (SHAKE) | 105,430 | calldata floor (standard formula gives 61,019) | 3,683,754 |

![projection](results/chart_projection_tx_gas.svg)

Reading it correctly:

- **With cheap verification, the transaction is priced by its calldata, not by verification**: the EIP-7623 floor binds in every projected row. The 8355 proposal makes a ML-DSA-44 transaction 7× (Fireblocks) to 46× (ZKNox NIST) cheaper in gas than today's contract verifiers; the superseded 8051 revision, which needed the 20.5 kB expanded key in calldata, would be only ≈ 1.4× (Fireblocks) to 8.6× (ZKNox NIST) cheaper, since carrying the key costs about as much as verifying in Fireblocks' contract.
- The extra L1 data fee for the key bytes is not modelled (data fees are small next to execution on mainnet at today's prices, see `mainnet_estimate_*.txt`, but a 20 kB key per call is not negligible there).
- Falcon is a **lower bound**: two precompile calls are counted, but the proposal's native signature/key encodings (compressed signature, 896-byte key) differ from the measured 1,064 B / 1,024 B payloads and the measured calldata is left unchanged (so the floor shown is that of the measured transaction).
- No projection for EPERVIER/ETHEPERVIER or ETHFALCON (no proposal prices them; EIP-8052 leaves the Keccak-PRNG counter details unspecified).
- These are proposals' prices, not benchmarked client implementations.

### Not yet in this report
The `mldsa-verity` rows, mainnet measurements.
