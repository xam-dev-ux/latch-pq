#!/usr/bin/env python3
"""Build a markdown comparison table from result CSVs. usage: table.py PRICE 'SOURCE @ TIME' csv..."""
import csv, statistics, sys
price, src, files = float(sys.argv[1]), sys.argv[2], sys.argv[3:]
rows = []
for f in files:
    rs = [r for r in csv.DictReader(open(f)) if r['expected_ok'] == 'True']
    m = lambda k: statistics.mean(float(r[k]) for r in rs)
    rows.append(dict(s=rs[0]['scheme'], v=rs[0]['variant'], gu=m('gas_used'), vg=m('verify_gas'), cd=m('calldata_bytes'),
                     fee=m('total_fee_wei') / 1e18, l1=m('l1_data_fee_wei') / 1e18, n=len(rs)))
base = rows[0]
print(f'| scheme | variant | gas per tx | gas in call | calldata (B) | total fee (ETH) | data fee share | total fee (USD)¹ | × ECDSA fee | × ECDSA gas |')
print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
for r in rows:
    print(f"| {r['s']} | {r['v']} | {r['gu']:,.0f} | {r['vg']:,.0f} | {r['cd']:,.0f} | {r['fee']:.3e} | {100*r['l1']/r['fee']:.1f} % | ${r['fee']*price:.6f} | {r['fee']/base['fee']:,.1f}× | {r['gu']/base['gu']:,.1f}× |")
print(f'\n¹ ETH/USD = {price} ({src}). Means over the valid-signature transactions (n={rows[0]["n"]}); invalid signatures cost the same within noise. Base Sepolia (testnet gas prices).')
