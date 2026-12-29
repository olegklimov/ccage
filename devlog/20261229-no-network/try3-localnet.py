#!/usr/bin/env python3
"""Which network step of ccage does macOS count as "local network"? try3-localnet.py
Run it with the Python that got the question, from the same terminal: python3.14 try3-localnet.py
Each step alone, with its time and its error. A step that macOS denies fails with "[Errno 65] No route to host",
a denied name lookup just finds nothing. The last step is a real local network connection (to the router),
to show what a denial looks like for this Python. Sends nothing but TCP connects and one TLS handshake."""
import http.server, os, re, socket, ssl, subprocess, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import ccage_proxy


def step(what, f):
    t = time.time()
    try:
        r = f()
    except Exception as e:
        r = 'FAILED, ' + ccage_proxy.told(e)
    print('%5.2fs  %-52s %s' % (time.time() - t, what, r))


def connect(host, port, tls=False):
    s = socket.create_connection((host, port), timeout=5)
    if tls:
        s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
    peer = s.getpeername()[0]
    s.close()
    return 'connected to %s' % peer


def old_bind():
    s = http.server.HTTPServer(('127.0.0.1', 0), http.server.BaseHTTPRequestHandler)
    s.server_close()
    return 'bound, server_name %r' % s.server_name


def router():
    out = subprocess.run(['route', '-n', 'get', 'default'], capture_output=True, text=True).stdout
    m = re.search(r'gateway: (\S+)', out)
    return connect(m[1], 80) if m else 'no default route'


print(sys.executable, sys.version.split()[0])
proxy = ccage_proxy.Proxy({'x-api-key': 'none'})
step('the proxy as it is now: bind 127.0.0.1', lambda: 'port %d' % proxy.port)
step('connect to the proxy on 127.0.0.1', lambda: connect('127.0.0.1', proxy.port))
step('look up api.anthropic.com', lambda: socket.getaddrinfo(ccage_proxy.UPSTREAM, 443)[0][4][0])
step('TLS to api.anthropic.com:443', lambda: connect(ccage_proxy.UPSTREAM, 443, tls=True))
print('--- what the proxy did before the fix, at bind time:')
step('socket.gethostbyaddr("127.0.0.1")', lambda: socket.gethostbyaddr('127.0.0.1'))
step('socket.getfqdn("127.0.0.1")', lambda: socket.getfqdn('127.0.0.1'))
step('http.server.HTTPServer(("127.0.0.1", 0))', old_bind)
print('--- a real local network connection, for comparison:')
step('connect to the router, port 80', router)
proxy.close()
