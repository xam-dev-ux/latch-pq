#!/usr/bin/env python3
"""Projections for proposed precompiles + charts, generated from the measured CSVs.

PROJECTION, not measurement: take the measured transaction, replace only the cost of
the verification call by the price a proposal specifies, keep calldata and all other
overhead as measured.

  projected_tx_gas = measured_tx_gas - measured_verify_gas(in call, incl. ~116 call overhead)
                     + calls * CALL_OVERHEAD + proposed_gas + 16 * extra_calldata_bytes
Prices are taken from the EIP texts read on 2026-12-24 (see PRICING below).
Usage: projections.py [ETHUSD] [eth_usd_note]
"""
import csv, math, statistics as st, sys, os
R = 'bench/results'
CALL = 116  # call overhead measured with ecrecover (3,116 in call - 3,000)
ETHUSD = float(sys.argv[1]) if len(sys.argv) > 1 else 1580.74
MAINNET_GP = [6.0e6, 19.8e6]  # wei, observed eth_gasPrice range on 2026-12-24 (see mainnet_estimate_*.txt)

def load(name):
    rows = [r for r in csv.DictReader(open(f'{R}/{name}_sepolia.csv')) if r['kind'] == 'valid']
    f = lambda k: st.mean(float(r[k]) for r in rows)
    return dict(n=len(rows), tx=f('gas_used'), ver=f('verify_gas'), fee=f('total_fee_wei'),
                l1u=f('l1_gas_used'), cd=f('calldata_bytes'))

def mldsa_8355(msg_len, pk=1312, sig=2420, base=6500):          # EIP-8355 ML-DSA-44
    return base + 6 * math.ceil(max(0, (pk + sig + msg_len) - pk - sig) / 32)

M = {k: load(k) for k in ['ecdsa', 'p256', 'fireblocks_mldsa44', 'zknox_dilithium_nist', 'zknox_dilithium_eth',
                          'zknox_falcon_nist', 'zknox_ethfalcon', 'zknox_epervier_nist', 'zknox_ethepervier']}
LABEL = {'ecdsa': 'ECDSA (ecrecover)', 'p256': 'P-256 (0x100)', 'fireblocks_mldsa44': 'ML-DSA-44 Fireblocks',
         'zknox_dilithium_nist': 'ML-DSA-44 ZKNox', 'zknox_dilithium_eth': 'ML-DSA-44 ZKNox (Keccak)',
         'zknox_falcon_nist': 'Falcon-512 ZKNox', 'zknox_ethfalcon': 'ETHFALCON (Keccak)',
         'zknox_epervier_nist': 'EPERVIER', 'zknox_ethepervier': 'ETHEPERVIER (Keccak)'}

import json, urllib.request
def tokens(key):
    """EIP-7623 tokens (zero bytes + 4*nonzero) of the first valid tx's calldata; cached in results/calldata_tokens.json."""
    cp = f'{R}/calldata_tokens.json'
    cache = json.load(open(cp)) if os.path.exists(cp) else {}
    if key not in cache:
        h = [r for r in csv.DictReader(open(f'{R}/{key}_sepolia.csv')) if r['kind'] == 'valid'][0]['tx_hash']
        req = urllib.request.Request('https://sepolia.base.org', json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'eth_getTransactionByHash', 'params': [h]}).encode(),
                                     {'content-type': 'application/json', 'user-agent': 'curl/8'})
        inp = bytes.fromhex(json.load(urllib.request.urlopen(req, timeout=30))['result']['input'][2:])
        cache[key] = dict(bytes=len(inp), zero=inp.count(0), tokens=inp.count(0) + 4 * (len(inp) - inp.count(0)))
        json.dump(cache, open(cp, 'w'), indent=1)
    return cache[key]

MSG = 12  # message bytes in the ML-DSA fixtures (<= 32)
rows = []
def proj(key, eip, proposed, calls, note, extra_data_bytes=0):
    m = M[key]
    t = tokens(key)
    std = m['tx'] - m['ver'] + calls * CALL + proposed + 16 * extra_data_bytes   # extra bytes priced as non-zero
    floor = 21000 + 10 * (t['tokens'] + 4 * extra_data_bytes)                     # EIP-7623 calldata floor (active on Base: eth_estimateGas test)
    gas = max(std, floor)
    rows.append(dict(scheme=LABEL[key], eip=eip, measured_tx_gas=m['tx'], measured_verify_gas=m['ver'],
                     proposed_verify_gas=proposed, calls=calls, standard_projected_gas=std, calldata_floor_gas=floor,
                     projected_tx_gas=gas, floor_binds=floor > std, ratio=m['tx'] / gas, extra_calldata_bytes=extra_data_bytes, note=note))

p44 = mldsa_8355(MSG)
proj('fireblocks_mldsa44', 'EIP-8355', p44, 1,
     'ML-DSA-44 at 0x12, 6500 + 6*ceil(msg/32); needs the 1312 B public key in calldata (measured tx carries a 20 B address)', 1312 - 20)
proj('zknox_dilithium_nist', 'EIP-8355', p44, 1, 'same price; needs the 1312 B public key in calldata', 1312 - 20)
proj('zknox_falcon_nist', 'EIP-8052', 3000, 2,
     'lower bound: H2P (SHAKE256) 1000 + CORE 2000, two precompile calls; native sig/key encodings differ from the measured 1,064 B / 1,024 B', 0)
# EIP-8051 as it read until 2026-12-10 (commit 1ccf659daf, ML-DSA-44 + ML-DSA-ETH, 4500 gas, 32 B message | 2420 B sig | 20,512 B expanded key). SUPERSEDED.
proj('fireblocks_mldsa44', 'EIP-8051 (superseded rev.)', 4500, 1, 'VERIFY_MLDSA 0x12, 4500 gas; 20,512 B expanded key in calldata (Fireblocks prepared blob is 20,545 B, a different layout)', 20512 - 20)
proj('zknox_dilithium_nist', 'EIP-8051 (superseded rev.)', 4500, 1, 'VERIFY_MLDSA 0x12, 4500 gas; 20,512 B expanded key in calldata (ZKNox key is 22,400 B)', 20512 - 20)
proj('zknox_dilithium_eth', 'EIP-8051 (superseded rev.)', 4500, 1, 'VERIFY_MLDSA_ETH 0x13 (Keccak variant), 4500 gas; 20,512 B expanded key in calldata', 20512 - 20)
# --- mainnet fee projection: execution at the mainnet price paid, data fee from the mainnet L1 price per data-gas unit (extra key bytes at 16 units) ---
MN = {'ML-DSA-44 Fireblocks': 'fireblocks_mldsa44', 'ML-DSA-44 ZKNox': 'zknox_dilithium_nist', 'ML-DSA-44 ZKNox (Keccak)': 'zknox_dilithium_eth', 'Falcon-512 ZKNox': 'zknox_falcon_nist'}
def mainnet_fee(r):
    mr = [x for x in csv.DictReader(open(f'{R}/mainnet/{MN[r["scheme"]]}_mainnet.csv')) if x['expected_ok'] == 'True']
    gp = st.mean(float(x['effective_gas_price_wei']) for x in mr)
    unit = st.mean(float(x['l1_data_fee_wei']) / float(x['l1_gas_used']) for x in mr)
    units = st.mean(float(x['l1_gas_used']) for x in mr)
    meas = st.mean(float(x['total_fee_wei']) for x in mr); mdata = st.mean(float(x['l1_data_fee_wei']) for x in mr)
    pex = r['projected_tx_gas'] * gp; pdat = (units + 16 * r['extra_calldata_bytes']) * unit
    return dict(mainnet_measured_fee_eth=meas / 1e18, mainnet_measured_data_share=mdata / meas, projected_exec_fee_eth=pex / 1e18,
                projected_data_fee_eth=pdat / 1e18, projected_fee_eth=(pex + pdat) / 1e18, projected_data_share=pdat / (pex + pdat), fee_ratio=meas / (pex + pdat))
for r in rows:
    r.update(mainnet_fee(r) if r['scheme'] in MN else {})
rows = [r for r in rows if 'mainnet_measured_fee_eth' in r]
os.makedirs(R, exist_ok=True)
with open(f'{R}/projections.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def usd(gas, gp): return gas * gp / 1e18 * ETHUSD
lines = ['PROJECTIONS (not measurements). Source rows: measured means over 15 valid txs on Base Sepolia.',
         f'ETH/USD {ETHUSD} (Coinbase spot, 2026-12-24T19:31Z). Fee rows: execution at the mainnet price paid + L1 data fee at the mainnet price per data unit.', '']
for r in rows:
    lines.append(f"{r['scheme']} via {r['eip']}: measured tx {r['measured_tx_gas']:,.0f} gas -> projected {r['projected_tx_gas']:,.0f} gas [{'EIP-7623 FLOOR BINDS' if r['floor_binds'] else 'floor not binding'}; standard {r['standard_projected_gas']:,.0f}, floor {r['calldata_floor_gas']:,.0f}] "
                 f"(verify {r['measured_verify_gas']:,.0f} -> {r['proposed_verify_gas']:,} + {r['calls']}x{CALL} call overhead + {16*r['extra_calldata_bytes']:,} gas for {r['extra_calldata_bytes']} extra calldata bytes), x{r['ratio']:.1f} lower")
    lines.append(f"    mainnet fee (price paid, L1 price per data unit from the mainnet txs): measured {r['mainnet_measured_fee_eth']:.3e} ETH ({100*r['mainnet_measured_data_share']:.2f} % data) -> projected {r['projected_fee_eth']:.3e} ETH "
                 f"(execution {r['projected_exec_fee_eth']:.3e} + data {r['projected_data_fee_eth']:.3e}; data share {100*r['projected_data_share']:.1f} %), x{r['fee_ratio']:.1f} lower; USD at {ETHUSD}: {r['mainnet_measured_fee_eth']*ETHUSD:.5f} -> {r['projected_fee_eth']*ETHUSD:.5f}")
    lines.append(f"    note: {r['note']}")
lines += ['', 'EIP-8051 current revision (since 2026-12-10, commit bdec619add): ML-DSA-65/87 only (17,000 / 27,000 gas); ML-DSA-44 is out of scope, so no row for it.',
          'EIP-8051 rows above use the superseded revision (commit 1ccf659daf and earlier), which priced ML-DSA-44 and ML-DSA-ETH at 4,500 gas.',
          'No projection: EPERVIER / ETHEPERVIER, ETHFALCON (no proposal; EIP-8052 leaves the Keccak PRNG details unspecified).']
open(f'{R}/projections.txt', 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines))

# ---- charts (matplotlib, SVG) ----
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'svg.fonttype': 'none'})
BLUE, ORANGE, INK, MUTED, GRID = '#257de0', '#f47230', '#191919', '#666666', '#e6e6e6'
def style(ax):
    for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
    ax.spines['bottom'].set_color(GRID); ax.tick_params(colors=MUTED, length=0)
    ax.xaxis.grid(True, color=GRID, lw=.8); ax.set_axisbelow(True)
    ax.title.set_color(INK)

# 1: measured verification gas, nine schemes (linear)
order = sorted(M, key=lambda k: M[k]['ver'])
fig, ax = plt.subplots(figsize=(8.2, 4.4))
ys = range(len(order))
ax.barh(list(ys), [M[k]['ver'] / 1e6 for k in order], color=BLUE, height=.55)
for y, k in zip(ys, order):
    ax.text(M[k]['ver'] / 1e6 + .08, y, f"{M[k]['ver']:,.0f}", va='center', color=INK, fontsize=9)
ax.set_yticks(list(ys)); ax.set_yticklabels([LABEL[k] for k in order], color=INK)
ax.set_xlim(0, 9.6); ax.set_xlabel('gas spent inside the verification call, millions (mean of 15 valid signatures, Base Sepolia)', color=MUTED)
ax.set_title('Measured on-chain verification cost, by scheme', loc='left', fontsize=11, fontweight='bold')
style(ax); fig.tight_layout(); fig.savefig(f'{R}/chart_measured_verify_gas.svg'); fig.savefig(f'{R}/chart_measured_verify_gas.png', dpi=130); plt.close(fig)

# 2: measured vs projected tx gas (log), where a proposal exists
fig, ax = plt.subplots(figsize=(9.4, 1.0 + 0.95 * len(rows)))
n = len(rows)
for i, r in enumerate(rows):
    y = n - 1 - i
    ax.barh(y + .17, r['measured_tx_gas'], height=.3, color=BLUE)
    ax.barh(y - .17, r['projected_tx_gas'], height=.3, color='white', edgecolor=ORANGE, hatch='////', lw=1.2)
    ax.text(r['measured_tx_gas'] * 1.12, y + .17, f"measured {r['measured_tx_gas']:,.0f}", va='center', fontsize=8.5, color=INK)
    ax.text(r['projected_tx_gas'] * 1.12, y - .17, f"projected {r['projected_tx_gas']:,.0f}" + (" (calldata floor)" if r['floor_binds'] else ""), va='center', fontsize=8.5, color=INK)
ax.set_xscale('log'); ax.set_xlim(1e4, 6e7)
ax.set_yticks(range(n)); ax.set_yticklabels([f"{r['scheme']}\n{r['eip']}" for r in rows][::-1], color=INK)
ax.set_xlabel('whole-transaction gas (log scale)', color=MUTED)
ax.set_title('PROJECTION vs measurement: only the verification price is replaced', loc='left', fontsize=11, fontweight='bold')
style(ax); fig.tight_layout(); fig.savefig(f'{R}/chart_projection_tx_gas.svg'); fig.savefig(f'{R}/chart_projection_tx_gas.png', dpi=130); plt.close(fig)
print('charts written')
