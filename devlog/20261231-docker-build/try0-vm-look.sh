#!/bin/bash
# try0: what the VM has for a DNS wall. Reads only, changes nothing.
#
#     colima ssh --profile ccage2-ccage-dockerfile-examples -- sudo bash < try0-vm-look.sh
grep PRETTY /etc/os-release
uname -r
echo "--- tools"
for t in dnsmasq ipset nft iptables unbound coredns python3; do printf '%-10s %s\n' $t "$(command -v $t || echo no)"; done
iptables --version
echo "--- kernel sets"
modprobe -n -v ip_set 2>&1 | head -2
modprobe -n -v xt_set 2>&1 | head -2
modprobe -n -v nft_set_hash 2>&1 | head -2
echo "--- port 53"
ss -lntup | grep ':53 ' || echo nothing listens on 53
echo "--- resolv.conf"
cat /etc/resolv.conf | grep -v '^#'
echo "--- docker"
docker version -f '{{.Server.Version}}'
docker buildx version 2>&1 | head -1
cat /etc/docker/daemon.json 2>/dev/null
ip -4 -o addr show docker0
echo "--- rules now"
iptables -S DOCKER-USER
iptables -S CCAGE 2>&1
docker network ls
echo "--- apt has"
apt-cache policy dnsmasq-base ipset 2>/dev/null | grep -E '^[a-z]|Candidate'
