#!/usr/bin/env python3
"""Per-transaction cost of every one-time setup tx (deployments, key registration) from receipts. usage: setup_costs.py RPC OUT.csv"""
import csv, json, sys, urllib.request
rpcu, out = sys.argv[1:3]
def rpc(m, p):
    r = urllib.request.Request(rpcu, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'content-type': 'application/json', 'user-agent': 'curl/8'})
    return json.load(urllib.request.urlopen(r, timeout=60))['result']
hx = lambda x: int(x, 16)
items = []
fb = json.load(open('bench/deployments/base-sepolia.json'))['txs']
for k, v in fb.items(): items.append(('fireblocks', k, v['hash']))
# forge's broadcast files can pair a tx hash with the wrong contract name/address when txs confirm out of order; the receipt's own
# contractAddress (deploys) and the tx `to` (calls) are authoritative, so names come from the deployment JSONs by address.
names = {}
for f in ('bench/deployments/zknox_dilithium_84532.json', 'bench/deployments/zknox_falcon_84532.json'):
    for k, v in json.load(open(f)).items(): names[v.lower()] = k
for f, tag in (('deploy_zknox_dilithium_sepolia', 'zknox-dilithium'), ('deploy_zknox_falcon_sepolia', 'zknox-falcon')):
    for t in json.load(open(f'bench/broadcasts/{f}.json'))['transactions']:
        rc = rpc('eth_getTransactionReceipt', [t['hash']]); tx0 = rpc('eth_getTransactionByHash', [t['hash']])
        if rc.get('contractAddress'): items.append((tag, 'deploy ' + names[rc['contractAddress'].lower()], t['hash']))
        else: items.append((tag, 'setKey on ' + names[tx0['to'].lower()], t['hash']))
rows = []
for grp, name, h in items:
    r = rpc('eth_getTransactionReceipt', [h]); tx = rpc('eth_getTransactionByHash', [h])
    assert r['status'] == '0x1'
    l2 = hx(r['gasUsed']) * hx(r['effectiveGasPrice']); l1 = hx(r.get('l1Fee', '0x0'))
    rows.append(dict(group=grp, item=name, tx_hash=h, block=hx(r['blockNumber']), gas_used=hx(r['gasUsed']), calldata_bytes=(len(tx['input']) - 2) // 2, l2_exec_fee_wei=l2, l1_data_fee_wei=l1, total_fee_wei=l2 + l1, total_fee_eth=(l2 + l1) / 1e18))
with open(out, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows: print(f"{r['group']:16s} {r['item'][:52]:52s} gas {r['gas_used']:>9,} calldata {r['calldata_bytes']:>6,} B fee {r['total_fee_eth']:.3e} ETH (data {100*r['l1_data_fee_wei']/r['total_fee_wei']:.2f} %)")
print('TOTAL setup fee', sum(r['total_fee_wei'] for r in rows) / 1e18, 'ETH over', len(rows), 'txs')
