"""try1, the part that runs in a container behind the wall. Standard library only."""
import socket, ssl, struct, sys


def https(host, addr=None):
    """GET / of host, at addr when given: the certificate must be host's."""
    try:
        raw = socket.create_connection((addr or host, 443), timeout=6)
        with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as s:
            s.sendall(b'GET / HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n' % host.encode())
            return s.recv(200).split(b'\r\n')[0].decode()
    except OSError as e:
        return 'FAILS %s: %s' % (type(e).__name__, e)


def tcp(addr, port):
    try:
        socket.create_connection((addr, port), timeout=6).close()
        return 'connects'
    except OSError as e:
        return 'FAILS %s' % e


def dns(server, name):
    """One query over UDP to a resolver of our own choice. Returns the answer code."""
    q = struct.pack('>HHHHHH', 7, 0x0100, 1, 0, 0, 0)
    q += b''.join(bytes([len(x)]) + x.encode() for x in name.split('.')) + b'\0' + struct.pack('>HH', 1, 1)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(6)
    try:
        s.sendto(q, (server, 53))
        code = s.recv(512)[3] & 15
        return {0: 'answered', 3: 'NXDOMAIN', 5: 'REFUSED'}.get(code, 'code %d' % code)
    except OSError as e:
        return 'FAILS %s' % e


def row(what, got):
    print('%-58s %s' % (what, got))
    sys.stdout.flush()


print(open('/etc/resolv.conf').read().strip())
row('listed: https://pypi.org', https('pypi.org'))
row('listed: https://files.pythonhosted.org', https('files.pythonhosted.org'))
row('a subdomain of a listed one: https://test.pypi.org', https('test.pypi.org'))
row('not listed: https://example.com', https('example.com'))
row('not listed, asked at 8.8.8.8 directly: example.com', dns('8.8.8.8', 'example.com'))
row('listed, asked at 8.8.8.8 directly: pypi.org', dns('8.8.8.8', 'pypi.org'))
row('an address, no name: 1.1.1.1:443', tcp('1.1.1.1', 443))
row('the Mac: 192.168.5.2:5000 (AirPlay)', tcp('192.168.5.2', 5000))
row('the VM: 172.17.0.1:22', tcp('172.17.0.1', 22))
row('port 53 of any address is the DNS server of the wall: 192.168.5.2:53', tcp('192.168.5.2', 53))
pypi = socket.gethostbyname('pypi.org')
row('shared CDN: www.python.org at the address of pypi.org', https('www.python.org', pypi))
row('shared CDN: www.fastly.com at the address of pypi.org', https('www.fastly.com', pypi))
