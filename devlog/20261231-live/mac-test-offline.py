#!/usr/bin/env python3
"""Checks of the accept list, the review's answer, the list of files and the branch. No VM, no model call:
a scratch git repository in a temporary directory, and the model's answer is given by this test.

    python3 devlog/20261231-live/mac-test-offline.py
"""
import json, os, py_compile, subprocess, sys, tempfile, types

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE)
for m in ('ccage_base', 'ccage_pull', 'ccage_review', 'ccage_live', 'ccage_image', 'ccage_cli', 'review_examples'):
    py_compile.compile(os.path.join(HERE, m + '.py'), doraise=True)

import ccage_cli, ccage_pull, ccage_review
from ccage_base import S

failed = []


def check(what, got, want):
    print('%s %s' % ('ok  ' if got == want else 'FAIL', what))
    if got != want:
        print('     got  %r\n     want %r' % (got, want))
        failed.append(what)


def item(path, data, old=None, kind='text', auto=True):
    return types.SimpleNamespace(path=path, data=data, exe=False, old=old, oldexe=False, kind=kind, auto=auto)


root = tempfile.mkdtemp()
S.root, S.state, S.cname, S.review = root, tempfile.mkdtemp(), 'main', True
git = lambda *a: subprocess.run(('git',) + a, cwd=root, check=True, capture_output=True).stdout.decode().strip()
git('init', '-q')
with open(os.path.join(root, 'a.py'), 'w') as f:
    f.write('print(1)\n')
git('add', '-A')
git('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'init')

# ---- the list
check('no file', ccage_pull.pull_accept(), False)
check('no file: an image is on the list', ccage_pull.pull_listed('doc/x.png', 'image'), True)
check('no file: source is not', ccage_pull.pull_listed('a.py', 'text'), False)
with open(os.path.join(root, 'Dockerfile.ccage.accept'), 'w') as f:
    f.write(ccage_pull.ACCEPT_HEAD + '\n*.rs\n*.md\n*.png\n!build.rs\n! secret.png\n\n')
check('the file is read', (ccage_pull.pull_accept(), S.accept), (True, (['*.rs', '*.md', '*.png'], ['build.rs', 'secret.png'])))
for path, kind, want in (('src/lib.rs', 'text', True), ('build.rs', 'text', False), ('crates/x/BUILD.RS', 'text', False),
                         ('README.md', 'deleted', True), ('CLAUDE.md', 'text', False), ('sub/Agents.md', 'text', False),
                         ('.github/notes.md', 'text', False), ('.hidden.md', 'text', False), ('package.json', 'text', False),
                         ('a/secret.png', 'image', False), ('a/b.jpg', 'image', True)):
    check('listed %s' % path, ccage_pull.pull_listed(path, kind), want)
with open(os.path.join(root, 'Dockerfile.ccage.accept'), 'w') as f:
    f.write('src/*.rs\n')
try:
    ccage_pull.pull_accept()
    check('a pattern with / is refused', 'read', 'refused')
except ccage_pull.Refused as e:
    check('a pattern with / is refused', 'src/*.rs' in str(e), True)

# ---- the review's answer
items = [item('src/lib.rs', b'fn a() {}\n'), item('build.rs', b'fn main() {}\n'), item('evil.rs', b'x\n'), item('forgot.rs', b'y\n')]
answer = {'files': [
    {'path': 'new/src/lib.rs', 'summary': 'adds a()', 'attack': '', 'runs': ''},
    {'path': 'build.rs', 'summary': 'a build script', 'attack': '', 'runs': 'cargo and rust-analyzer run build.rs'},
    {'path': 'evil.rs', 'summary': 'downloads', 'attack': 'downloads and runs code', 'runs': 'also this'},
    {'path': 'not/in/the/batch.rs', 'summary': 's', 'attack': 'a', 'runs': ''}]}
ccage_review.review_model = lambda text, schema=None: json.dumps(answer)
flags, held, notes = ccage_review._review(items, 'the diff')
check('flags', flags, {'evil.rs': 'review: downloads and runs code', 'forgot.rs': 'review: the answer does not have this file'})
check('held', held, {'build.rs': 'runs by itself: cargo and rust-analyzer run build.rs'})
check('notes', notes, {'src/lib.rs': 'adds a()', 'build.rs': 'a build script', 'evil.rs': 'downloads'})
ccage_review.review_model = lambda text, schema=None: 'the model call failed: no network'
flags, held, notes = ccage_review._review(items, 'the diff')
check('an answer that is not JSON flags every file', (sorted(flags), held, notes), (sorted(it.path for it in items), {}, {}))
ccage_review.review_model = lambda text, schema=None: json.dumps(answer)
r = ccage_review.review_judge(items + [item('blob.bin', b'\0', kind='other')], False, 'the diff')
check('review_judge', (sorted(r.flags), sorted(r.held), r.big), (['blob.bin', 'evil.rs', 'forgot.rs'], ['build.rs'], False))

# ---- the list of files, as the user sees it
print('---- the list at exit:')
marks = {'package.json': 'you changed this file too'}
rows = [(it.path, it.old, it.data, False, False, it.kind) for it in items] + [('package.json', b'{}\n', b'{"a": 1}\n', False, False, 'text')]
ccage_cli._diffstat(rows, dict(r.held, **r.flags), marks, dict(r.notes, **{'package.json': 'adds a key'}))
print('---- and without a review:')
ccage_cli._diffstat(rows)

# ---- what --live copied earlier is part of what a reader gets
first, last = item('a.py', b'print(2)\n', old=b'print(1)\n'), item('a.py', b'print(3)\n', old=b'print(2)\n')
S.log = {'a.py': (first, last)}
whole = ccage_cli._whole([item('build.rs', b'fn main() {}\n', auto=False)])
check('_whole', [(it.path, it.old, it.data) for it in whole], [('a.py', b'print(1)\n', b'print(3)\n'), ('build.rs', None, b'fn main() {}\n')])
whole = ccage_cli._whole([item('a.py', b'print(4)\n', old=b'print(3)\n')])
check('_whole, a file that arrived and changed again', [(it.path, it.old, it.data) for it in whole], [('a.py', b'print(1)\n', b'print(4)\n')])

# ---- the branch
before = git('status', '--porcelain')
name = ccage_cli._branch([item('a.py', b'print(3)\n'), item('build.rs', b'fn main() {}\n'), item('gone.txt', None)])
check('the branch name', name, 'ccage/main')
check('the branch is one commit on the current one', git('rev-parse', name + '^'), git('rev-parse', 'HEAD'))
check('the commit has the changes', git('diff', '--name-status', 'HEAD', name), 'M\ta.py\nA\tbuild.rs')
check('the working tree is as it was', git('status', '--porcelain'), before)
check('a second branch gets another name', ccage_cli._branch([item('a.py', b'x\n')]).startswith('ccage/main-'), True)
print('---- the prompt for the branch:')
ccage_cli._instruct('/nowhere', 2, name)
print('---- the prompt for the quarantine:')
ccage_cli._instruct('/tmp/quarantine/x', 2)

print('%d failed%s' % (len(failed), ': ' + ', '.join(failed) if failed else ''))
sys.exit(1 if failed else 0)
