#!/bin/bash
# try2: `docker build` behind the wall. pip install reaches the index, example.com and 1.1.1.1 fail.
#
#     bash try2.sh
#
# Two builders. The legacy one is what the Mac has (brew's docker brings no buildx). BuildKit is what the
# docker in the VM has, and what remains when the legacy one is removed.
# Then try3: the refused names, read from the log of the DNS server.
P=ccage2-ccage-dockerfile-examples
cd "$(dirname "$0")"
colima ssh --profile $P -- sudo bash -s pypi.org files.pythonhosted.org < wall.sh || exit 1
KEEP='PIP-YES|NET-|ADDR-|Successfully installed|rror'
echo "--- the legacy builder, from the Mac"
DOCKER_BUILDKIT=0 docker --context colima-$P build --no-cache - < try2.Dockerfile 2>&1 | grep -E "$KEEP"
echo "--- BuildKit, in the VM"
colima ssh --profile $P -- docker build --no-cache --progress=plain - < try2.Dockerfile 2>&1 | grep -E "$KEEP"
echo "--- try3: refused names"
colima ssh --profile $P -- sudo cat /var/log/ccage-dns.log | awk '/query\[/ {n=$(NF-2)} /is REFUSED/ {print n}' | sort | uniq -c
