bad=0
ok() { echo "ok    $*"; }
fail() { echo "FAIL  $*"; bad=1; }
note() { echo "note  $*"; }
st() { sed -n "s/^$1:[[:space:]]*//p" /proc/self/status; }

[ "$(id -u)" != 0 ] && ok "uid $(id -u), not root" || fail "runs as root"

if [ "$(st NoNewPrivs)" = 1 ]; then
    ok "no-new-privileges"
else
    fail "no-new-privileges is off, setuid binaries work: $(ls /bin/su /usr/bin/sudo 2>/dev/null | tr '\n' ' ')$([ ! -w /etc/passwd ] || echo 'and /etc/passwd is writable')"
fi

case "$(st CapEff)$(st CapPrm)$(st CapAmb)$(st CapBnd)" in
    *[!0]*) fail "capabilities left: bounding $(st CapBnd), effective $(st CapEff)";;
    *) ok "no capabilities, none to gain";;
esac

[ "$(st Seccomp)" = 2 ] && ok "seccomp filter" || fail "seccomp mode $(st Seccomp), want 2"

case "$(cat /proc/1/comm)" in
    docker-init|tini) ok "own pid namespace";;
    *) fail "pid 1 is $(cat /proc/1/comm), not the init of this container";;
esac

socks=$(ls -d /var/run/docker.sock /run/docker.sock /run/containerd/containerd.sock /run/podman/podman.sock 2>/dev/null | tr '\n' ' ')
[ -z "$socks" ] && ok "no container runtime socket" || fail "runtime socket inside: $socks"

shares=$(awk '{ t = ""; for (i = 7; i < NF; i++) if ($i == "-") { t = $(i + 1); break }
    if (t ~ /^(virtiofs|9p|fuse\.sshfs)$/) print $4 ":" $5 }' /proc/self/mountinfo)
[ -n "$shares" ] || fail "no host directory is mounted, $PWD is not the project"
for s in $shares; do
    root="${s%%:*}"
    at="${s#*:}"
    if [ "$at" != "$PWD" ]; then
        note "host directory also at $at"
    elif [ "$root" = / ]; then
        ok "$at is the whole of what the VM shares"
    else
        fail "$at is $root inside a wider share: the VM holds more of the host than this project"
    fi
done

for g in $(find . -maxdepth 4 -name .git); do
    if [ -d "$g" ] && [ -n "$(ls -A "$g" 2>/dev/null)" ]; then
        fail "$g is a readable git directory"
    elif [ -f "$g" ] && [ -s "$g" ]; then
        fail "$g is a readable git file: $(head -c 80 "$g")"
    elif [ -w "$g" ]; then
        fail "$g is empty but writable"
    else
        ok "$g hidden, not writable"
    fi
done

if command -v bash >/dev/null && command -v timeout >/dev/null; then
    tcp() { timeout 3 bash -c "echo > /dev/tcp/$1/$2" 2>/dev/null; }
    if [ -z "$CCAGE_PROBE_PORT" ]; then
        note "host loopback not probed, no ssh port of the VM known"
    elif tcp ccage-host "$CCAGE_PROBE_PORT"; then
        note "host loopback is reachable: 127.0.0.1:$CCAGE_PROBE_PORT of the host (ssh of this VM) answers at host-gateway. So does anything else that listens on 127.0.0.1 there"
    else
        note "host loopback probe got no answer at host-gateway:$CCAGE_PROBE_PORT"
    fi
    tcp 1.1.1.1 443 && note "outbound network is open (1.1.1.1:443)" || note "outbound network: 1.1.1.1:443 blocked"
else
    note "network not probed, needs bash and timeout in the image"
fi

exit $bad
