# latch: signer for LatchVault

> **Experimental and unaudited**, including `@noble/post-quantum` ("not independently audited yet" per its README) and the on-chain verifier.
> Throwaway amounts only. Not a product.

ML-DSA-44 (NIST FIPS 204), **pure mode, empty context** (`M' = 0x00 ‖ 0x00 ‖ M`; the library defaults). Signing is hedged (random) unless stated otherwise.
The key signs the 32-byte digest `LatchVault.digest(action, params, deadline)`.

```
cd cli && npm ci
npx tsx src/cli.ts keygen --out ~/.latch/key.json        # passphrase prompt (scrypt N=2^17 + AES-256-GCM); refuses paths inside a git work tree
npx tsx src/cli.ts deploy-key --blob-file ~/.latch/key.json.blob.hex --rpc $RPC      # cast send --account speedrun (password prompt)
npx tsx src/cli.ts sign-withdraw --keystore ~/.latch/key.json --vault $VAULT --to $TO --amount <wei> [--token $ERC20] --ttl 3600 --rpc $RPC
npx tsx src/cli.ts sign-rotate --keystore ~/.latch/key.json --vault $VAULT --new-pointer $PTR --new-pk-file new.pub.hex --ttl 3600 --rpc $RPC
npx tsx src/cli.ts submit --vault $VAULT --calldata <hex> --rpc $RPC                  # or --print for the cast command
npx tsx src/cli.ts interop --rpc $RPC --verifier $VERIFIER                            # KATs + signer/verifier agreement, eth_call only
```

What the CLI refuses to do: print the secret key or seed; write a key inside a git work tree; sign for a keystore that is not the key currently
controlling the vault; sign a rotation unless the code at the new pointer is exactly the prepared blob of the stated new public key
(`prepareBlob`, a port of Fireblocks' `prepare.py` checked byte for byte against its output); output a signature the on-chain verifier rejects
or a digest that differs from the one the vault computes itself.

Non-interactive use (tests): `LATCH_PASSPHRASE`. Local testing with an unlocked node account: `LATCH_SENDER_ARGS="--unlocked --from 0x..."`.
Tests: `npm test` (blob vs `prepare.py`, digests vs the Solidity fixtures, keystore).

## Interoperability check (`interop`)
46 checks pass against the deployed verifiers on Base Sepolia (`0xbc53…02e5`) and Base mainnet (`0x808b…9edf`), with `eth_call` and the key blob injected by a state override (nothing is sent):
the 20 Wycheproof ML-DSA-44 vectors (FIPS 204 pure mode, empty context; the same ones used in the benchmark) are accepted/rejected exactly as expected by both
`@noble/post-quantum` and the on-chain verifier, and signatures produced by this signer for 0-, 32- and 100-byte messages are accepted on-chain while altered messages are rejected.
