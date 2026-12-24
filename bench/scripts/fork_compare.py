#!/usr/bin/env python3
"""Compare, case by case, the verification gas of a RunMainnet run (fork rehearsal or mainnet) with the Base Sepolia measurements.
Usage: fork_compare.py <rpc_url> <broadcast run-latest.json> [--tol 0.001]
RunMainnet sends, per scheme and in this fixed order, fixture cases 0-4 (valid) and 15 (invalid); transactions are taken in nonce
order and matched to the Sepolia CSV row with the same case index. The event's `ok` flag must equal the fixture expectation."""
import csv, json, sys, urllib.request
rpc_url, path = sys.argv[1], sys.argv[2]
tol = float(sys.argv[sys.argv.index('--tol') + 1]) if '--tol' in sys.argv else 0.001
ORDER = ['ecdsa', 'p256', 'fireblocks_mldsa44', 'zknox_dilithium_nist', 'zknox_dilithium_eth', 'zknox_falcon_nist',
         'zknox_ethfalcon', 'zknox_epervier_nist', 'zknox_ethepervier']
CASES = [0, 1, 2, 3, 4, 15]
def rpc(m, p):
    r = urllib.request.Request(rpc_url, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'content-type': 'application/json', 'user-agent': 'curl/8'})
    return json.load(urllib.request.urlopen(r, timeout=60))['result']
txs = json.load(open(path))['transactions']
# the harness call transactions only (to = harness), in nonce order
txs = sorted([t for t in txs if t.get('function') and 'bench' in t['function']], key=lambda t: int(t['transaction']['nonce'], 16))
assert len(txs) == len(ORDER) * len(CASES), f'expected {len(ORDER)*len(CASES)} harness txs, got {len(txs)}'
worst = 0; bad = 0
print(f'{"scheme":24} {"case":>4} {"kind":8} {"fork verify gas":>15} {"sepolia":>12} {"diff %":>8}  ok')
for si, scheme in enumerate(ORDER):
    ref = {int(r['case']): r for r in csv.DictReader(open(f'bench/results/{scheme}_sepolia.csv'))}
    for ci, case in enumerate(CASES):
        t = txs[si * len(CASES) + ci]
        rc = rpc('eth_getTransactionReceipt', [t['hash']])
        assert rc['status'] == '0x1'
        d = rc['logs'][-1]['data'][2:]
        ok, before, after = (int(d[i * 64:(i + 1) * 64], 16) for i in range(3))
        g = before - after
        r = ref[case]; s = int(r['verify_gas']); diff = (g - s) / s
        exp = r['expected_ok'] == 'True'
        flag = '' if bool(ok) == exp else '  <-- ok MISMATCH'
        bad += bool(flag); worst = max(worst, abs(diff))
        print(f'{scheme:24} {case:>4} {r["kind"][:8]:8} {g:>15,} {s:>12,} {diff*100:>8.3f}{flag}')
print(f'\nworst |diff| = {worst*100:.4f} %  (tolerance {tol*100:.2f} %); ok-flag mismatches: {bad}')
sys.exit(0 if worst <= tol and not bad else 1)
