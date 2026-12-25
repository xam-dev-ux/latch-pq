#!/usr/bin/env bash
# Guided LatchVault flow on Base Sepolia or Base mainnet. Every transaction goes through the Foundry keystore account "speedrun"
# (password asked by cast/forge); ML-DSA keys are encrypted with a passphrase under ~/.latch (outside the repo).
#
#   RUN ONE STEP AT A TIME and read its result before the next. Do not paste several steps at once: a failing step does not stop the
#   ones you pasted after it. Each step checks its prerequisites (files, saved addresses, on-chain state) and refuses otherwise.
#
#   bash scripts/vault_flow.sh <sepolia|mainnet> <step> [args]
# steps:  keygen <A|B> [--force] | deploy-key <A|B> [--force] | deploy-vault | deposit <ETH amount>
#         | withdraw <A|B> <ETH amount> <to> | rotate | status
# Mainnet: refuses to send when the gas price is above MAX_GAS_PRICE_WEI (default 12,000,000 wei).
# UNAUDITED research code: use throwaway amounts only. BACK UP ~/.latch and the passphrases (see README).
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
echo ">> $NET / $STEP  (one step at a time; stop and read the result before running the next)" >&2
save() { grep -v "^$1=" "$STATE" > "$STATE.tmp" || true; echo "$1=$2" >> "$STATE.tmp"; mv "$STATE.tmp" "$STATE"; }
unsave() { grep -v "^$1=" "$STATE" > "$STATE.tmp" || true; mv "$STATE.tmp" "$STATE"; }
die() { echo "refusing: $*" >&2; exit 1; }
keyfile() { echo "$DIR/$NET-key$1.json"; }
FORCE=""; ARGS=(); for a in "$@"; do if [ "$a" = "--force" ]; then FORCE=1; else ARGS+=("$a"); fi; done; set -- "${ARGS[@]+"${ARGS[@]}"}"
guard() {
  [ "$(cast chain-id --rpc-url "$RPC")" = "$CHAIN" ] || die "wrong chain"
  local gp; gp=$(cast gas-price --rpc-url "$RPC"); echo "gas price: $gp wei (cap $CAP)" >&2
  if [ "$NET" = mainnet ]; then [ "$gp" -le "$CAP" ] || die "gas price above cap: nothing sent"; fi
}
onchain_pointer() { cast call "$VAULT" 'publicKeyPointer()(address)' --rpc-url "$RPC" | tr 'A-F' 'a-f'; }
lower() { echo "$1" | tr 'A-F' 'a-f'; }
case "$STEP" in
  keygen)
    K="${1:?A or B}"; KF="$(keyfile $K)"
    if [ -e "$KF" ] && [ -z "$FORCE" ]; then die "$KF already exists (overwriting a key that controls a vault loses the funds). Back it up and use --force only if you are sure"; fi
    if [ -n "$FORCE" ] && [ -e "$KF" ] && [ -n "${VAULT:-}" ]; then
      echo "A vault is recorded for $NET ($VAULT). If key $K controls it, replacing the key means LOSING ACCESS to the funds." >&2
      read -r -p 'Type OVERWRITE to continue: ' c </dev/tty; [ "$c" = OVERWRITE ] || die "not confirmed"
    fi
    TMP="$(mktemp)"; $LATCH keygen --out "$KF" ${FORCE:+--force} > "$TMP" || { rm -f "$TMP"; die "keygen failed; nothing recorded"; }
    mv "$TMP" "$DIR/$NET-key$K.info.json"; cat "$DIR/$NET-key$K.info.json"
    if [ -n "$FORCE" ]; then   # the old pointer belonged to the old key
      unsave "POINTER_$K"; for r in "$KF".blob.hex.deployed-*.json; do [ -e "$r" ] && mv "$r" "$r.replaced-$(date +%s)"; done
    fi
    save "BLOB_CODEHASH_$K" "$(python3 -c "import json;print(json.load(open('$DIR/$NET-key$K.info.json'))['blobCodehash'])")" ;;
  deploy-key)
    K="${1:?A or B}"; KF="$(keyfile $K)"
    [ -e "$KF" ] && [ -e "$KF.blob.hex" ] || die "no key $K yet: run keygen $K first"
    P="POINTER_$K"; if [ -n "${!P:-}" ] && [ -z "$FORCE" ]; then die "key $K already has a pointer on $NET (${!P}); use --force only if you are sure"; fi
    guard
    TMP="$(mktemp)"; $LATCH deploy-key --blob-file "$KF.blob.hex" --rpc "$RPC" ${FORCE:+--force} | tee "$TMP" >&2 || { rm -f "$TMP"; die "deploy-key failed; nothing recorded"; }
    save "$P" "$(python3 -c "import json;print(json.load(open('$TMP'))['pointer'])")"; rm -f "$TMP" ;;
  deploy-vault)
    [ -z "${VAULT:-}" ] || die "a vault is already recorded for $NET ($VAULT)"
    : "${POINTER_A:?run keygen A and deploy-key A first}"; : "${BLOB_CODEHASH_A:?run keygen A first}"
    guard
    VERIFIER=$VERIFIER POINTER=$POINTER_A BLOB_CODEHASH=$BLOB_CODEHASH_A \
      forge script script/DeployVault.s.sol --rpc-url "$RPC" --account speedrun --broadcast --slow --verify --verifier etherscan --chain "$CHAIN"
    save VAULT "$(python3 -c "import json;print(json.load(open('bench/deployments/vault_$CHAIN.json'))['vault'])")" ;;
  deposit)
    : "${VAULT:?run deploy-vault first}"; guard; cast send "$VAULT" --value "${1:?amount in ETH}ether" --rpc-url "$RPC" --account speedrun ;;
  withdraw)
    : "${VAULT:?run deploy-vault first}"; K="${1:?A or B}"; AMT="$(cast to-wei "${2:?amount in ETH}" ether)"; TO="${3:?recipient}"
    P="POINTER_$K"; [ -n "${!P:-}" ] || die "no pointer recorded for key $K"
    [ "$(onchain_pointer)" = "$(lower "${!P}")" ] || die "key $K does not control the vault right now (on-chain pointer is $(onchain_pointer))"
    guard
    TMP="$(mktemp)"; $LATCH sign-withdraw --keystore "$(keyfile $K)" --vault "$VAULT" --to "$TO" --amount "$AMT" --ttl 3600 --rpc "$RPC" | tee "$TMP" | python3 -c "import json,sys;d=json.load(sys.stdin);[print(k+':',d[k]) for k in ('vault','chainId','action','nonce','deadline','digest')];print('signature bytes:',(len(d['signature'])-2)//2)" >&2 || { rm -f "$TMP"; die "signing failed; nothing sent"; }
    $LATCH submit --vault "$VAULT" --rpc "$RPC" --calldata "$(python3 -c "import json;print(json.load(open('$TMP'))['calldata'])")"; rm -f "$TMP" ;;
  rotate)
    : "${VAULT:?run deploy-vault first}"; : "${POINTER_A:?}"; : "${POINTER_B:?run keygen B and deploy-key B first}"
    [ "$(onchain_pointer)" = "$(lower "$POINTER_A")" ] || die "key A does not control the vault (already rotated? on-chain pointer is $(onchain_pointer))"
    guard
    TMP="$(mktemp)"; $LATCH sign-rotate --keystore "$(keyfile A)" --vault "$VAULT" --new-pointer "$POINTER_B" --new-pk-file "$(keyfile B).pub.hex" --ttl 3600 --rpc "$RPC" | tee "$TMP" | python3 -c "import json,sys;d=json.load(sys.stdin);[print(k+':',d[k]) for k in ('vault','chainId','action','nonce','deadline','digest')];print('signature bytes:',(len(d['signature'])-2)//2)" >&2 || { rm -f "$TMP"; die "signing failed; nothing sent"; }
    $LATCH submit --vault "$VAULT" --rpc "$RPC" --calldata "$(python3 -c "import json;print(json.load(open('$TMP'))['calldata'])")"; rm -f "$TMP" ;;
  status)
    : "${VAULT:?run deploy-vault first}"; echo "vault $EXPL/address/$VAULT"; echo "balance: $(cast balance "$VAULT" --ether --rpc-url "$RPC") ETH"
    echo "nonce: $(cast call "$VAULT" 'nonce()(uint256)' --rpc-url "$RPC")  pointer: $(cast call "$VAULT" 'publicKeyPointer()(address)' --rpc-url "$RPC")" ;;
  *) sed -n 2,14p "$0"; exit 1 ;;
esac
