# BaseLatch (`latch-pq`)

A lattice-based latch for Base: (1) a reproducible benchmark of what post-quantum signature verification costs on Base, in gas and dollars; (2) a minimal vault whose funds can only move with a valid ML-DSA-44 (FIPS 204) signature.

>  **Work in progress. Experimental and unaudited, including the upstream verifiers. Not for real funds.**
>
> The vault and every upstream verifier it uses are unaudited research code. Testnet or symbolic amounts only. This is not a product.

## Benchmark results

_Pending — see `bench/REPORT.md` once measurements exist._

## Deployed addresses

_None yet._

## Limitations

_To be filled in as results arrive._

## Related work

- [arXiv 2611.08108](https://arxiv.org/abs/2611.08108), *Post-Quantum Authentication of IoT Data on Ethereum: Signatures, the Calldata Floor, and Device-Signed Merkle Roots*: studies EVM verification of hash-based (LMS/HSS) signatures under Ethereum's calldata floor and transaction cap. This project is complementary: it measures lattice-based verifiers (ML-DSA, Falcon) on **Base**, where execution gas is cheap and the L2 data fee is the extra term that matters.

## Credits

_Upstream verifiers (with pinned commits and licenses) will be credited here: Fireblocks ML-DSA-44, ZKNox ETHFALCON, ZKNox ETHDILITHIUM._
