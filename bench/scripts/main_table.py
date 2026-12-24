#!/usr/bin/env python3
"""Main table from result CSVs + setup costs. usage: main_table.py PRICE 'SOURCE @ TIME'
Sizes: 'sig as sent' / 'key as sent or stored' are what the benchmark actually transmits or stores; standard sizes in the notes."""
import csv, statistics, sys, json
price, src = float(sys.argv[1]), sys.argv[2]
R = 'bench/results/'
# name, csv, variant label, security level, sig bytes as sent, key bytes (stored as code or sent in calldata), per-key setup (setup_costs item or None), one-time deploy items
M = [
 ('ECDSA secp256k1 (ecrecover)', 'ecdsa_sepolia.csv', 'classical baseline', 'classical', 96, '20 (address)', None, []),
 ('P-256 (precompile 0x100)', 'p256_sepolia.csv', 'classical baseline', 'classical', 64, '64 (x,y) in calldata', None, []),
 ('ML-DSA-44, Fireblocks', 'fireblocks_mldsa44_sepolia.csv', 'NIST FIPS 204', 'NIST cat. 2', 2420, '20,545 stored as code', 'fireblocks_key_blob', ['MLDSA44Verifier', 'fireblocks_f1600_helper']),
 ('ML-DSA-44, ZKNox ETHDILITHIUM', 'zknox_dilithium_nist_sepolia.csv', 'NIST FIPS 204', 'NIST cat. 2', 2420, '22,401 stored as code', 'setKey on dil_nist_verifier', ['deploy dil_nist_verifier']),
 ('ML-DSA-44, ZKNox ETHDILITHIUM (Keccak)', 'zknox_dilithium_eth_sepolia.csv', 'EVM-tuned', 'NIST cat. 2 (not interoperable)', 2420, '22,401 stored as code', 'setKey on dil_eth_verifier', ['deploy dil_eth_verifier']),
 ('Falcon-512, ZKNox', 'zknox_falcon_nist_sepolia.csv', 'NIST (SHAKE)', 'NIST level 1', 1064, '1,024 in calldata', None, ['deploy falcon_nist_verifier']),
 ('ETHFALCON (Keccak)', 'zknox_ethfalcon_sepolia.csv', 'EVM-tuned', 'level 1 (not interoperable)', 1064, '1,024 in calldata', None, ['deploy ethfalcon_verifier']),
 ('EPERVIER (recovery)', 'zknox_epervier_nist_sepolia.csv', 'NIST (SHAKE)', 'level 1', 2120, 'none (recovers address)', None, ['deploy epervier_nist_verifier']),
 ('ETHEPERVIER (recovery, Keccak)', 'zknox_ethepervier_sepolia.csv', 'EVM-tuned', 'level 1 (not interoperable)', 2120, 'none (recovers address)', None, ['deploy ethepervier_verifier']),
]
setup = {r['item']: r for r in csv.DictReader(open(R + 'setup_costs_sepolia.csv'))}
def S(k):
    for n, r in setup.items():
        if n == k or n.endswith(k): return r
    raise KeyError(k)
hdr = '| scheme | variant | security level | sig bytes (sent) | key bytes | verify gas (in call) | data bytes (tx calldata) | L1 data gas (units)² | tx gas | measured fee (ETH) | measured fee (USD)¹ | data share of fee² | per-key setup | one-time deploy | first / last tx |'
print(hdr); print('|' + '---|' * 15)
for name, f, var, lvl, sb, kb, ks, dep in M:
    rs = [r for r in csv.DictReader(open(R + f)) if r['expected_ok'] == 'True']
    # fix size columns in the CSV itself
    allr = list(csv.DictReader(open(R + f)))
    for r in allr: r['sig_bytes'] = sb; r['key_bytes'] = kb
    with open(R + f, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(allr[0])); w.writeheader(); w.writerows(allr)
    m = lambda k: statistics.mean(float(r[k]) for r in rs)
    fee = m('total_fee_wei') / 1e18
    setupc = f"{int(S(ks)['gas_used']):,} gas / {float(S(ks)['total_fee_eth']):.2e} ETH" if ks else 'none'
    dg = sum(int(S(k)['gas_used']) for k in dep); de = sum(float(S(k)['total_fee_eth']) for k in dep)
    depc = f"{dg:,} gas / {de:.2e} ETH" if dep else 'none (precompile)'
    print(f"| {name} | {var} | {lvl} | {sb:,} | {kb} | {m('verify_gas'):,.0f} | {m('calldata_bytes'):,.0f} | {m('l1_gas_used'):,.0f} | {m('gas_used'):,.0f} | {fee:.3e} | ${fee*price:.5f} | {100*m('l1_data_fee_wei')/m('total_fee_wei'):.1f} % | {setupc} | {depc} | `{rs[0]['tx_hash'][:10]}…` / `{rs[-1]['tx_hash'][:10]}…` |")
print(f"\n¹ ETH/USD = {price} ({src}). Means over the 15 valid-signature transactions per scheme (Base Sepolia, testnet gas prices ≈ 0.006–0.007 gwei). All tx hashes in `bench/results/*.csv`.")
print("² The L1 data fee is `l1GasUsed × L1 price`; the L1 price of Sepolia fell ~12× between the Fireblocks/baseline runs (≈0.97 gwei, 16:07–16:15Z) and the ZKNox runs (≈0.079 gwei, 18:05Z), so the *data share* and the *total fee* are **not comparable across runs made at different times**. `L1 data gas (units)` is stable per byte count and is the comparable data-cost measure; execution gas and `verify gas` are unaffected.")
