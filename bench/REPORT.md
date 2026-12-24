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
