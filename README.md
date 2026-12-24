# BaseLatch (`latch-pq`)

A reproducible measurement of what verifying a post-quantum signature costs on Base, in gas, ETH and dollars, with real transactions on Base Sepolia and Base mainnet.
A minimal vault whose funds can only move with a valid ML-DSA-44 (FIPS 204) signature, and the signer that drives it, are the second part: see [The vault](#the-vault).

> **Work in progress. Experimental and unaudited, including the upstream verifiers. Not for real funds.**
>
> Every verifier measured here is unaudited research code from third parties. Nothing in this repository is a product, and nothing here makes any account or fund "quantum-safe".

## Benchmark results (Base mainnet, 2026-12-24)

One transaction through a small measurement harness per signature; fee = `gasUsed × effectiveGasPrice + L1 data fee`, taken from each receipt (the sum over all 66 transactions of the run matches the wallet's balance drop to the wei). Means over 5 valid signatures per scheme (plus 1 invalid one, which costs the same). USD at ETH/USD 1534.57 (Coinbase spot, 2026-12-24T19:31Z); mainnet gas price was ≈ 0.005 gwei, so every dollar figure scales with the gas price of the day.

| scheme | verify gas (in call) | tx gas | fee (ETH) | fee (USD) | × ECDSA |
|---|---:|---:|---:|---:|---:|
| ECDSA secp256k1 (ecrecover) | 3,116 | 29,710 | 1.51e-07 | $0.0002 | 1× |
| P-256 (precompile 0x100) | 7,016 | 34,260 | 1.74e-07 | $0.0003 | 1× |
| ML-DSA-44, Fireblocks (NIST FIPS 204) | 1,226,545 | 1,291,739 | 6.49e-06 | $0.0100 | 43× |
| ML-DSA-44, ZKNox ETHDILITHIUM (NIST) | 8,089,083 | 8,154,862 | 4.09e-05 | $0.0627 | 271× |
| ML-DSA-44, ZKNox ETHDILITHIUM (Keccak, EVM-tuned) | 4,832,841 | 4,898,956 | 2.45e-05 | $0.0376 | 162× |
| Falcon-512, ZKNox (NIST, SHAKE) | 3,688,210 | 3,745,942 | 1.88e-05 | $0.0288 | 124× |
| ETHFALCON (Keccak, EVM-tuned) | 1,338,241 | 1,395,978 | 7.00e-06 | $0.0107 | 46× |
| EPERVIER (NIST, recovery) | 3,762,703 | 3,818,448 | 1.91e-05 | $0.0293 | 127× |
| ETHEPERVIER (Keccak, recovery) | 1,564,588 | 1,620,194 | 8.12e-06 | $0.0125 | 54× |

- At this gas price, verifying a post-quantum signature in the EVM costs about **1 to 6 US cents**; classical ECDSA costs ≈ 0.02 cents.
- **Execution is 99.6–99.9 % of the fee; the L1 data fee is 0.06–0.4 %** for the ML-DSA/Falcon verifiers. The 2–3 kB signatures are not what makes verification expensive on Base today.
- The two "Keccak" variants are EVM-tuned, **not interoperable** with NIST signers; they are reported separately.
- Details, per-case data, setup and deployment costs, the Base Sepolia run, the hash-to-point two-gas-mode finding and projections for proposed precompiles (clearly marked as projections, not measurements): [`bench/REPORT.md`](bench/REPORT.md). Reproduction of the upstream results: [`bench/reproduction.md`](bench/reproduction.md). Raw data with transaction hashes: `bench/results/`.

## The vault

[`src/LatchVault.sol`](src/LatchVault.sol): holds ETH and ERC-20 tokens; **no owner, no admin, no upgrade path, no ECDSA fallback, no recovery** (lose the key, lose the funds).
Funds move only with an ML-DSA-44 signature checked by the pinned Fireblocks verifier. Anyone may relay a signed withdrawal or key rotation (the relayer, an ordinary ECDSA account, only pays gas).
The signed 32-byte digest binds a domain tag, chain id, vault address, action, all parameters, the current nonce and a deadline; the nonce increments before any external call, and
withdrawals are guarded against reentrancy. Key rotation is signed by the current key.

- Tests (`forge test`): 38 tests, including every negative case on its own (wrong key, tampered signature / amount / recipient / token / deadline, replay, other chain, other vault, expired, pre-rotation key, reentrancy through an ETH receiver and a token, bad key pointer) with **real ML-DSA-44 signatures** produced by the signer, plus fuzz tests that the digest binds every field and that no changed parameter is accepted.
- Cost of one vault action on Base (gas of the vault call, real verifier): withdraw ETH 1,291,307; withdraw ERC-20 1,290,371; rotate key 1,265,536 (`snapshots/LatchVault.json`). Verification dominates; at the mainnet price measured above an action costs about one cent.
- The signer CLI is in [`cli/`](cli/README.md); the guided flow is `scripts/vault_flow.sh`. Both are unaudited research code.
- **Run the flow one step at a time**, reading each result before the next. Do not paste several `scripts/vault_flow.sh` commands at once: a failing step does not stop the ones pasted after it (each step also checks its prerequisites and refuses otherwise). `keygen` and `deploy-key` refuse to replace an existing key or pointer unless `--force` is given, and `keygen --force` keeps the old files as `.replaced-<time>` and asks for a typed confirmation when a vault is recorded.
- **Back up `~/.latch` and the passphrases before putting any value in a vault**, separately from each other and off this machine: the encrypted key files are useless without their passphrase and the passphrase is useless without the file, and there is no recovery. Losing either means losing the funds. (`*.pub.hex` and `*.blob.hex` are public data.)
- **Sharp edges:** the vault cannot check that a key pointer holds a genuine prepared key; rotating to a bad blob locks the vault forever (the CLI refuses to sign such a rotation). ML-DSA-44 is NIST category 2. The verifier, `@noble/post-quantum` and this vault are all unaudited.

## Deployed addresses

Everything is verified on Basescan except the data contracts (they hold raw bytes, no Solidity source; documented in `bench/deployments/README.md`).

| contract | Base mainnet | Base Sepolia |
|---|---|---|
| BenchHarness | [`0xb647223e910b31559c132a7AEbe8798F886dCD3F`](https://basescan.org/address/0xb647223e910b31559c132a7AEbe8798F886dCD3F) | [`0xb2Ec889eDcB8d1c3DfF0A522eCb32Cf51E9e9f17`](https://sepolia.basescan.org/address/0xb2Ec889eDcB8d1c3DfF0A522eCb32Cf51E9e9f17) |
| Fireblocks Keccak helper (data contract) | [`0xB2357dfa2DE96D849c0Eb55DE61Fb99b18c0fF64`](https://basescan.org/address/0xB2357dfa2DE96D849c0Eb55DE61Fb99b18c0fF64) | [`0xD56B65B4C2173FEc1E601261F25AFf903fDf7fF9`](https://sepolia.basescan.org/address/0xD56B65B4C2173FEc1E601261F25AFf903fDf7fF9) |
| Fireblocks key blob (data contract) | [`0x54c32b03FB25f23603d44bEbE6EdD47bf7cB7b93`](https://basescan.org/address/0x54c32b03FB25f23603d44bEbE6EdD47bf7cB7b93) | [`0xeEA022a2A6A33889623102BC5e5E1B10e2eE6166`](https://sepolia.basescan.org/address/0xeEA022a2A6A33889623102BC5e5E1B10e2eE6166) |
| Fireblocks MLDSA44Verifier | [`0x808b4a98CAf9aA8826951B6eBBDd5aFa8D819edf`](https://basescan.org/address/0x808b4a98CAf9aA8826951B6eBBDd5aFa8D819edf) | [`0xbc53fEC2604f906FFA463a8F2b46be006f0202e5`](https://sepolia.basescan.org/address/0xbc53fEC2604f906FFA463a8F2b46be006f0202e5) |
| ZKNox ETHDILITHIUM NIST verifier | [`0x4Ef0C16809479F45b02e7e8AEFb65Ad80bd320D7`](https://basescan.org/address/0x4Ef0C16809479F45b02e7e8AEFb65Ad80bd320D7) | [`0x479752a602E59b9742601ADC9be69A6cd97c466C`](https://sepolia.basescan.org/address/0x479752a602E59b9742601ADC9be69A6cd97c466C) |
| ZKNox ETHDILITHIUM NIST key pointer (data contract) | [`0x25b4079f42B40d96CA4b8d7A5ba26A8b93505539`](https://basescan.org/address/0x25b4079f42B40d96CA4b8d7A5ba26A8b93505539) | [`0x5974ABF857aF5446276745Ba19575Bd00331E969`](https://sepolia.basescan.org/address/0x5974ABF857aF5446276745Ba19575Bd00331E969) |
| ZKNox ETHDILITHIUM Keccak verifier | [`0x14fa1F1Deca1437D222f8D1148D9381C212d3f0f`](https://basescan.org/address/0x14fa1F1Deca1437D222f8D1148D9381C212d3f0f) | [`0x56F11e59cB763B406C46680da7c8EBe1C239916D`](https://sepolia.basescan.org/address/0x56F11e59cB763B406C46680da7c8EBe1C239916D) |
| ZKNox ETHDILITHIUM Keccak key pointer (data contract) | [`0x5C7E0C82FD984cA2f78BFCD0647Ca6aEf321F10F`](https://basescan.org/address/0x5C7E0C82FD984cA2f78BFCD0647Ca6aEf321F10F) | [`0x042F2b006B5f981C195D60a88d6ED77B4EC63239`](https://sepolia.basescan.org/address/0x042F2b006B5f981C195D60a88d6ED77B4EC63239) |
| Falcon-512 verifier | [`0x79DCE8BC4d23C352bf99dB838FE014Eb4D37a4d6`](https://basescan.org/address/0x79DCE8BC4d23C352bf99dB838FE014Eb4D37a4d6) | [`0x6feB9900A3e62c008aa3cD98d0C1f5bdb7816fa3`](https://sepolia.basescan.org/address/0x6feB9900A3e62c008aa3cD98d0C1f5bdb7816fa3) |
| ETHFALCON verifier | [`0x870395cB5D387648996001C0058887Cc951B68a2`](https://basescan.org/address/0x870395cB5D387648996001C0058887Cc951B68a2) | [`0xF7C90d6c424580969e39417747A8e5C287507e32`](https://sepolia.basescan.org/address/0xF7C90d6c424580969e39417747A8e5C287507e32) |
| EPERVIER verifier | [`0x26bfC369335444685eeA8D6BAf8360D45fB59cF1`](https://basescan.org/address/0x26bfC369335444685eeA8D6BAf8360D45fB59cF1) | [`0x186E2BD564B23b72D3C4F6E8361C4972BCD7Fe62`](https://sepolia.basescan.org/address/0x186E2BD564B23b72D3C4F6E8361C4972BCD7Fe62) |
| ETHEPERVIER verifier | [`0x44baC4f5017DCC5875FE4C0c0007dFaa5B47A8D0`](https://basescan.org/address/0x44baC4f5017DCC5875FE4C0c0007dFaa5B47A8D0) | [`0x1E86C155eC460268caFCF08E84f0ad815F4B0690`](https://sepolia.basescan.org/address/0x1E86C155eC460268caFCF08E84f0ad815F4B0690) |
| Falcon-512 verifier (first Sepolia run, solc 0.8.30 / osaka; superseded) | – | [`0x7d8D98B0c84f217Cd74b63f4080c5bdD9F61a7C6`](https://sepolia.basescan.org/address/0x7d8D98B0c84f217Cd74b63f4080c5bdD9F61a7C6) |
| ETHFALCON verifier (first Sepolia run, solc 0.8.30 / osaka; superseded) | – | [`0x47842B4549169af1964776D459225E32654A8971`](https://sepolia.basescan.org/address/0x47842B4549169af1964776D459225E32654A8971) |
| EPERVIER verifier (first Sepolia run, solc 0.8.30 / osaka; superseded) | – | [`0xE8cE58Bc84689127352c8B303039e59EDD356d69`](https://sepolia.basescan.org/address/0xE8cE58Bc84689127352c8B303039e59EDD356d69) |
| ETHEPERVIER verifier (first Sepolia run, solc 0.8.30 / osaka; superseded) | – | [`0xE4bb09708916a10d1de44B749c991AD07bFD9195`](https://sepolia.basescan.org/address/0xE4bb09708916a10d1de44B749c991AD07bFD9195) |

## Limitations

- One measurement session at one gas price; fees in ETH/USD scale with the gas price and the ETH price. Mainnet has 5 valid + 1 invalid transaction per scheme; Sepolia has 20.
- Test keys and messages are throwaway and public. One key per scheme.
- ML-DSA-44 is NIST category 2 (≈ 128-bit classical security). Longer-lived accounts may want ML-DSA-65/87; those are not measured here (the NIST-mode verifiers exist only for the 44 parameter set).
- Proposed-precompile numbers are **projections** from the prices written in EIP-8355, EIP-8052 and (a superseded revision of) EIP-8051, applied to the measured transactions; no client has benchmarked them. EIP-8051 no longer covers ML-DSA-44 since 2026-12-10.
- `mldsa-verity` (an alternative ML-DSA-44 verifier) is pinned but not measured. No ML-DSA-65/87 measurements.
- A relayer account will always be a classical (ECDSA) account; it cannot move funds of a vault but can censor. No post-quantum precompile exists on Base today (only P-256 at `0x100`).

## Credits

Upstream verifiers, used unmodified and pinned as git submodules; all MIT-licensed:

- [Fireblocks `evm-ml-dsa-verifier`](https://github.com/fireblocks-labs/evm-ml-dsa-verifier) at `cca262b537a5ac2ee55efb427e5c61de0308e566`.
- [ZKNox ETHFALCON](https://github.com/ZKNoxHQ/ETHFALCON) at `70ba38a006fd1d4b7cb916cdc6cc13b898fe02a3` (Falcon-512, ETHFALCON, EPERVIER, ETHEPERVIER).
- [ZKNox ETHDILITHIUM](https://github.com/ZKNoxHQ/ETHDILITHIUM) at `a48fde4de05c80ad94a2355e13c6608f4c3aba7a`; its `mldsa-verity` branch at `62886bc9dfc7dea9e0ae3a87039dd2f006a1f291` (pinned, not measured).
- [forge-std](https://github.com/foundry-rs/forge-std) v1.18.0.
- [`@noble/post-quantum`](https://github.com/paulmillr/noble-post-quantum) 0.8.1 (MIT, Paul Miller), [`@noble/hashes`](https://github.com/paulmillr/noble-hashes) and [`viem`](https://viem.sh) (MIT) in the signer CLI; the signer's key-blob builder is a TypeScript port of Fireblocks' `prepare.py`.

This project is data to inform the trade-offs that Base's and Ethereum's precompile specifications will discuss; it is not a competing proposal.

## Related work

- [arXiv 2611.08108](https://arxiv.org/abs/2611.08108), *Post-Quantum Authentication of IoT Data on Ethereum: Signatures, the Calldata Floor, and Device-Signed Merkle Roots*: studies EVM verification of hash-based (LMS/HSS) signatures under Ethereum's calldata floor and transaction cap. This project is complementary: it measures lattice-based verifiers (ML-DSA, Falcon) on **Base**, where execution gas is cheap and, as measured here, the L2 data fee is a minor term (≈ 0.2 % of the total); the calldata floor becomes the binding constraint only under the proposed precompile prices (see the report).
