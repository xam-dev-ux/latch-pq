#!/usr/bin/env bash
# Verify on Basescan the contracts deployed on Base mainnet (run after the deploy steps; reads bench/deployments/*_8453.json).
# Raw data contracts (Fireblocks helper / key blob, Dilithium key pointers) have no Solidity source and are documented instead.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
D=bench/deployments
addr() { python3 -I -c "import json,sys;print(json.load(open('$1'))['$2'])"; }
C="--chain 8453 --verifier etherscan --watch"
# default profile: solc 0.8.30+commit.73712a01, optimizer 10000, evm osaka (via-IR per contract as in foundry.toml)
OSAKA="$C --compiler-version v0.8.30+commit.73712a01 --num-of-optimizations 10000 --evm-version osaka"
forge verify-contract "$(addr $D/bench_8453.json harness)" src/BenchHarness.sol:BenchHarness $OSAKA
forge verify-contract "$(addr $D/bench_8453.json fireblocks_verifier)" lib/fireblocks-mldsa/src/MLDSA44Verifier.sol:MLDSA44Verifier $OSAKA \
  --constructor-args "$(cast abi-encode 'constructor(address)' "$(addr $D/bench_8453.json fireblocks_helper)")"
forge verify-contract "$(addr $D/zknox_dilithium_8453.json dil_nist_verifier)" lib/ETHDILITHIUM/src/ZKNOX_dilithium.sol:ZKNOX_dilithium $OSAKA
forge verify-contract "$(addr $D/zknox_dilithium_8453.json dil_eth_verifier)"  lib/ETHDILITHIUM/src/ZKNOX_ethdilithium.sol:ZKNOX_ethdilithium $OSAKA
# falcon profile: upstream toolchain solc 0.8.25+commit.b61c2a91, optimizer 10000, evm cancun, no via-IR
export FOUNDRY_PROFILE=falcon
CAN="$C --compiler-version v0.8.25+commit.b61c2a91 --num-of-optimizations 10000 --evm-version cancun"
forge verify-contract "$(addr $D/zknox_falcon_8453.json falcon_nist_verifier)"    lib/ETHFALCON/src/ZKNOX_falcon.sol:ZKNOX_falcon $CAN
forge verify-contract "$(addr $D/zknox_falcon_8453.json ethfalcon_verifier)"      lib/ETHFALCON/src/ZKNOX_ethfalcon.sol:ZKNOX_ethfalcon $CAN
forge verify-contract "$(addr $D/zknox_falcon_8453.json epervier_nist_verifier)"  lib/ETHFALCON/src/ZKNOX_epervier.sol:ZKNOX_epervier $CAN
forge verify-contract "$(addr $D/zknox_falcon_8453.json ethepervier_verifier)"    lib/ETHFALCON/src/ZKNOX_ethepervier.sol:ZKNOX_ethepervier $CAN
