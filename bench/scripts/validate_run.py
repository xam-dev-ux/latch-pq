#!/usr/bin/env python3
"""Whole-run balance validation: sum of receipt fees of every tx in a forge broadcast must equal the sender's balance drop.
usage: validate_run.py BROADCAST RPC [SENDER]   (pre block = first included block - 1, post block = last included block)"""
import json, sys, urllib.request
b, rpcu = sys.argv[1], sys.argv[2]; sender = sys.argv[3] if len(sys.argv) > 3 else '0x8F058fE6b568D97f85d517Ac441b52B95722fDDe'
def rpc(m, p):
    r = urllib.request.Request(rpcu, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'content-type': 'application/json', 'user-agent': 'curl/8'})
    return json.load(urllib.request.urlopen(r, timeout=60))['result']
hx = lambda x: int(x, 16)
txs = json.load(open(b))['transactions']; tot = 0; blocks = []; vals = 0
for t in txs:
    r = rpc('eth_getTransactionReceipt', [t['hash']]); tx = rpc('eth_getTransactionByHash', [t['hash']])
    assert r['status'] == '0x1', t['hash']
    tot += hx(r['gasUsed']) * hx(r['effectiveGasPrice']) + hx(r.get('l1Fee', '0x0')); vals += hx(tx['value']); blocks.append(hx(r['blockNumber']))
pre, post = min(blocks) - 1, max(blocks)
bal = lambda n: hx(rpc('eth_getBalance', [sender, hex(n)])); nonce = lambda n: hx(rpc('eth_getTransactionCount', [sender, hex(n)]))
d = bal(pre) - bal(post); dn = nonce(post) - nonce(pre)
print(f'{len(txs)} txs, blocks {min(blocks)}..{max(blocks)}, sender nonce delta {dn}')
print(f'sum receipt fees + value = {tot + vals} wei; balance({pre}) - balance({post}) = {d} wei; diff = {d - tot - vals} wei')
sys.exit(0 if (d == tot + vals and dn == len(txs)) else 1)
