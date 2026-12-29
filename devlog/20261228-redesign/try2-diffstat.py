#!/usr/bin/env python3
"""Tries arrive() and diffstat() of ccage.py without a VM: try2-diffstat.py
Makes a scratch project in a temporary directory, lets fake container changes arrive, prints the list.
Touches nothing outside that temporary directory."""
import os, sys, tempfile, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import ccage
S = ccage.S


def item(path, data, exe=False):
    it = types.SimpleNamespace(path=path, data=data, exe=exe, old=None, oldexe=False)
    dst = os.path.join(S.root, path)
    if os.path.isfile(dst):
        it.old = open(dst, 'rb').read()
        it.oldexe = os.access(dst, os.X_OK)
    it.kind = ccage.kind_of(path, data)
    return it


with tempfile.TemporaryDirectory() as tmp:
    S.root, S.state = os.path.join(tmp, 'project'), os.path.join(tmp, 'state')
    os.makedirs(os.path.join(S.root, 'src'))
    os.makedirs(S.state)
    for name, text in (('src/app.py', 'a\nb\nc\n'), ('gone.txt', 'one\ntwo\n'), ('run.sh', 'echo\n'),
                       ('big.txt', 'x\n' * 300), ('old.png', '\x89PNG\r\n\x1a\n123')):
        with open(os.path.join(S.root, name), 'w', newline='') as f:
            f.write(text)
    # a first batch, as --live would bring it
    assert ccage.arrive([item('src/app.py', b'a\nB\nc\nd\n'), item('twice.txt', b'1\n')]) == []
    # a second batch, as the exit would
    batch = [item('hello.world', b''), item('src/app.py', b'a\nB\nc\nd\ne\n'), item('twice.txt', b'1\n2\n'),
             item('gone.txt', None), item('old.png', None), item('run.sh', b'echo\n', exe=True),
             item('big.txt', b'y\n' * 20), item('pic.png', b'\x89PNG\r\n\x1a\n' + b'\0' * 100),
             item('evil\x1b[31m\nname.txt', b'hi\n'), item('deep/' + 'd' * 70 + '/f.txt', b'no newline')]
    assert ccage.arrive(batch) == []
    assert not os.path.exists(os.path.join(S.root, 'gone.txt')) and not os.path.exists(os.path.join(S.root, 'old.png'))
    assert os.path.exists(os.path.join(S.root, 'hello.world'))
    ccage.diffstat(ccage.logged())
    ccage.diffstat(ccage.logged(skip={'big.txt'}), {'run.sh': 'review: a reason', 'gone.txt': 'review: another'})
    ccage.say('%d files arrived from the container' % S.arrived)
    assert S.arrived == 12 and len(S.log) == 10
