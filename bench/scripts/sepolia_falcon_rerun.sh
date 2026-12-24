#!/usr/bin/env bash
# Repeat the four Falcon-family Sepolia measurements with the upstream toolchain build (solc 0.8.25 / cancun), the same build as on mainnet.
# The previous Sepolia deployment (solc 0.8.30 / osaka) is archived in bench/deployments/archive_zknox_falcon_84532_osaka_build.json.
# Asks for the keystore password at each forge call (--account speedrun).
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
RPC=https://sepolia.base.org
FOUNDRY_PROFILE=falcon forge script script/DeployZknoxFalcon.s.sol --rpc-url $RPC --account speedrun --slow --broadcast --verify --verifier etherscan --chain 84532
forge script script/CheckDeployment.s.sol --rpc-url $RPC          # read-only: valid accepted, tampered rejected, all nine schemes
forge script script/RunFalcon.s.sol --rpc-url $RPC --account speedrun --slow --broadcast   # 80 txs
