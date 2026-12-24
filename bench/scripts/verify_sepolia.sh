#!/usr/bin/env bash
# Verify the six ZKNox verifiers on Base Sepolia (Basescan). Needs ETHERSCAN_API_KEY (from .env). Run from the repo root.
# Compiler settings are the ones in each artifact's metadata: solc 0.8.30+commit.73712a01, optimizer 10000 runs, evm osaka;
# via-IR is selected per contract by foundry.toml (ZKNox: off). Key-pointer contracts and the Fireblocks helper/key blob are
# raw data contracts (no Solidity source) and cannot be source-verified.
set -euo pipefail
set -a; source .env; set +a
D=bench/deployments
addr() { python3 -I -c "import json,sys;print(json.load(open('$1'))['$2'])"; }
V="--chain 84532 --verifier etherscan --compiler-version v0.8.30+commit.73712a01 --num-of-optimizations 10000 --evm-version osaka --watch"
forge verify-contract "$(addr $D/zknox_dilithium_84532.json dil_nist_verifier)"  lib/ETHDILITHIUM/src/ZKNOX_dilithium.sol:ZKNOX_dilithium $V
forge verify-contract "$(addr $D/zknox_dilithium_84532.json dil_eth_verifier)"   lib/ETHDILITHIUM/src/ZKNOX_ethdilithium.sol:ZKNOX_ethdilithium $V
forge verify-contract "$(addr $D/zknox_falcon_84532.json falcon_nist_verifier)"  lib/ETHFALCON/src/ZKNOX_falcon.sol:ZKNOX_falcon $V
forge verify-contract "$(addr $D/zknox_falcon_84532.json ethfalcon_verifier)"    lib/ETHFALCON/src/ZKNOX_ethfalcon.sol:ZKNOX_ethfalcon $V
forge verify-contract "$(addr $D/zknox_falcon_84532.json epervier_nist_verifier)" lib/ETHFALCON/src/ZKNOX_epervier.sol:ZKNOX_epervier $V
forge verify-contract "$(addr $D/zknox_falcon_84532.json ethepervier_verifier)"  lib/ETHFALCON/src/ZKNOX_ethepervier.sol:ZKNOX_ethepervier $V
