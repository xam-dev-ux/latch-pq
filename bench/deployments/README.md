# Deployments

`base-sepolia.json` / `bench_84532.json` (harness + Fireblocks stack), `zknox_dilithium_84532.json`, `zknox_falcon_84532.json` (ZKNox verifiers and key pointers), all on Base Sepolia (chain 84532); the same files with suffix `_8453` are Base mainnet. `zknox_falcon_84532.json` is the upstream-toolchain redeployment; the first one (solc 0.8.30 / osaka) is in `archive_zknox_falcon_84532_osaka_build.json`.
Written by the deploy scripts at simulation time and **checked against chain state** (runtime code equals the compiled artifact) before use.

**Data contracts (no Solidity source, cannot be source-verified on Basescan):**
- `fireblocks_f1600_helper`: raw runtime code of the Keccak-f[1600] helper (`lib/fireblocks-mldsa/helpers/f1600_170.hex`, code hash `0x4afb4435…817b`).
- `fireblocks_key_blob`: `0x00 ‖` the 20,544-byte expanded key produced by Fireblocks' `prepare.py` from the standard 1,312-byte ML-DSA-44 key.
- `dil_nist_key_pointer`, `dil_eth_key_pointer`: SSTORE2 pointers created by `setKey`; code is `0x00 ‖` the 22,400-byte ABI-encoded expanded key (see `bench/fixtures/zknox_dilithium_*_key.hex`).

The ZKNox verifiers, the Fireblocks verifier and the harness are source-verified on Basescan on both networks (`bench/scripts/verify_sepolia.sh`, `bench/scripts/verify_mainnet.sh`). The keys in these fixtures are public test keys: no secret key of any real account is involved.
