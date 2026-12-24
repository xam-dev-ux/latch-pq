#!/usr/bin/env bash
# Guided LatchVault flow on Base Sepolia or Base mainnet. Every transaction goes through the Foundry keystore account "speedrun"
# (password asked by cast/forge); ML-DSA keys are encrypted with a passphrase under ~/.latch (outside the repo).
#   bash scripts/vault_flow.sh <sepolia|mainnet> <step> [args]
# steps:  keygen <A|B> | deploy-key <A|B> | deploy-vault | deposit <ETH amount> | withdraw <A|B> <ETH amount> <to> | rotate | status
# Mainnet: refuses to send when the gas price is above MAX_GAS_PRICE_WEI (default 12,000,000 wei).
# UNAUDITED research code: use throwaway amounts only.
set -euo pipefail
cd "$(dirname "$0")/.."
NET="${1:?sepolia|mainnet}"; STEP="${2:?step}"; shift 2
set -a; source .env 2>/dev/null || true; set +a
case "$NET" in
  sepolia) RPC="${BASE_SEPOLIA_RPC:-https://sepolia.base.org}"; VERIFIER=0xbc53fEC2604f906FFA463a8F2b46be006f0202e5; CHAIN=84532; EXPL=https://sepolia.basescan.org ;;
  mainnet) RPC="${BASE_MAINNET_RPC:-https://mainnet.base.org}"; VERIFIER=0x808b4a98CAf9aA8826951B6eBBDd5aFa8D819edf; CHAIN=8453; EXPL=https://basescan.org ;;
  *) echo "network must be sepolia or mainnet"; exit 1 ;;
esac
CAP="${MAX_GAS_PRICE_WEI:-12000000}"
DIR="$HOME/.latch"; mkdir -p "$DIR"; chmod 700 "$DIR"
STATE="$DIR/$NET.env"; touch "$STATE"; source "$STATE"
LATCH="npx --prefix cli tsx cli/src/cli.ts"
save() { grep -v "^$1=" "$STATE" > "$STATE.tmp" || true; echo "$1=$2" >> "$STATE.tmp"; mv "$STATE.tmp" "$STATE"; }
guard() {
  [ "$(cast chain-id --rpc-url "$RPC")" = "$CHAIN" ] || { echo "wrong chain"; exit 1; }
  local gp; gp=$(cast gas-price --rpc-url "$RPC"); echo "gas price: $gp wei (cap $CAP)"
  if [ "$NET" = mainnet ]; then [ "$gp" -le "$CAP" ] || { echo "gas price above cap: nothing sent"; exit 1; }; fi
}
keyfile() { echo "$DIR/$NET-key$1.json"; }
case "$STEP" in
  keygen)
    K="${1:?A or B}"; $LATCH keygen --out "$(keyfile $K)" | tee "$DIR/$NET-key$K.info.json"
    save "BLOB_CODEHASH_$K" "$(python3 -c "import json;print(json.load(open('$DIR/$NET-key$K.info.json'))['blobCodehash'])")" ;;
  deploy-key)
    K="${1:?A or B}"; guard
    OUT=$($LATCH deploy-key --blob-file "$(keyfile $K).blob.hex" --rpc "$RPC" | tee /dev/stderr)
    save "POINTER_$K" "$(echo "$OUT" | python3 -c "import json,sys;print(json.load(sys.stdin)['pointer'])")" ;;
  deploy-vault)
    guard; : "${POINTER_A:?run deploy-key A first}"
    VERIFIER=$VERIFIER POINTER=$POINTER_A BLOB_CODEHASH=$BLOB_CODEHASH_A \
      forge script script/DeployVault.s.sol --rpc-url "$RPC" --account speedrun --broadcast --slow --verify --verifier etherscan --chain "$CHAIN"
    save VAULT "$(python3 -c "import json;print(json.load(open('bench/deployments/vault_$CHAIN.json'))['vault'])")" ;;
  deposit)
    guard; : "${VAULT:?}"; cast send "$VAULT" --value "${1:?amount in ETH}ether" --rpc-url "$RPC" --account speedrun ;;
  withdraw)
    guard; : "${VAULT:?}"; K="${1:?A or B}"; AMT="$(cast to-wei "${2:?amount in ETH}" ether)"; TO="${3:?recipient}"
    SIGNED=$($LATCH sign-withdraw --keystore "$(keyfile $K)" --vault "$VAULT" --to "$TO" --amount "$AMT" --ttl 3600 --rpc "$RPC" | tee /dev/stderr)
    $LATCH submit --vault "$VAULT" --rpc "$RPC" --calldata "$(echo "$SIGNED" | python3 -c "import json,sys;print(json.load(sys.stdin)['calldata'])")" ;;
  rotate)
    guard; : "${VAULT:?}"; : "${POINTER_B:?run keygen B and deploy-key B first}"
    SIGNED=$($LATCH sign-rotate --keystore "$(keyfile A)" --vault "$VAULT" --new-pointer "$POINTER_B" --new-pk-file "$(keyfile B).pub.hex" --ttl 3600 --rpc "$RPC" | tee /dev/stderr)
    $LATCH submit --vault "$VAULT" --rpc "$RPC" --calldata "$(echo "$SIGNED" | python3 -c "import json,sys;print(json.load(sys.stdin)['calldata'])")" ;;
  status)
    : "${VAULT:?}"; echo "vault $EXPL/address/$VAULT"; echo "balance: $(cast balance "$VAULT" --ether --rpc-url "$RPC") ETH"
    echo "nonce: $(cast call "$VAULT" 'nonce()(uint256)' --rpc-url "$RPC")  pointer: $(cast call "$VAULT" 'publicKeyPointer()(address)' --rpc-url "$RPC")" ;;
  *) sed -n 2,9p "$0"; exit 1 ;;
esac
