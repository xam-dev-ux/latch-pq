#!/usr/bin/env python3
"""Final mainnet cost estimate. Read-only (eth_gasPrice, GasPriceOracle.getL1Fee via eth_call).
Execution gas per transaction = gasUsed of the rehearsal on a Base mainnet fork (bench/broadcasts/fork_rehearsal/*.json), which runs the exact
bytecode and calldata that will be sent (ETHFALCON family built with its upstream toolchain). L1 data fee = oracle quote for each tx's real input.
Usage: estimate_mainnet_final.py [ETHUSD] [gas_price_wei_override...]  (prices evaluated: current, and the 12M-wei cap)"""
import json, subprocess, sys, urllib.request
RPC = 'https://mainnet.base.org'; ORACLE = '0x420000000000000000000000000000000000000F'; CAP = 12_000_000
USD = float(sys.argv[1]) if len(sys.argv) > 1 else 1580.74
def rpc(m, p):
    r = urllib.request.Request(RPC, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'content-type': 'application/json', 'user-agent': 'curl/8'})
    return json.load(urllib.request.urlopen(r, timeout=60))['result']
def l1(inp): return int(subprocess.check_output(['cast', 'call', ORACLE, 'getL1Fee(bytes)(uint256)', inp + 'ab' * 110, '--rpc-url', RPC]).decode().split()[0])
gp = int(rpc('eth_gasPrice', []), 16)
D = 'bench/broadcasts/fork_rehearsal/'
steps = [('1 DeployBench: harness + Fireblocks helper/key blob/verifier', 'DeployBench'),
         ('2 DeployZknoxDilithium: 2 verifiers + 2 setKey', 'DeployZknoxDilithium'),
         ('3 DeployZknoxFalcon: 4 verifiers (upstream toolchain)', 'DeployZknoxFalcon'),
         ('4 RunMainnet: 9 schemes x (5 valid + 1 invalid)', 'RunMainnet')]
tot = {}
res = []
for label, f in steps:
    d = json.load(open(D + f + '.json'))
    rec = {r['transactionHash']: r for r in d['receipts']}
    gas = sum(int(r['gasUsed'], 16) for r in d['receipts'])
    l1f = sum(l1(t['transaction']['input']) for t in d['transactions'])
    res.append((label, len(d['transactions']), gas, l1f))
print(f'mainnet eth_gasPrice now = {gp} wei; cap = {CAP} wei; ETH/USD {USD} (Coinbase spot 2026-12-24T16:09Z)\n')
print(f'{"step":62} {"txs":>4} {"gas":>12} {"L1 data fee ETH":>16} {"exec @now ETH":>14} {"exec @cap ETH":>14}')
G = 0; L = 0; n = 0
for label, k, gas, l1f in res:
    print(f'{label:62} {k:>4} {gas:>12,} {l1f/1e18:>16.3e} {gas*gp/1e18:>14.3e} {gas*CAP/1e18:>14.3e}'); G += gas; L += l1f; n += k
print(f'{"TOTAL":62} {n:>4} {G:>12,} {L/1e18:>16.3e} {G*gp/1e18:>14.3e} {G*CAP/1e18:>14.3e}')
for name, p in (('at current price', gp), ('worst case: every tx at the 12M-wei cap', CAP)):
    t = (G * p + L) / 1e18
    print(f'\nTOTAL {name}: {t:.3e} ETH = ${t*USD:.2f}   (execution {G*p/1e18:.3e} + L1 data {L/1e18:.3e})')
print('budget 0.01 ETH; wallet balance on mainnet:', int(rpc('eth_getBalance', ['0x8F058fE6b568D97f85d517Ac441b52B95722fDDe', 'latest']), 16) / 1e18, 'ETH')
