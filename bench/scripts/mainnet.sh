#!/usr/bin/env bash
# Base mainnet run, step by step. Every broadcasting step asks for the keystore password interactively (--account speedrun).
# Nothing is sent unless the gas price is <= MAX_GAS_PRICE_WEI (default 12,000,000 wei) AND the same cap is passed to forge as the
# maximum fee, so no transaction can pay more than the cap per gas.   Usage: bash bench/scripts/mainnet.sh <step>
#   guard | check | deploy-bench | deploy-dilithium | deploy-falcon | run | verify
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
RPC="${BASE_MAINNET_RPC:-https://mainnet.base.org}"
CAP="${MAX_GAS_PRICE_WEI:-12000000}"
export MAX_GAS_PRICE_WEI="$CAP"
ME=0x8F058fE6b568D97f85d517Ac441b52B95722fDDe
guard() {
  [ "$(cast chain-id --rpc-url "$RPC")" = 8453 ] || { echo "not Base mainnet"; exit 1; }
  local gp; gp=$(cast gas-price --rpc-url "$RPC")
  echo "gas price now: $gp wei (cap $CAP); wallet: $(cast balance $ME --rpc-url "$RPC" --ether) ETH"
  [ "$gp" -le "$CAP" ] || { echo "gas price above cap: nothing sent"; exit 1; }
}
B="--rpc-url $RPC --account speedrun --slow --broadcast --with-gas-price $CAP --priority-gas-price 1"
V="--verify --verifier etherscan --chain 8453"
case "${1:-}" in
  guard) guard ;;
  check) forge script script/CheckDeployment.s.sol --rpc-url "$RPC" ;;   # read-only: valid vector accepted, tampered rejected
  deploy-bench)      guard; forge script script/DeployBench.s.sol:DeployBench $B $V ;;
  deploy-dilithium)  guard; forge script script/DeployZknoxDilithium.s.sol $B $V ;;
  deploy-falcon)     guard; FOUNDRY_PROFILE=falcon forge script script/DeployZknoxFalcon.s.sol $B $V ;;
  run)               guard; forge script script/CheckDeployment.s.sol --rpc-url "$RPC"; forge script script/RunMainnet.s.sol $B ;;
  verify)            bash bench/scripts/verify_mainnet.sh ;;
  *) sed -n 2,7p "$0"; exit 1 ;;
esac
