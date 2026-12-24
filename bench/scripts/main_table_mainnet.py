#!/usr/bin/env python3
"""Mainnet reference table (Base mainnet, 5 valid txs per scheme) with Base Sepolia numbers alongside.
usage: main_table_mainnet.py ETHUSD 'SOURCE @ TIME'"""
import csv, json, statistics as st, sys
price, src = float(sys.argv[1]), sys.argv[2]
R = 'bench/results/'
dc = list(csv.DictReader(open(R + 'mainnet/deploy_costs_mainnet.csv')))
bench = json.load(open('bench/deployments/bench_8453.json')); dil = json.load(open('bench/deployments/zknox_dilithium_8453.json')); fal = json.load(open('bench/deployments/zknox_falcon_8453.json'))
def D(addr, kind='create'):   # a deployment tx by created address, or a setKey tx by `to`
    k = 'contract_address' if kind == 'create' else 'to'
    r = [x for x in dc if x[k].lower() == addr.lower()]; assert len(r) == 1, addr; return int(r[0]['gas_used']), int(r[0]['total_fee_wei']) / 1e18
def cost(*items):
    g = sum(i[0] for i in items); e = sum(i[1] for i in items); return f'{g:,} gas / {e:.2e} ETH'
M = [  # label, file stem, variant, level, setup, deploy
 ('ECDSA secp256k1 (ecrecover)', 'ecdsa', 'classical baseline', 'classical', None, None),
 ('P-256 (precompile 0x100)', 'p256', 'classical baseline', 'classical', None, None),
 ('ML-DSA-44, Fireblocks', 'fireblocks_mldsa44', 'NIST FIPS 204', 'NIST cat. 2', D(bench['fireblocks_key_blob']), (D(bench['fireblocks_verifier']), D(bench['fireblocks_helper']))),
 ('ML-DSA-44, ZKNox ETHDILITHIUM', 'zknox_dilithium_nist', 'NIST FIPS 204', 'NIST cat. 2', D(dil['dil_nist_verifier'], 'to'), (D(dil['dil_nist_verifier']),)),
 ('ML-DSA-44, ZKNox ETHDILITHIUM (Keccak)', 'zknox_dilithium_eth', 'EVM-tuned', 'NIST cat. 2 (not interoperable)', D(dil['dil_eth_verifier'], 'to'), (D(dil['dil_eth_verifier']),)),
 ('Falcon-512, ZKNox', 'zknox_falcon_nist', 'NIST (SHAKE)', 'NIST level 1', None, (D(fal['falcon_nist_verifier']),)),
 ('ETHFALCON (Keccak)', 'zknox_ethfalcon', 'EVM-tuned', 'level 1 (not interoperable)', None, (D(fal['ethfalcon_verifier']),)),
 ('EPERVIER (recovery)', 'zknox_epervier_nist', 'NIST (SHAKE)', 'level 1', None, (D(fal['epervier_nist_verifier']),)),
 ('ETHEPERVIER (recovery, Keccak)', 'zknox_ethepervier', 'EVM-tuned', 'level 1 (not interoperable)', None, (D(fal['ethepervier_verifier']),))]
print(f'| scheme | variant | security level | verify gas, mainnet (in call) | verify gas, Sepolia | tx gas, mainnet | tx gas, Sepolia | calldata B | L1 data units | mainnet fee (ETH) | mainnet fee (USD)¹ | × ECDSA fee | data share of fee | per-key setup (mainnet) | one-time deploy (mainnet) | first / last tx (mainnet) |')
print('|' + '---|' * 16)
rows = []
for name, stem, var, lvl, setup, dep in M:
    mr = [r for r in csv.DictReader(open(f'{R}mainnet/{stem}_mainnet.csv')) if r['expected_ok'] == 'True']
    sr = [r for r in csv.DictReader(open(f'{R}{stem}_sepolia.csv')) if r['expected_ok'] == 'True']
    keys = ('verify_gas', 'gas_used', 'calldata_bytes', 'l1_gas_used', 'total_fee_wei', 'l1_data_fee_wei')
    mm = {k: st.mean(float(r[k]) for r in mr) for k in keys}; ss = {k: st.mean(float(r[k]) for r in sr) for k in keys}
    rows.append((name, var, lvl, mm.__getitem__, ss.__getitem__, mr, setup, dep))
ecdsa_fee = rows[0][3]('total_fee_wei')
for name, var, lvl, m, s, mr, setup, dep in rows:
    fee = m('total_fee_wei') / 1e18
    print(f"| {name} | {var} | {lvl} | {m('verify_gas'):,.0f} | {s('verify_gas'):,.0f} | {m('gas_used'):,.0f} | {s('gas_used'):,.0f} | {m('calldata_bytes'):,.0f} | {m('l1_gas_used'):,.0f} | {fee:.3e} | ${fee*price:.5f} | {m('total_fee_wei')/ecdsa_fee:,.1f}× | {100*m('l1_data_fee_wei')/m('total_fee_wei'):.2f} % | {cost(setup) if setup else 'none'} | {cost(*dep) if dep else 'none (precompile)'} | `{mr[0]['tx_hash'][:10]}…` / `{mr[-1]['tx_hash'][:10]}…` |")
print(f"\n¹ ETH/USD = {price} ({src}). Mainnet means are over the 5 valid-signature transactions per scheme (cases 0–4); Sepolia means are over 15. Fee = gasUsed × effectiveGasPrice + L1 data fee from each receipt; mainnet effective gas price was 5.000–5.016M wei (≈ 0.005 gwei), L1 data price ≈ 0.11–0.12 gwei. The Falcon-family deployment gas differs slightly between the networks because the mainnet contracts were built with ETHFALCON's own toolchain (solc 0.8.25 / cancun).")
