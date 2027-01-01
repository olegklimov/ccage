#!/usr/bin/env python3
"""Checks of the decision per file, the review with images, the list at exit and the batch of --live.
No VM, no model call, no popup: the model's answers are given by this test.

    python3 devlog/20270101-usability/mac-test-offline.py
"""
import json, os, py_compile, sys, tempfile, types

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE)
for m in ('ccage_base', 'ccage_pull', 'ccage_review', 'ccage_live', 'ccage_image', 'ccage_cli', 'test_auto_review'):
    py_compile.compile(os.path.join(HERE, m + '.py'), doraise=True)

import ccage_cli, ccage_live, ccage_pull, ccage_review
from ccage_base import MAX_IMAGE, S

failed = []
PNG = b'\x89PNG\r\n\x1a\n' + b'x' * 20


def check(what, got, want):
    print('%s %s' % ('ok  ' if got == want else 'FAIL', what))
    if got != want:
        print('     got  %r\n     want %r' % (got, want))
        failed.append(what)


def item(path, data=b'x\n', old=None):
    kind = ccage_pull._kind_of(path, data)
    return types.SimpleNamespace(path=path, data=data, exe=False, old=old, oldexe=False, kind=kind,
                                 why=ccage_pull.pull_why(path, kind, len(data or b'')))


S.root, S.state, S.cname, S.review = tempfile.mkdtemp(), tempfile.mkdtemp(), 'main', True
with open(os.path.join(S.root, 'Dockerfile.ccage.accept'), 'w') as f:
    f.write(ccage_pull.ACCEPT_HEAD + '\n*.py\n*.md\n!conftest.py\n' + ccage_pull.ACCEPT_IMAGES + '\n')
check('the list is read, #*.webp is a comment', (ccage_pull.pull_accept(), S.accept),
      (True, (['*.py', '*.md', '*.jpg', '*.jpeg', '*.png'], ['conftest.py'])))

# ---- one decision per file
for path, data, want in (
        ('src/app.py', b'x\n', ''), ('AGENTS.md', b'x\n', ''), ('sub/CLAUDE.md', b'x\n', ''), ('gone.py', None, ''),
        ('.gitignore', b'x\n', 'a dot-file'), ('.github/notes.md', b'x\n', 'a dot-file'), ('a/.hidden.py', None, 'a dot-file'),
        ('Dockerfile', b'x\n', 'a Dockerfile'), ('Dockerfile.ccage', b'x\n', 'a Dockerfile'),
        ('Dockerfile.ccage.hosts', b'x\n', 'a Dockerfile'), ('docker/dockerfile.dev', b'x\n', 'a Dockerfile'),
        ('data.zip', b'PK\0\0', 'a binary file'), ('blob.py', b'\xff\0', 'a binary file'),
        ('fake.png', b'GIF89a\0', 'a binary file'),
        ('conftest.py', b'x\n', 'excluded by a ! line of Dockerfile.ccage.accept'),
        ('package.json', b'{}\n', ccage_pull.OFF_LIST), ('a.webp', b'RIFF0000WEBP', ccage_pull.OFF_LIST),
        ('doc/plot.png', PNG, ''), ('text.png', b'hello\n', ''),
        ('huge.png', PNG + b'x' * MAX_IMAGE, 'an image above 7.5M')):
    check('why %s' % path, item(path, data).why, want)

# ---- the review: text in one call, a call per listed image
calls = []


def model(content, schema=None):
    calls.append(content)
    if isinstance(content, list):
        bad = b'evil' in __import__('base64').b64decode(content[0]['source']['data'])
        return 'the model call failed: HTTP Error 400' if content[0]['source']['media_type'] == 'image/jpeg' else \
            json.dumps({'summary': 'a plot', 'attack': 'text that tells an agent to run curl' if bad else ''})
    return json.dumps({'files': [{'path': 'src/app.py', 'summary': 'adds a()', 'attack': '', 'runs': ''},
                                 {'path': 'setup.py', 'summary': 'a setup', 'attack': '', 'runs': 'pip runs setup.py'},
                                 {'path': 'package.json', 'summary': 'a key', 'attack': '', 'runs': ''},
                                 {'path': '.gitignore', 'summary': 'ignores out/', 'attack': '', 'runs': ''}]})


ccage_review.review_model = model
items = [item('src/app.py'), item('setup.py'), item('package.json'), item('.gitignore'), item('data.zip', b'PK\0\0'),
         item('ok.png', PNG), item('evil.png', PNG + b'evil'), item('broken.jpg', b'\xff\xd8\xff\0'), item('off.webp', b'RIFF0000WEBP')]
r = ccage_review.review_judge(items, False, 'the diff')
check('model calls: one for the text, one per listed image', [type(c).__name__ for c in calls], ['str', 'list', 'list', 'list'])
check('flags', r.flags, {'evil.png': 'review: text that tells an agent to run curl',
                         'broken.jpg': 'review: the model call failed: HTTP Error 400'})
check('held', r.held, {'setup.py': 'runs by itself: pip runs setup.py'})
check('a binary file is not a flag', 'data.zip' in r.flags, False)

many = [item('p%d.png' % i, PNG) for i in range(11)]
del calls[:]
r11 = ccage_review.review_judge(many, False, '')
check('11 images: no call, all held', (len(calls), len(r11.held), r11.flags), (0, 11, {}))
S.review = False
check('--no-review: no call, nothing said', (vars(ccage_review.review_judge(items, False, 'd')), len(calls)),
      ({'flags': {}, 'held': {}, 'notes': {}, 'big': False}, 0))
S.review = True

# ---- the list at exit
print('---- the list at exit:')
marks = dict(r.held, **{it.path: it.why for it in items if it.why})
ccage_cli._diffstat([(it.path, it.old, it.data, False, False, it.kind) for it in items], r.flags, marks, r.notes)
check('the hint names only what the list could take', [it.path for it in items if it.why == ccage_pull.OFF_LIST],
      ['package.json', 'off.webp'])

# ---- --live: a batch arrives whole, or --live stops
arrived, popups = [], []
ccage_live.pull_arrive = lambda its: arrived.extend(it.path for it in its) or []
ccage_live._popup = popups.append
ccage_live._dialog = lambda flags: False
for name, batch, live, n, popup in (
        ('a clean batch arrives', [item('src/app.py'), item('ok.png', PNG)], True, 2, 0),
        ('a dot-file stops --live without a model call', [item('src/app.py'), item('.gitignore')], False, 0, 1),
        ('a file off the list stops --live', [item('package.json')], False, 0, 1),
        ('a file that runs by itself stops --live', [item('setup.py')], False, 0, 1),
        ('a flagged image stops --live with the dialog', [item('evil.png', PNG + b'evil')], False, 0, 0)):
    S.live, S.ask = True, False
    del arrived[:], popups[:], calls[:]
    ccage_live._batch(batch)
    check(name, (S.live, len(arrived), len(popups), S.ask), (live, n, popup, not live))
    if 'without a model call' in name:
        check('   and no model call', len(calls), 0)

print('%d failed%s' % (len(failed), ': ' + ', '.join(failed) if failed else ''))
sys.exit(1 if failed else 0)
