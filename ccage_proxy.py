"""The one door of a closed ccage container: a proxy on the Mac's loopback that forwards to the Claude API.

The container gets a random token in place of the credential. The proxy takes requests that carry the token,
puts the real credential in, and sends them to api.anthropic.com and nowhere else. So the real credential is
never in the container, and a request cannot go out under somebody else's key.

Standard library only, one thread per request.
"""
import hmac, http.client, http.server, json, secrets, socketserver, sys, threading

UPSTREAM = 'api.anthropic.com'
PATHS = {('POST', '/v1/messages'), ('POST', '/v1/messages/count_tokens')}
MAX_BODY, TIMEOUT, MAX_NOTES = 64 << 20, 600, 50
# Not passed on in either direction: per-connection headers, and what the proxy sets itself.
DROP = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'proxy-connection', 'te', 'trailer',
        'transfer-encoding', 'upgrade', 'host', 'content-length', 'x-api-key', 'authorization', 'expect'}
# Tool types that pass, by prefix. A tool without a type is the client's own. web_search is the one here that
# reaches outside: a query goes to a search engine. The others run in the container or in Anthropic's sandbox.
TOOLS = ('web_search_', 'bash_', 'text_editor_', 'computer_', 'memory_', 'code_execution_', 'tool_search_tool_')
SOURCES = ('base64', 'text', 'content')


class Refuse(Exception):
    def __init__(self, status, why):
        self.status, self.why = status, why


def told(e):
    """An error with its class, and for a failed system call the number and the text: ConnectionRefusedError: [Errno 61] ..."""
    return '%s: %s' % (type(e).__name__, e)


def sources(blocks):
    """Content blocks: an image or a document passes when its bytes are in the request. A source by URL makes
    Anthropic's servers fetch it, one by file id reads the account. The input of a tool call is not looked into."""
    for b in blocks if isinstance(blocks, list) else []:
        if not isinstance(b, dict):
            continue
        src = b.get('source')
        if isinstance(src, dict):
            if src.get('type') not in SOURCES:
                raise Refuse(403, 'a source of type %s in a block %s' % (str(src.get('type'))[:40], str(b.get('type'))[:40]))
            sources(src.get('content'))
        elif src is not None and not isinstance(src, str):     # a string is the label of a search result
            raise Refuse(400, 'a source that is not an object')
        sources(b.get('content'))


def checked(body):
    """The request body, parsed and written again, so the API reads exactly what was checked here.
    Refused: what makes Anthropic's servers connect to a place the request names. Tools and content sources
    pass by a list of known types, an unknown one is refused."""
    try:
        req = json.loads(body)
    except ValueError:
        raise Refuse(400, 'the body is not JSON')
    if not isinstance(req, dict):
        raise Refuse(400, 'the body is not a JSON object')
    if req.get('mcp_servers'):
        raise Refuse(403, 'mcp_servers in the request')
    tools = req.get('tools') or []
    if not isinstance(tools, list):
        raise Refuse(400, 'tools is not a list')
    for t in tools:
        if not isinstance(t, dict):
            raise Refuse(400, 'a tool that is not an object')
        kind = t.get('type')
        if kind not in (None, 'custom') and not str(kind).startswith(TOOLS):
            raise Refuse(403, 'the tool type %s' % str(kind)[:40])
    system, messages = req.get('system'), req.get('messages')
    sources(system)
    for m in messages if isinstance(messages, list) else []:
        if isinstance(m, dict):
            sources(m.get('content'))
    return json.dumps(req).encode()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):       # the terminal belongs to the container
        pass

    def answer(self, status, msg):
        body = json.dumps({'type': 'error', 'error': {'type': 'api_error', 'message': 'ccage proxy: ' + msg}}).encode()
        self.send_response(status)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(body)))
        self.send_header('connection', 'close')
        self.end_headers()
        self.wfile.write(body)

    def serve(self):
        proxy = self.server.proxy
        self.close_connection = True        # one request per connection: no framing to get wrong after an error
        path = self.path.split('?')[0]
        try:
            sent = self.headers.get('x-api-key') or self.headers.get('authorization', '')[len('Bearer '):]
            if not hmac.compare_digest(sent.encode(), proxy.token.encode()):
                raise Refuse(403, 'no token')
            if (self.command, path) not in PATHS:
                raise Refuse(403, 'path')
            if self.headers.get('transfer-encoding') or not self.headers.get('content-length', '').isdigit():
                raise Refuse(411, 'no content-length')
            size = int(self.headers['content-length'])
            if size > MAX_BODY:
                raise Refuse(413, 'a body above %dM' % (MAX_BODY >> 20))
            body = checked(self.rfile.read(size))
        except Refuse as e:
            proxy.note('%s %s: %s' % (self.command, path[:80], e.why))
            return self.answer(e.status, 'refused, %s' % e.why)
        head = {k: v for k, v in self.headers.items() if k.lower() not in DROP}
        head.update(proxy.cred, **{'content-length': str(len(body))})
        up = http.client.HTTPSConnection(UPSTREAM, timeout=TIMEOUT)
        try:
            try:
                up.request(self.command, self.path, body, head)
                ans = up.getresponse()
            except (OSError, http.client.HTTPException) as e:
                proxy.note('no answer from %s, %s' % (UPSTREAM, told(e)), failed=True)
                return self.answer(502, 'no answer from %s, %s' % (UPSTREAM, told(e)))
            proxy.passed += 1
            sized = ans.getheader('content-length')
            self.send_response(ans.status)
            for k, v in ans.getheaders():
                if k.lower() not in DROP:
                    self.send_header(k, v)
            self.send_header('connection', 'close')
            self.send_header(*(('content-length', sized) if sized else ('transfer-encoding', 'chunked')))
            self.end_headers()
            while True:
                try:
                    piece = ans.read1(65536)        # what is there now: a streamed answer is passed on as it comes
                except (OSError, http.client.HTTPException) as e:
                    proxy.note('the answer of %s broke off, %s' % (UPSTREAM, told(e)), failed=True)
                    return      # without the end of the body: the client sees that it is not whole
                if not piece:
                    break
                self.wfile.write(piece if sized else b'%x\r\n%s\r\n' % (len(piece), piece))
                self.wfile.flush()
            if not sized:
                self.wfile.write(b'0\r\n\r\n')
        except OSError:
            proxy.hangups += 1      # the container closed the connection, as Claude Code does when a request is cancelled
        finally:
            up.close()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = serve


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # Not HTTPServer's: that one asks the resolver for the name of 127.0.0.1 (socket.getfqdn), a lookup
        # nobody needs here, slow on some Macs, and the suspect for the "find devices on local networks" question.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):       # no traceback into the container's terminal
        self.proxy.note(told(sys.exc_info()[1]), failed=True)


class Proxy:
    """Listens on 127.0.0.1, on a port the system picks. cred: the header with the real credential."""

    def __init__(self, cred):
        self.cred, self.token = cred, 'sk-ant-ccage-' + secrets.token_hex(32)
        self.passed, self.hangups, self.notes, self.fails, self.mutex = 0, 0, {}, {}, threading.Lock()
        self.server = Server(('127.0.0.1', 0), Handler)
        self.server.proxy = self
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def note(self, what, failed=False):
        """Counted for the lines at exit: notes is what was refused, fails is what went wrong.
        The words can be the container's: print them through show()."""
        notes = self.fails if failed else self.notes
        with self.mutex:
            if what in notes or len(notes) < MAX_NOTES:
                notes[what] = notes.get(what, 0) + 1

    def close(self):
        self.server.shutdown()
        self.server.server_close()
