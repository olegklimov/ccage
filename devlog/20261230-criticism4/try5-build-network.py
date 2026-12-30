#!/usr/bin/env python3
"""try5: does a RUN step of a build have the network after a closed launch?

    python3 try5-build-network.py

It sets the rules of the closed network in the VM of this repository (ccage2-ccage) with ccage's own
start_vm() and net(), with no port open: the state a closed launch leaves behind until the VM restarts.
Then it builds a two line Dockerfile from stdin, with no context, three times: the default network,
--network host, and --network ccage-open (the bridge that --network uses for a container).
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import ccage

S = ccage.S
S.root, S.name, S.cname, S.forget = ROOT, 'ccage', 'try5', False
S.state = os.path.join(ccage.HOME, 'state', S.name)
S.vmdir = '/var/lib/ccage/' + S.cname
os.makedirs(S.state, exist_ok=True)
ccage.start_vm()
print('the rules are set, the Mac is %s in the VM' % ccage.net(None))
print(ccage.vm('iptables -S DOCKER-USER; iptables -S CCAGE').decode())

subprocess.run(S.docker + ['network', 'create', 'ccage-open'], capture_output=True)
DOCKERFILE = b'FROM busybox\nRUN wget -q -T 8 -O /dev/null http://example.com && echo NET-YES || echo NET-NO\n'
for extra in ([], ['--network', 'host'], ['--network', 'ccage-open']):
    p = subprocess.run(S.docker + ['build', '--no-cache'] + extra + ['-'], input=DOCKERFILE, capture_output=True)
    out = (p.stdout + p.stderr).decode(errors='replace')
    print('%-24s %s' % (' '.join(extra) or 'default', ' '.join(w for w in ('NET-YES', 'NET-NO', 'rror') if w in out.split('Running in')[-1])))
