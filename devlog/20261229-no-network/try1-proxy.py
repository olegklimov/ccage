#!/usr/bin/env python3
"""The proxy alone, on the Mac, no VM: try1-proxy.py. Needs ANTHROPIC_API_KEY.
Makes two real calls to the API (a short answer of the smallest model, plain and streamed)."""
import http.client, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import ccage_proxy

proxy = ccage_proxy.Proxy({'x-api-key': os.environ['ANTHROPIC_API_KEY']})
MSG = {'model': 'claude-haiku-5-5', 'max_tokens': 20, 'messages': [{'role': 'user', 'content': 'Say: pong'}]}
wrong = 0


def call(what, expect, method='POST', path='/v1/messages?beta=true', body=MSG, token=None, head={}):
    global wrong
    c = http.client.HTTPConnection('127.0.0.1', proxy.port, timeout=60)
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    c.request(method, path, data, dict({'x-api-key': token or proxy.token, 'anthropic-version': '2023-06-01',
                                        'content-type': 'application/json'}, **head))
    r = c.getresponse()
    text = r.read().decode(errors='replace')
    ok = r.status == expect
    wrong += not ok
    print('%-4s %-34s %d  %s' % ('ok' if ok else 'BAD', what, r.status, text[:90].replace('\n', ' ')))
    return r, text


call('wrong token', 403, token='sk-ant-ccage-wrong')
call('the real key as token', 403, token=os.environ['ANTHROPIC_API_KEY'])
call('token as bearer, bad path', 403, path='/v1/files', head={'authorization': 'Bearer ' + proxy.token, 'x-api-key': ''})
call('GET /v1/models', 403, method='GET', path='/v1/models')
call('path with dots', 403, path='/v1/messages/../files')
call('not JSON', 400, body=b'hello')
call('mcp_servers', 403, body=dict(MSG, mcp_servers=[{'type': 'url', 'url': 'https://example.com/mcp', 'name': 'x'}]))
# The proxy reads the last of the two and sends on only that one, the empty list. The 400 is the API's, about the empty list.
call('mcp_servers twice, empty one last', 400, body=json.dumps(MSG).encode()[:-1] +
     b', "mcp_servers": [{"type": "url", "url": "https://example.com", "name": "x"}], "mcp_servers": []}')
call('web_fetch tool', 403, body=dict(MSG, tools=[{'type': 'web_fetch_20250910', 'name': 'web_fetch'}]))
r, text = call('a message', 200)
if r.status == 200:
    print('     answer:', json.loads(text)['content'])
r, text = call('a streamed message', 200, body=dict(MSG, stream=True))
if r.status == 200:
    print('     events: %d, chunked: %s, ends with message_stop: %s'
          % (text.count('event:'), r.getheader('transfer-encoding'), 'message_stop' in text[-200:]))
r, text = call('count_tokens', 200, path='/v1/messages/count_tokens', body={k: MSG[k] for k in ('model', 'messages')})
r, text = call('an API error passes through', 400, body=dict(MSG, max_tokens='many'))
ccage_proxy.UPSTREAM = '127.0.0.1:1'        # nothing listens there: the failed connect must be told with its errno
r, text = call('the upstream is not there', 502)
print('     the container reads:', json.loads(text)['error']['message'])
print('passed on: %d, refused: %s' % (proxy.passed, proxy.notes))
print('failed: %s' % proxy.fails)
proxy.close()
sys.exit(1 if wrong else 0)
