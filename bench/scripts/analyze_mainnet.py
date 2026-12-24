#!/usr/bin/env python3
"""Analyze the Base mainnet run (RunMainnet: 9 schemes x cases 0-4 and 15) and the deployments.
Ground truth = what the account paid: fee = gasUsed*effectiveGasPrice + l1Fee, validated against the sender's balance drop over the
whole range (deployments included). Checks per tx: nonce order, calldata contains the fixture case, event ok == fixture expectation.
usage: analyze_mainnet.py <rpc> [last_block]"""
import csv, json, statistics as st, subprocess, sys, urllib.request
RPC = sys.argv[1]; SENDER = '0x8F058fE6b568D97f85d517Ac441b52B95722fDDe'
VER = '0x' + subprocess.check_output(['cast', 'keccak', 'Verified(bytes32,bool,uint256,uint256)']).decode().strip()[2:]
def rpc(m, p):
    r = urllib.request.Request(RPC, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'content-type': 'application/json', 'user-agent': 'curl/8'})
    x = json.load(urllib.request.urlopen(r, timeout=60))
    if 'error' in x: raise RuntimeError(x['error'])
    return x['result']
h = lambda x: int(x, 16)
B = 'bench/broadcasts/mainnet/'; F = 'bench/fixtures/'; D = 'bench/deployments/'
dep = {k: json.load(open(f'{D}{k}_8453.json')) for k in ('bench', 'zknox_dilithium', 'zknox_falcon')}
SCHEMES = [  # name, fixture, variant, level, sig_bytes, key_bytes, pointer
    ('ecdsa', 'ecdsa.json', 'classical baseline', 'classical', 96, '20 (address)', None),
    ('p256', 'p256_cases.json', 'classical baseline', 'classical', 64, '64 (x,y) in calldata', None),
    ('fireblocks_mldsa44', 'fireblocks.json', 'NIST FIPS 204', '2', 2420, '20,545 stored as code', None),
    ('zknox_dilithium_nist', 'zknox_dilithium_nist.json', 'NIST FIPS 204', '2', 2420, '22,401 stored as code', dep['zknox_dilithium']['dil_nist_key_pointer']),
    ('zknox_dilithium_eth', 'zknox_dilithium_eth.json', 'EVM-tuned', '2 (not interoperable)', 2420, '22,401 stored as code', dep['zknox_dilithium']['dil_eth_key_pointer']),
    ('zknox_falcon_nist', 'zknox_falcon_nist.json', 'NIST (SHAKE)', '1', 1064, '1,024 in calldata', None),
    ('zknox_ethfalcon', 'zknox_ethfalcon.json', 'EVM-tuned', '1 (not interoperable)', 1064, '1,024 in calldata', None),
    ('zknox_epervier_nist', 'zknox_epervier_nist.json', 'NIST (SHAKE)', '1', 2120, 'none (recovers address)', None),
    ('zknox_ethepervier', 'zknox_ethepervier.json', 'EVM-tuned', '1 (not interoperable)', 2120, 'none (recovers address)', None)]
CASES = [0, 1, 2, 3, 4, 15]
run = json.load(open(B + 'RunMainnet.json'))
rtx = []
for t in run['transactions']:
    tx = rpc('eth_getTransactionByHash', [t['hash']]); rtx.append(tx)
rtx.sort(key=lambda x: h(x['nonce']))
assert len(rtx) == 54, len(rtx)
fees = []   # every tx of the whole range: (label, hash, block, gas, fee)
def fee(r):
    return h(r['gasUsed']) * h(r['effectiveGasPrice']) + h(r.get('l1Fee', '0x0'))
out = {}
for si, (name, fx, variant, level, sigb, keyb, ptr) in enumerate(SCHEMES):
    f = json.load(open(F + fx)); rows = []
    for ci, c in enumerate(CASES):
        tx = rtx[si * 6 + ci]; case = f['cases'][c]
        r = rpc('eth_getTransactionReceipt', [tx['hash']]); inp = tx['input'].lower()
        for k in ('msg', 'sig', 'payload'):
            if k in case:
                want = case[k][2:].lower()
                if k == 'payload' and f.get('pointerSentinel') and ptr: want = want.replace(f['pointerSentinel'][2:].lower(), ptr[2:].lower())
                if want not in inp: sys.exit(f'STOP: {tx["hash"]} calldata lacks fixture {name} case {c} field {k}')
        ev = [l for l in r['logs'] if l['topics'][0].lower() == VER.lower()]
        if r['status'] != '0x1' or len(ev) != 1: sys.exit(f'STOP: {tx["hash"]} status {r["status"]} events {len(ev)}')
        d = ev[0]['data'][2:]; ok = int(d[:64], 16) == 1; before = int(d[64:128], 16); after = int(d[128:192], 16)
        if ok != case['expected']: sys.exit(f'STOP: {name} case {c} ok={ok} expected={case["expected"]}')
        blk = rpc('eth_getBlockByNumber', [r['blockNumber'], False])
        gu, egp, l1 = h(r['gasUsed']), h(r['effectiveGasPrice']), h(r.get('l1Fee', '0x0'))
        tot = gu * egp + l1
        rows.append(dict(scheme=name, variant=variant, security_level=level, case=c, kind=case['kind'], expected_ok=case['expected'], ok=ok,
            tx_hash=tx['hash'], block=h(r['blockNumber']), timestamp=h(blk['timestamp']), gas_used=gu, verify_gas=before - after,
            effective_gas_price_wei=egp, l2_exec_fee_wei=gu * egp, l1_data_fee_wei=l1, total_fee_wei=tot, total_fee_eth=tot / 1e18,
            data_share_pct=round(100 * l1 / tot, 3), calldata_bytes=(len(inp) - 2) // 2, l1_gas_used=h(r.get('l1GasUsed', '0x0')),
            l1_gas_price_wei=h(r.get('l1GasPrice', '0x0')), l1_blob_base_fee_scalar=h(r.get('l1BlobBaseFeeScalar', '0x0')) if 'l1BlobBaseFeeScalar' in r else '',
            sig_bytes=sigb, key_bytes=keyb))
        fees.append((f'run:{name}:{c}', tx['hash'], h(r['blockNumber']), gu, tot))
    out[name] = rows
    with open(f'bench/results/mainnet/{name}_mainnet.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
# deployments
dcost = []
for step in ('DeployBench', 'DeployZknoxDilithium', 'DeployZknoxFalcon'):
    d = json.load(open(B + step + '.json'))
    for rc in d['receipts']:
        r = rpc('eth_getTransactionReceipt', [rc['transactionHash']]); tx = rpc('eth_getTransactionByHash', [rc['transactionHash']])
        assert r['status'] == '0x1'
        dcost.append(dict(step=step, tx_hash=rc['transactionHash'], nonce=h(tx['nonce']), block=h(r['blockNumber']), to=tx['to'] or '', contract_address=r['contractAddress'] or '',
                          gas_used=h(r['gasUsed']), effective_gas_price_wei=h(r['effectiveGasPrice']), l1_fee_wei=h(r.get('l1Fee', '0x0')), total_fee_wei=fee(r)))
        fees.append((f'deploy:{step}', rc['transactionHash'], h(r['blockNumber']), h(r['gasUsed']), fee(r)))
dcost.sort(key=lambda x: x['nonce'])
with open('bench/results/mainnet/deploy_costs_mainnet.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(dcost[0])); w.writeheader(); w.writerows(dcost)
# balance reconciliation over the whole range, and sender nonce continuity
first = min(x[2] for x in fees); last = max(x[2] for x in fees)
pre, post = first - 1, int(sys.argv[2]) if len(sys.argv) > 2 else last
bal = lambda n: h(rpc('eth_getBalance', [SENDER, hex(n)])); nonce = lambda n: h(rpc('eth_getTransactionCount', [SENDER, hex(n)]))
dbal = bal(pre) - bal(post); dn = nonce(post) - nonce(pre); s = sum(x[4] for x in fees)
v = dict(pre_block=pre, post_block=post, balance_delta_wei=dbal, receipt_fee_sum_wei=s, diff_wei=dbal - s, sender_nonce_delta=dn, txs_analyzed=len(fees))
json.dump(v, open('bench/results/mainnet/validation.json', 'w'), indent=1)
print(json.dumps(v))
dsum = sum(x['total_fee_wei'] for x in dcost); rsum = sum(r['total_fee_wei'] for rows in out.values() for r in rows)
print(f'deployments: {len(dcost)} txs, {sum(x["gas_used"] for x in dcost):,} gas, {dsum/1e18:.4e} ETH (L1 part {sum(x["l1_fee_wei"] for x in dcost)/1e18:.3e})')
print(f'measurement run: 54 txs, {sum(r["gas_used"] for rows in out.values() for r in rows):,} gas, {rsum/1e18:.4e} ETH (L1 part {sum(r["l1_data_fee_wei"] for rows in out.values() for r in rows)/1e18:.3e})')
print(f'TOTAL {s/1e18:.5e} ETH')
for name, rows in out.items():
    va = [r for r in rows if r['expected_ok']]; iv = [r for r in rows if not r['expected_ok']]
    m = lambda k, rs: st.mean(r[k] for r in rs)
    print(f'{name:24} valid n={len(va)} gas {m("gas_used",va):>12,.0f} verify {m("verify_gas",va):>12,.0f} fee {m("total_fee_eth",va):.3e} data {m("data_share_pct",va):6.3f}% | invalid gas {iv[0]["gas_used"]:,} verify {iv[0]["verify_gas"]:,}')
