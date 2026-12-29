#!/usr/bin/env python3
"""The body check of the proxy, offline: which request shapes pass and which are refused.

    python3 devlog/20261230-criticism3/try1-checked.py

No network, no key. Exit code 1 when a case comes out the other way.
"""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import ccage_proxy as p

URL = {'type': 'url', 'url': 'https://example.com/?d=1'}
user = lambda *blocks: [{'role': 'user', 'content': list(blocks)}]
image = lambda src: {'type': 'image', 'source': src}

CASES = [   # (name, passes, request)
    ('plain, client tool, web search', True, {'system': 's', 'messages': [{'role': 'user', 'content': 'hi'}],
        'tools': [{'name': 'Bash', 'input_schema': {}}, {'type': 'web_search_20250305', 'name': 'web_search'}]}),
    ('image, base64', True, {'messages': user(image({'type': 'base64', 'data': 'x'}))}),
    ('image, url', False, {'messages': user(image(URL))}),
    ('document, file id', False, {'messages': user({'type': 'document', 'source': {'type': 'file', 'file_id': 'f'}})}),
    ('image, url, in a tool result', False, {'messages': user({'type': 'tool_result', 'content': [image(URL)]})}),
    ('image, url, in a content document', False,
        {'messages': user({'type': 'document', 'source': {'type': 'content', 'content': [image(URL)]}})}),
    ('image, url, in system', False, {'system': [image(URL)]}),
    ('source of an unknown type', False, {'messages': user(image({'type': 'new_2027'}))}),
    ('the input of a tool call is left alone', True,
        {'messages': [{'role': 'assistant', 'content': [{'type': 'tool_use', 'input': {'source': URL}}]}]}),
    ('search result, source is a label', True, {'messages': user({'type': 'search_result', 'source': 'https://a', 'content': []})}),
    ('tool web_fetch', False, {'tools': [{'type': 'web_fetch_20260318'}]}),
    ('tool mcp_toolset', False, {'tools': [{'type': 'mcp_toolset'}]}),
    ('tool of an unknown type', False, {'tools': [{'type': 'new_thing_2027'}]}),
    ('mcp_servers', False, {'mcp_servers': [URL]}),
]

bad = 0
for name, passes, req in CASES:
    try:
        p.checked(json.dumps(req).encode())
        got, why = True, ''
    except p.Refuse as e:
        got, why = False, e.why
    bad += got != passes
    print('%s  %-8s %s%s' % ('ok  ' if got == passes else 'FAIL', 'passes' if got else 'refused', name, why and ' | ' + why))
sys.exit(1 if bad else 0)
