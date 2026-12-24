#!/usr/bin/env python3
"""Estimate the cost of the mainnet run before sending anything. Read-only (eth_call / eth_gasPrice only).
Each step is printed. Inputs: measured Sepolia gas (CSV) where it exists, otherwise in-call gas from the local simulation +
the harness overhead observed in the measured runs; mainnet gas price; L1 data fee from the GasPriceOracle.getL1Fee(bytes) on mainnet."""
import csv, json, statistics, subprocess, sys, urllib.request
RPC = 'https://mainnet.base.org'; ORACLE = '0x420000000000000000000000000000000000000F'
PRICE = float(sys.argv[1]) if len(sys.argv) > 1 else 1580.74
def rpc(m, p):
    r = urllib.request.Request(RPC, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'content-type': 'application/json', 'user-agent': 'curl/8'})
    return json.load(urllib.request.urlopen(r, timeout=60))['result']
def sh(*a): return subprocess.check_output(a).decode().strip()
def l1fee(data_hex):  # unsigned-tx-like payload: calldata + ~110 bytes envelope placeholder (nonce, prices, gas, to, value, chainid, sig)
    return int(sh('cast', 'call', ORACLE, 'getL1Fee(bytes)(uint256)', data_hex + 'ab' * 110, '--rpc-url', RPC).split()[0])
def cd_gas(data): b = bytes.fromhex(data[2:] if data.startswith('0x') else data); z = b.count(0); return 4 * z + 16 * (len(b) - z), z + 4 * (len(b) - z)
gp = int(sys.argv[2]) if len(sys.argv) > 2 else int(rpc('eth_gasPrice', []), 16)
blk = rpc('eth_getBlockByNumber', ['latest', False]); basefee = int(blk['baseFeePerGas'], 16)
print(f'mainnet eth_gasPrice = {gp} wei ({gp/1e9:.6f} gwei); latest block baseFee = {basefee} wei; block {int(blk["number"],16)}')
HARNESS_OVERHEAD = 2600   # measured: 2,556 (ecdsa), 2,562 (p256), 3,046 (fireblocks)
rows = []
def case(name, fixture, incall=None, csvf=None, n=5):
    fx = json.load(open(fixture)); c = fx['cases'][0]
    if 'payload' not in c: c = dict(c, payload=sh('cast', 'calldata', 'verify(address,bytes,bytes)', '0x' + '11' * 20, c['msg'], c['sig']), expectedWord='0x' + '00' * 31 + '01')
    inner = c['payload'].replace(fx.get('pointerSentinel', '0x')[2:], '11' * 20) if fx.get('pointerSentinel') else c['payload']
    target = '0x' + '11' * 20
    cd = sh('cast', 'calldata', 'bench(bytes32,address,bytes,bytes32)', '0x' + '00' * 32, target, inner, c['expectedWord'] if c['expectedWord'].startswith('0x') else '0x' + '00' * 32)
    cg, tok = cd_gas(cd)
    if csvf:
        rs = [r for r in csv.DictReader(open(csvf)) if r['expected_ok'] == 'True']; gas = statistics.mean(int(r['gas_used']) for r in rs); src = 'measured on Sepolia'
    else:
        gas = max(21000 + cg + incall + HARNESS_OVERHEAD, 21000 + 10 * tok); src = 'local in-call gas + calldata + harness overhead'
    gas = max(gas, 21000 + 10 * tok)
    l2 = gas * gp; l1 = l1fee(cd); tot = l2 + l1
    rows.append((name, gas, len(bytes.fromhex(cd[2:])), l2, l1, tot, src, n))
    print(f'{name}: gasUsed {gas:,.0f} ({src}); calldata {len(bytes.fromhex(cd[2:]))} B; L2 exec {gas:,.0f} x {gp} = {l2/1e18:.3e} ETH; L1 data {l1/1e18:.3e} ETH; total {tot/1e18:.3e} ETH x {n} txs = {n*tot/1e18:.3e} ETH')
F = 'bench/fixtures/'; R = 'bench/results/'
case('ecdsa-secp256k1', F + 'ecdsa.json', csvf=R + 'ecdsa_sepolia.csv')
case('p256-precompile', F + 'p256_cases.json', csvf=R + 'p256_sepolia.csv')
case('fireblocks-mldsa44', F + 'fireblocks.json', csvf=R + 'fireblocks_mldsa44_sepolia.csv')
case('zknox-dilithium-nist', F + 'zknox_dilithium_nist.json', incall=8090000)
case('zknox-dilithium-eth', F + 'zknox_dilithium_eth.json', incall=4830000)
case('zknox-falcon512-nist', F + 'zknox_falcon_nist.json', incall=3624000)
case('zknox-ethfalcon', F + 'zknox_ethfalcon.json', incall=1336000)
case('zknox-epervier-nist', F + 'zknox_epervier_nist.json', incall=3825000)
case('zknox-ethepervier', F + 'zknox_ethepervier.json', incall=1564000)
per_run = sum(r[7] * r[5] for r in rows)
print(f'\nBENCH TRANSACTIONS (5 per scheme, valid signatures): total {per_run/1e18:.3e} ETH')
# setup deployments: gas from measured Sepolia deployments / local broadcasts, data fee from real creation bytes
setups = []
def setup(name, gas, creation_hex):
    cg, _ = cd_gas(creation_hex); l2 = gas * gp; l1 = l1fee(creation_hex); setups.append((name, gas, l2, l1))
    print(f'setup {name}: {gas:,} gas x {gp} = {l2/1e18:.3e} ETH; L1 data {l1/1e18:.3e} ETH')
def art(c, path): return json.load(open(f'out/{path}/{c}.json'))['bytecode']['object']
hel = open('lib/fireblocks-mldsa/helpers/f1600_170.hex').read().strip(); blob = open('bench/fixtures/fireblocks_blob.hex').read().strip()
setup('BenchHarness', 159479, art('BenchHarness', 'BenchHarness.sol')[2:])
setup('Fireblocks Keccak helper (once per chain)', 4716322, hel)
setup('Fireblocks key blob (per key)', 4434501, blob)
setup('Fireblocks MLDSA44Verifier', 5175028, art('MLDSA44Verifier', 'MLDSA44Verifier.sol')[2:])
setup('ZKNox dilithium NIST verifier', 3178505, art('ZKNOX_dilithium', 'ZKNOX_dilithium.sol')[2:])
setup('ZKNox dilithium EVM-tuned verifier', 2483551, art('ZKNOX_ethdilithium', 'ZKNOX_ethdilithium.sol')[2:])
setup('ZKNox dilithium NIST key (setKey, per key)', 4837711, open('bench/fixtures/zknox_dilithium_nist_key.hex').read().strip())
setup('ZKNox dilithium EVM-tuned key (setKey, per key)', 4837771, open('bench/fixtures/zknox_dilithium_eth_key.hex').read().strip())
for c, f, g in (('ZKNOX_falcon', 'ZKNOX_falcon', 0), ('ZKNOX_ethfalcon', 'ZKNOX_ethfalcon', 0), ('ZKNOX_epervier', 'ZKNOX_epervier', 0), ('ZKNOX_ethepervier', 'ZKNOX_ethepervier', 0)):
    code = art(c, f + '.sol'); rt = len(json.load(open(f'out/{f}.sol/{c}.json'))['deployedBytecode']['object'][2:]) // 2
    setup(f'{c} verifier (gas ESTIMATED = 32,000 + 200 x {rt} B runtime + 8% constructor/other)', int((32000 + 200 * rt) * 1.08), code[2:])
sd = sum(s[2] + s[3] for s in setups)
print(f'\nSETUP DEPLOYMENTS: total {sd/1e18:.3e} ETH')
tot = per_run + sd
print(f'\nTOTAL ESTIMATE at current gas price: {tot/1e18:.3e} ETH = ${tot/1e18*PRICE:.4f} at ETH/USD {PRICE}')
for mult in (1, 3, 10):
    print(f'  gas price x{mult}: {(per_run + sd + (mult-1)*sum(r[3]*r[7] for r in rows) + (mult-1)*sum(s[2] for s in setups))/1e18:.3e} ETH')
print('budget: 0.01 ETH; wallet balance on mainnet:', int(rpc('eth_getBalance', ['0x8F058fE6b568D97f85d517Ac441b52B95722fDDe', 'latest']), 16) / 1e18, 'ETH')
