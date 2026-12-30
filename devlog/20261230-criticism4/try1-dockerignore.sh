#!/bin/sh
# try1: what does a build in a Colima VM receive, and does a RUN step have the network?
#
#   sh try1-dockerignore.sh [profile]        default: ccage2-ccage
#
# The context is a temporary directory on the Mac with a whitelist that lets requirements.txt through.
# A: docker build -f Dockerfile.ccage <dir>             the docker client applies the whitelist, or not
# B: the same with DOCKER_BUILDKIT=1
# C: a tar of the allowed files on stdin                the client has nothing to apply
# D: RUN with the default network, and with --network host
# Everything that runs, runs in the VM. The images are removed at the end.
P=${1:-ccage2-ccage}
D="docker --context colima-$P"
T=$(mktemp -d)
trap 'rm -rf "$T"; $D rmi -f ccage-try1:a ccage-try1:b ccage-try1:c >/dev/null 2>&1' EXIT
cd "$T" || exit 1

mkdir src
echo 'six==1.17.0' > requirements.txt
echo 'SECRET=1' > .env
echo 'print(1)' > src/app.py
head -c 3000000 /dev/zero > big.bin
printf '# everything is ignored\n*\n# except\n!requirements.txt\n' > Dockerfile.ccage.dockerignore
printf 'FROM busybox\nCOPY . /ctx\n' > Dockerfile.ccage

echo "== A: build -f Dockerfile.ccage ."
$D build -f Dockerfile.ccage -t ccage-try1:a . 2>&1 | grep -E 'Sending|DEPRECATED|ERROR|rror'
$D run --rm ccage-try1:a find /ctx -type f

echo "== B: DOCKER_BUILDKIT=1 build -f Dockerfile.ccage ."
DOCKER_BUILDKIT=1 $D build -f Dockerfile.ccage -t ccage-try1:b . 2>&1 | tail -3
$D run --rm ccage-try1:b find /ctx -type f 2>&1 | head -20

echo "== C: tar of Dockerfile.ccage and requirements.txt on stdin"
tar -cf - Dockerfile.ccage requirements.txt | $D build -f Dockerfile.ccage -t ccage-try1:c - 2>&1 | grep -E 'Sending|DEPRECATED|ERROR|rror'
$D run --rm ccage-try1:c find /ctx -type f

echo "== D: the rules in the VM, then RUN with the network"
colima ssh --profile "$P" -- sudo iptables -S DOCKER-USER
colima ssh --profile "$P" -- sudo iptables -S INPUT
NET='FROM busybox\nRUN wget -q -T 8 -O /dev/null http://example.com && echo NET-YES || echo NET-NO\n'
echo "-- default network"
printf "$NET" | $D build --no-cache - 2>&1 | grep -E 'NET-|rror'
echo "-- --network host"
printf "$NET" | $D build --no-cache --network host - 2>&1 | grep -E 'NET-|rror'
