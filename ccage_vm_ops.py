"""The VM. Nothing it says is trusted, everything it sends is bounded.

The VM_* scripts run there as root over ssh, vm() is the one way to run them. Their first argument is the
directory of this container in the VM, with upper/, work/ and merged/ of its overlay.
"""
import fcntl, io, os, re, shlex, subprocess, sys, threading

from ccage_base import MAX_FILE, MAX_FILES, MAX_PATH, MAX_TOTAL, PULL_TIMEOUT, Refused, S, die, lock, red, say, show

VM_MOUNT = '''set -e
mkdir -p "$1/upper" "$1/work" "$1/merged"
! mountpoint -q "$1/merged" || umount "$1/merged"
mount -t overlay overlay -o "lowerdir=$2,upperdir=$1/upper,workdir=$1/work,redirect_dir=off,metacopy=off,index=off" "$1/merged"'''
VM_LIST = 'cd "$1/upper" && shift && exec find . -mindepth 1 "$@"'
# One record per path on stdin: a header line "type pathlength contentlength", then exactly that many bytes.
VM_GET = '''cd "$1/merged" || exit 1
while IFS= read -r -d '' p; do
    f="./$p"
    if [ -L "$f" ]; then continue
    elif [ -f "$f" ]; then
        t=F; [ ! -x "$f" ] || t=X
        s=$(stat -c %s "$f") || continue
        printf '%s %d %d\\n%s' "$t" "${#p}" "$s" "$p"
        head -c "$s" "$f"
    elif [ ! -e "$f" ]; then printf 'D %d 0\\n%s' "${#p}" "$p"
    fi
done
printf 'E 0 0\\n'
'''
VM_PUT = 'exec tar -xf - -C "$1/merged"'
VM_CLEAN = '''! mountpoint -q "$1/merged" || umount "$1/merged"
cd "$1/upper" || exit 1
while IFS= read -r -d '' p; do rm -f "./$p"; rmdir -p "$(dirname "./$p")" 2>/dev/null; done
true'''
VM_FORGET = '! mountpoint -q "$1/merged" || umount "$1/merged"; rm -rf "$1"'
VM_HOST = 'getent hosts host.lima.internal | cut -d" " -f1'
# The wall, for every container on docker0, the image build included. The arguments: the ports of the Mac
# that are open ("" or "5000,5001"), then the hosts. Two programs the Colima VM already has:
# - A second dnsmasq on docker0. It forwards a listed name and its subdomains to the VM's resolver and puts
#   the addresses of the answer into the nft set ok4. Any other name is REFUSED, with a line in the log.
# - An nft table. DNS from docker0 to any address lands in that dnsmasq. Other traffic passes to an address
#   in ok4 and to the given ports of the Mac, the rest is rejected, IPv6 too. Answers to a connection that
#   came from outside pass, so a port published with -p works.
# The rules are swapped in one step. dnsmasq restarts only when the hosts changed, and then ok4 is emptied.
# A network made by `docker network create` is not behind the wall: docker's own resolver asks from the VM.
# Prints the Mac's address and the size of the DNS log.
VM_WALL = '''set -e
H=$(''' + VM_HOST + ''')
A=$(ip -4 -o addr show docker0 | awk '{print $4}' | cut -d/ -f1)
UP=$(awk '/^nameserver/ {print $2; exit}' /etc/resolv.conf)
D=/run/ccage-dns L=/var/log/ccage-dns.log
MAC=""; [ -z "$2" ] || MAC="iifname docker0 ip daddr $H tcp dport { $2 } accept"
shift 2
{   printf '%s\\n' "listen-address=$A" port=5399 bind-interfaces no-resolv no-hosts cache-size=0 filter-AAAA \\
        log-queries "log-facility=$L" "pid-file=$D.pid"
    for h; do echo "server=/$h/$UP"; echo "nftset=/$h/4#inet#ccage#ok4"; done
} > $D.new
FLUSH=""
cmp -s $D.new $D.conf && pkill -0 -F $D.pid 2>/dev/null || FLUSH="flush set inet ccage ok4"
nft -f - <<EOF
table inet ccage
flush table inet ccage
table inet ccage {
    set ok4 { type ipv4_addr; }
    chain dns {
        type nat hook prerouting priority dstnat - 10;
        iifname docker0 meta l4proto { tcp, udp } th dport 53 redirect to :5399
    }
    chain to_vm {
        type filter hook input priority filter - 10;
        iifname docker0 ct state established,related accept
        iifname docker0 meta l4proto { tcp, udp } th dport 5399 accept
        iifname docker0 reject
    }
    chain to_world {
        type filter hook forward priority filter - 10;
        iifname docker0 ct state established,related accept
        iifname docker0 ip daddr @ok4 accept
        $MAC
        iifname docker0 reject
    }
}
$FLUSH
EOF
if [ -n "$FLUSH" ]; then
    pkill -F $D.pid 2>/dev/null && sleep 0.3 || true
    mv $D.new $D.conf
    : > $L
    dnsmasq --conf-file=$D.conf
fi
# the rules of ccage before the wall, they reject all of docker0
iptables -D DOCKER-USER -i docker0 -j CCAGE 2>/dev/null || true
iptables -D INPUT -i docker0 -j REJECT 2>/dev/null || true
echo "$H"
stat -c %s $L'''
VM_REFUSED = '''tail -c +$(($2 + 1)) /var/log/ccage-dns.log | awk '/query\\[/ {n=$(NF-2)} /is REFUSED/ {print n}' | sort -u | head -n 30'''


def vm(script, *args, data=b'', limit=1 << 20, timeout=PULL_TIMEOUT):
    words = ('sudo', 'env', 'LC_ALL=C', 'bash', '-c', script, 'ccage', S.vmdir) + args
    p = subprocess.Popen(['ssh', '-F', S.ssh, '-T', S.host, ' '.join(map(shlex.quote, words))], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=None if os.environ.get('CCAGE_DEBUG') else subprocess.DEVNULL)

    def feed():
        try:
            p.stdin.write(data)
            p.stdin.close()
        except OSError:
            pass
    threading.Thread(target=feed, daemon=True).start()
    timer = threading.Timer(timeout, p.kill)
    timer.start()
    try:
        out = p.stdout.read(limit + 1)
    finally:
        timer.cancel()
        if p.poll() is None and len(out) > limit:
            p.kill()
    if len(out) > limit:
        raise Refused('the VM sent more than %d bytes' % limit)
    if p.wait():
        raise Refused('the command in the VM failed or took more than %ds' % timeout)
    return out


def vm_listing():
    """The upper layer: name -> (type, size, ctime). The container cannot set a ctime."""
    expr = ['(', '-false']
    for d in sorted(S.prune):
        expr += ['-o', '-path', './' + re.sub(r'([*?\[\\])', r'\\\1', d)]
    out = vm(VM_LIST, *expr, ')', '-prune', '-o', '-printf', r'%y %s %C@ %P\0', limit=64 << 20)
    upper = {}
    for rec in out.split(b'\0')[:-1]:
        f = rec.split(b' ', 3)
        if len(f) != 4 or not f[1].isdigit():
            raise Refused('a listing that does not match')
        upper[f[3]] = (f[0].decode(errors='replace'), int(f[1]), f[2])
    return upper


def vm_parse(buf, asked):
    """Reads what VM_GET sent. Exact byte counts, it never searches content for a delimiter."""
    f, out, files, total, asked = io.BytesIO(buf), [], 0, 0, set(asked)
    while True:
        m = re.fullmatch(rb'([FXDE]) (\d{1,4}) (\d{1,9})\n', f.readline(20))
        if not m:
            raise Refused('a header that does not match')
        t, plen, clen = m[1].decode(), int(m[2]), int(m[3])
        if t == 'E':
            if f.read(1):
                raise Refused('bytes after the end')
            return out
        files, total = files + (t != 'D'), total + clen
        if plen > MAX_PATH or clen > MAX_FILE or files > MAX_FILES or total > MAX_TOTAL or (t == 'D' and clen):
            raise Refused('a limit exceeded')
        path, data = f.read(plen), f.read(clen)
        if len(path) != plen or len(data) != clen:
            raise Refused('a short read')
        path = path.decode(errors='replace')
        if path not in asked:
            raise Refused('a path that was not asked for, or twice')
        asked.discard(path)
        out.append((t, path, data))


def vm_wall(port):
    """Sets the wall in the VM: the hosts of the project, and the proxy ports of every ccage that runs on this
    project, they share the VM. port: this one's, None when it has none (any more). Returns the Mac's address
    in the VM. A port of a ccage that is gone is dropped, it could belong to another program on the Mac by now."""
    with open(os.path.join(S.state, 'net'), 'w') as turn:
        fcntl.flock(turn, fcntl.LOCK_EX)
        mine, ports = os.path.join(S.state, 'port.' + S.cname), []
        if port:
            with open(mine, 'w') as f:
                f.write(str(port))
            ports.append(port)
        elif os.path.exists(mine):
            os.unlink(mine)
        for n in sorted(os.listdir(S.state)):
            if n.startswith('port.') and n != 'port.' + S.cname:
                gone = lock('name.' + n[5:])
                if gone:
                    gone.close()
                    os.unlink(os.path.join(S.state, n))
                else:
                    ports.append(int(open(os.path.join(S.state, n)).read()))
        out = vm(VM_WALL, ','.join(map(str, ports)), *S.hosts).decode(errors='replace').split()
    if len(out) != 2 or not re.fullmatch(r'\d+(\.\d+){3}', out[0]) or not out[1].isdigit():
        raise Refused('the VM did not set up the network restrictions, it said: %s' % show(out))
    S.dnslog = int(out[1])
    return out[0]


def vm_refused():
    """Prints the names the wall refused since this run set it, as lines for Dockerfile.ccage.hosts. A connect
    to a bare address is not in it."""
    try:
        names = vm(VM_REFUSED, str(S.dnslog)).decode(errors='replace').split()
    except Refused:
        return
    if names:
        say('The container tried to reach these hosts and could not, because they are not in Dockerfile.ccage.hosts. You are in control: you can add legit hosts to the file.')
        sys.stderr.write(red('\r\n'.join(show(n[:100]) for n in names)) + '\r\n')


def vm_start():
    """Starts the VM of the project when it does not run, and checks that it shares the project read-only
    and nothing else of the Mac."""
    profile = S.vm = 'ccage2-' + S.name
    S.docker = ['docker', '--context', 'colima-' + profile]
    if subprocess.run(['colima', 'status', '--profile', profile], capture_output=True).returncode:
        if S.forget:
            die('the VM %s is not running, nothing was removed' % profile)
        say('Starting the VM %s, it mounts %s read-only' % (profile, S.root))
        args = shlex.split(os.environ.get('CCAGE_VM_ARGS', '--cpu 4 --memory 12 --disk 100'))
        if subprocess.run(['colima', 'start', '--profile', profile, '--activate=false', '--vm-type', 'vz', '--vz-rosetta',
                           '--mount-type', 'virtiofs', '--ssh-agent=false', '--mount', S.root] + args).returncode:
            die('colima start failed')
    conf = subprocess.run(['colima', 'ssh-config', '--profile', profile], capture_output=True, text=True).stdout
    host = re.search(r'^Host (\S+)$', conf, re.M)
    if not host:
        die('colima ssh-config --profile %s gave no host' % profile)
    S.ssh, S.host = os.path.join(S.state, 'ssh.conf'), host[1]
    with open(S.ssh, 'w') as f:
        f.write(conf)
    shares = {}
    for line in vm('mount').decode(errors='replace').splitlines():
        f = line.split()
        if len(f) > 5 and f[4] in ('virtiofs', '9p', 'fuse.sshfs'):
            shares[f[2]] = f[5]
    cache = os.path.expanduser('~/Library/Caches/colima')
    extra = [p for p, o in shares.items() if p not in (S.root, '/mnt/lima-rosetta') and not (p == cache and o.startswith('(ro'))]
    if extra or not shares.get(S.root, '').startswith('(ro'):
        die('the VM %s must share %s read-only and nothing else, it shares: %s. Fix it with: colima delete --profile %s'
            % (profile, S.root, show(shares), profile))
