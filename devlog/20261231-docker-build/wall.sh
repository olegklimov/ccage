#!/bin/bash
# The wall, as root in the VM. The arguments are the hosts that containers on docker0 may reach.
#
#     colima ssh --profile P -- sudo bash -s pypi.org files.pythonhosted.org < wall.sh
#
# Two parts, both software the Colima VM already has:
# - A second dnsmasq on docker0. It forwards the listed names (and their subdomains) to the VM's resolver,
#   and puts every address it answers with into the nft set ok4. Any other name: REFUSED, and a log line.
# - An nft table. DNS from docker0 to any address lands in that dnsmasq. What a container sends anywhere
#   else passes for an address in ok4 and is rejected otherwise, IPv6 included.
# Only the default bridge works: on a network made by `docker network create`, docker's own resolver
# answers the container and asks from the VM, around the wall.
set -e
BR=docker0
PORT=5399
LOG=/var/log/ccage-dns.log
ADDR=$(ip -4 -o addr show $BR | awk '{print $4}' | cut -d/ -f1)
UP=$(awk '/^nameserver/ {print $2; exit}' /etc/resolv.conf)

# the rules of the closed network that ccage.py sets now, they reject all of docker0
iptables -D DOCKER-USER -i $BR -j CCAGE 2>/dev/null || true
iptables -D INPUT -i $BR -j REJECT 2>/dev/null || true

nft -f - <<EOF
table inet ccage
delete table inet ccage
table inet ccage {
    set ok4 { type ipv4_addr; }
    chain dns {
        type nat hook prerouting priority dstnat - 10;
        iifname "$BR" meta l4proto { tcp, udp } th dport 53 redirect to :$PORT
    }
    chain to_vm {
        type filter hook input priority filter - 10;
        iifname "$BR" meta l4proto { tcp, udp } th dport $PORT accept
        iifname "$BR" reject
    }
    chain to_world {
        type filter hook forward priority filter - 10;
        iifname "$BR" ip daddr @ok4 accept
        iifname "$BR" reject
    }
}
EOF

if [ -f /run/ccage-dns.pid ]; then
    pkill -F /run/ccage-dns.pid || true
    sleep 0.3
fi
args=()
for h; do args+=("--server=/$h/$UP" "--nftset=/$h/4#inet#ccage#ok4"); done
: > $LOG
# cache-size=0: every answer comes from upstream, so every answer is put into the set
dnsmasq --conf-file=/dev/null --pid-file=/run/ccage-dns.pid --no-resolv --no-hosts --bind-interfaces \
    --listen-address=$ADDR --port=$PORT --cache-size=0 --filter-AAAA --log-queries --log-facility=$LOG "${args[@]}"
echo "the wall is up on $BR: dnsmasq on $ADDR:$PORT, upstream $UP, hosts: $*"
