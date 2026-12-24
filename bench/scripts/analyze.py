#!/usr/bin/env python3
"""Analyze a forge broadcast of BenchHarness transactions.

Ground truth is what the account paid. Per tx the fee is computed from the receipt:
  total = gasUsed * effectiveGasPrice + l1Fee (+ operator fee if the receipt exposes one)
and the sum is validated against the sender's balance change over the whole block range.

usage: analyze.py --broadcast FILE --fixture FILE --scheme NAME --variant VARIANT --level N
                  --rpc URL --out CSV [--key-bytes N --sig-bytes N] [--pre-block B --post-block B]
"""
import argparse, csv, json, statistics, subprocess, sys, urllib.request

VERIFIED = '0x' + subprocess.check_output(['cast', 'keccak', 'Verified(bytes32,bool,uint256,uint256)']).decode().strip()[2:]

def rpc(url, method, params):
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode(),
                                 {'content-type': 'application/json', 'user-agent': 'curl/8'})
    r = json.load(urllib.request.urlopen(req, timeout=60))
    if 'error' in r: raise RuntimeError(r['error'])
    return r['result']

def h(x): return int(x, 16) if isinstance(x, str) else x

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--broadcast', required=True); a.add_argument('--fixture', required=True)
    a.add_argument('--scheme', required=True); a.add_argument('--variant', required=True); a.add_argument('--level', default='')
    a.add_argument('--rpc', required=True); a.add_argument('--out', required=True)
    a.add_argument('--pointer', default=''); a.add_argument('--key-bytes', default=''); a.add_argument('--sig-bytes', default='')
    a.add_argument('--skip', type=int, default=0, help='skip the first N txs of the nonce-sorted broadcast (combined runs)'); a.add_argument('--no-balance', action='store_true'); a.add_argument('--pre-block', type=int); a.add_argument('--post-block', type=int)
    a.add_argument('--sender', default='0x8F058fE6b568D97f85d517Ac441b52B95722fDDe')
    o = a.parse_args()
    b = json.load(open(o.broadcast)); fx = json.load(open(o.fixture))
    cases = fx['cases']
    txs = [t for t in b['transactions'] if t.get('function') and t['function'].startswith('bench(')] or \
          [t for t in b['transactions'] if t.get('transactionType') == 'CALL']
    txs_all = txs
    if o.skip or len(txs) != len(cases):
        _f = sorted(txs, key=lambda t: h(rpc(o.rpc, 'eth_getTransactionByHash', [t['hash']])['nonce']))
        txs = _f[o.skip:o.skip + len(cases)]
    if len(txs) != len(cases): sys.exit(f'STOP: {len(txs)} txs but {len(cases)} fixture cases')
    rows, bad = [], 0
    # forge lists transactions in confirmation order, not send order: sort by nonce (= send order = fixture order)
    fetched = [(t, rpc(o.rpc, 'eth_getTransactionByHash', [t['hash']])) for t in txs]
    fetched.sort(key=lambda p: h(p[1]['nonce']))
    for i, ((t, tx), c) in enumerate(zip(fetched, cases)):
        r = rpc(o.rpc, 'eth_getTransactionReceipt', [t['hash']])
        inp = tx['input'].lower()
        for k in ('msg', 'sig', 'input', 'payload'):
            want = c[k][2:].lower() if k in c else ''
            if k == 'payload' and fx.get('pointerSentinel') and o.pointer:
                want = want.replace(fx['pointerSentinel'][2:].lower(), o.pointer[2:].lower())
            if k in c and want not in inp: sys.exit(f'STOP: tx {t["hash"]} calldata does not contain fixture case {i} field {k}')
        blk = rpc(o.rpc, 'eth_getBlockByNumber', [r['blockNumber'], False])
        ev = [l for l in r['logs'] if l['topics'][0].lower() == VERIFIED.lower()]
        if len(ev) != 1 or r['status'] != '0x1': sys.exit(f'STOP: tx {t["hash"]} status={r["status"]} events={len(ev)}')
        d = ev[0]['data'][2:]; ok = int(d[:64], 16) == 1; before = int(d[64:128], 16); after = int(d[128:192], 16)
        gas_used, egp = h(r['gasUsed']), h(r['effectiveGasPrice'])
        l1 = h(r.get('l1Fee', '0x0')); op = h(r.get('operatorFeeScalar', '0x0')) if 'operatorFeeScalar' in r else 0
        l2 = gas_used * egp; total = l2 + l1
        if ok != c['expected']: bad += 1
        calldata = (len(tx['input']) - 2) // 2
        rows.append(dict(scheme=o.scheme, variant=o.variant, security_level=o.level, case=i, kind=c['kind'], expected_ok=c['expected'], ok=ok,
            tx_hash=t['hash'], block=h(r['blockNumber']), timestamp=h(blk['timestamp']), gas_used=gas_used, verify_gas=before - after,
            effective_gas_price_wei=egp, l2_exec_fee_wei=l2, l1_data_fee_wei=l1, total_fee_wei=total, total_fee_eth=total / 1e18,
            data_share_pct=round(100 * l1 / total, 3), calldata_bytes=calldata, l1_gas_used=h(r.get('l1GasUsed', '0x0')),
            l1_gas_price_wei=h(r.get('l1GasPrice', '0x0')), da_footprint_gas=h(r.get('blobGasUsed', '0x0')),
            sig_bytes=o.sig_bytes, key_bytes=o.key_bytes))
    if bad: sys.exit(f'STOP: {bad} events differ from expected ok flags')
    with open(o.out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    if o.no_balance:
        print('balance validation: done over the whole run by validate_run.py (this slice shares blocks with neighbours)')
    else:
        blocks = sorted({r['block'] for r in rows})
        pre = o.pre_block if o.pre_block is not None else blocks[0] - 1
        post = o.post_block if o.post_block is not None else blocks[-1]
        bal = lambda n: h(rpc(o.rpc, 'eth_getBalance', [o.sender, hex(n)])); nonce = lambda n: h(rpc(o.rpc, 'eth_getTransactionCount', [o.sender, hex(n)]))
        dbal = bal(pre) - bal(post); dn = nonce(post) - nonce(pre); s = sum(r['total_fee_wei'] for r in rows)
        print(f'blocks {sorted(set(r["block"] for r in rows))}; txs in range from sender (nonce delta) = {dn}, bench txs = {len(rows)}')
        print(f'sum of receipt fees = {s} wei; balance({pre}) - balance({post}) = {dbal} wei; diff = {dbal - s} wei')
        json.dump(dict(pre_block=pre, post_block=post, balance_delta_wei=dbal, receipt_fee_sum_wei=s, diff_wei=dbal - s, sender_nonce_delta=dn),
                  open(o.out.replace('.csv', '.validation.json'), 'w'), indent=1)
    def st(name, xs):
        if not xs: return
        sd = statistics.pstdev(xs) if len(xs) > 1 else 0
        print(f'  {name}: n={len(xs)} mean={statistics.mean(xs):.1f} median={statistics.median(xs):.1f} min={min(xs)} max={max(xs)} sd={sd:.1f}')
    for lab, sel in (('valid', lambda r: r['expected_ok']), ('invalid', lambda r: not r['expected_ok'])):
        rs = [r for r in rows if sel(r)]
        print(lab); st('gas_used', [r['gas_used'] for r in rs]); st('verify_gas', [r['verify_gas'] for r in rs])
        st('total_fee_wei', [r['total_fee_wei'] for r in rs]); st('l1_data_fee_wei', [r['l1_data_fee_wei'] for r in rs])
        st('calldata_bytes', [r['calldata_bytes'] for r in rs])
main()
