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
