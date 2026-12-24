#!/usr/bin/env python3
"""Fill expectedWord of an EPERVIER fixture with the address the verifier recovers for the first (valid) case.
usage: fill_expected.py FIXTURE VERIFIER RPC   (eth_call only; no transaction)"""
import json, subprocess, sys
fx, ver, rpc = sys.argv[1:4]
d = json.load(open(fx))
out = subprocess.check_output(['cast', 'call', ver, d['cases'][0]['payload'], '--rpc-url', rpc]).decode().strip()
word = '0x' + out[2:].rjust(64, '0')
for c in d['cases']: c['expectedWord'] = word
d['recoveredAddress'] = '0x' + word[-40:]
json.dump(d, open(fx, 'w'))
print(fx, 'recovers', d['recoveredAddress'])
