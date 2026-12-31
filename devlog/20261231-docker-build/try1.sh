#!/bin/bash
# try1: a DNS server in the VM that answers listed names only, and a firewall that follows it.
#
#     bash try1.sh
#
# Sets the wall (wall.sh) in the scratch VM for two hosts, then probes it from a container on docker0.
P=ccage2-ccage-dockerfile-examples
cd "$(dirname "$0")"
colima ssh --profile $P -- sudo bash -s pypi.org files.pythonhosted.org < wall.sh || exit 1
docker --context colima-$P run --rm -i python:3.12-slim python3 - < try1-probe.py
echo "--- the set"
colima ssh --profile $P -- sudo nft list set inet ccage ok4
echo "--- the log of the DNS server"
colima ssh --profile $P -- sudo cat /var/log/ccage-dns.log
