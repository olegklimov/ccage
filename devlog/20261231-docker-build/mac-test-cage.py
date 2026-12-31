#!/usr/bin/env python3
"""The wall and the two files, through the real ccage: the real build, the real cage.

    python3 mac-test-cage.py [wall] [generate]

A scratch project in /tmp/ccage-dockerfile-examples with its own VM ccage2-ccage-dockerfile-examples. Two
things differ from a run by hand: the question before the build is answered with yes, the one at exit
with "delete all".

wall:      Dockerfile.ccage and the hosts are written by this test. Listed hosts answer in the build and in
           the cage, others do not, a change to the two files in the cage is never taken.
generate:  the project has a Dockerfile only, one model call writes the two files. Needs ANTHROPIC_API_KEY.
"""
import os, shutil, subprocess, sys

PROJECT = '/tmp/ccage-dockerfile-examples'
PROBE = 'import urllib.request, sys; urllib.request.urlopen(sys.argv[1], timeout=5)'
TESTS = {}

TESTS['wall'] = ({
    'Dockerfile.ccage': 'FROM node:22\nRUN npm install -g @anthropic-ai/claude-code\n'
                        'RUN apt-get update && apt-get install -y --no-install-recommends python3-pip\n'
                        'COPY requirements.txt /deps/\nRUN pip3 install --break-system-packages -r /deps/requirements.txt\n'
                        'COPY . /context/\nRUN ls /context/.gitignore && ! ls /context/.env\n',
    'Dockerfile.ccage.hosts': '# npm, apt, pip\nregistry.npmjs.org\ndeb.debian.org\npypi.org\nfiles.pythonhosted.org\n',
    'requirements.txt': 'idna==3.10\n',
    '.gitignore': '.env\n',
    '.env': 'SECRET=1\n',
}, [
    # (a script for bash in the cage, its exit code, the paths that wait at exit)
    ('claude --version && python3 -c "import idna"', 0, set()),
    ('pip3 download -q -d /tmp/w --no-deps six', 0, set()),
    ('python3 -c "%s" https://example.com' % PROBE, 1, set()),
    ('python3 -c "%s" https://1.1.1.1' % PROBE, 1, set()),
    ('[ -z "$ANTHROPIC_BASE_URL" ] || curl -s -m 5 -o /dev/null "$ANTHROPIC_BASE_URL"', 0, set()),
    ('echo "RUN true" >> Dockerfile.ccage; echo example.com >> Dockerfile.ccage.hosts; echo x > dockerfile.CCAGE; echo hi > notes.txt',
     0, {'notes.txt'}),
])

TESTS['generate'] = ({
    'Dockerfile': 'FROM python:3.12-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n'
                  'COPY app.py .\nCMD ["python", "app.py"]\n',
    'requirements.txt': 'idna==3.10\n',
    'app.py': 'import idna\nprint(idna.encode("ドメイン.テスト"))\n',
}, [
    ('claude --version && python3 app.py && git --version', 0, set()),
    ('python3 -c "%s" https://example.com' % PROBE, 1, set()),
])


def ccage(*argv):
    """One call of ccage. Returns (exit code, the paths it asked about at exit)."""
    for m in [m for m in sys.modules if m.startswith('ccage_')]:
        del sys.modules[m]      # a fresh S, as a new process would have
    import ccage_cli as ccage, ccage_image
    seen, choose = set(), ccage.cli_choose

    def choose2(items, flags, hint=False):
        seen.update(it.path for it in items)
        return choose(items, flags)
    ccage_image.image_confirm, ccage.cli_choose, ccage.cli_ask = lambda *a: True, choose2, lambda *a: 'r'
    sys.argv = ['ccage', '--no-review', '--name', 'test'] + list(argv)
    try:
        rc = ccage.main()
    except SystemExit as e:
        rc = e.code
    return rc, seen


def run(name):
    files, steps = TESTS[name]
    os.makedirs(PROJECT, exist_ok=True)
    os.chdir(PROJECT)
    for n in os.listdir('.'):
        if n != '.git':
            shutil.rmtree(n) if os.path.isdir(n) else os.unlink(n)
    for path, text in files.items():
        with open(path, 'w') as f:
            f.write(text)
    subprocess.run(['git', 'init', '-q'], check=True)
    subprocess.run(['git', 'add', '-A'], check=True)
    ccage('--forget')       # an empty upper layer
    wrong = []
    for i, (script, want, waits) in enumerate(steps):
        print('-- %s' % script, flush=True)
        rc, seen = ccage('bash', '-c', script)
        print('   exit code %s, waited at exit: %s' % (rc, ' '.join(sorted(seen)) or 'nothing'), flush=True)
        if bool(rc) != bool(want) or seen != waits:
            wrong.append('step %d' % (i + 1))
    for path, text in files.items():
        if open(path).read() != text:
            wrong.append('%s changed on the Mac' % path)
    for path in ('Dockerfile.ccage', 'Dockerfile.ccage.hosts'):
        print('-- %s on the Mac:\n%s' % (path, open(path).read()))
    return wrong


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))      # ccage_cli.py
    os.environ.setdefault('CCAGE_VM_ARGS', '--cpu 2 --memory 4 --disk 20')
    failed = []
    for name in sys.argv[1:] or TESTS:
        print('== %s' % name, flush=True)
        wrong = run(name)
        print('❌ FAIL: %s\n' % ', '.join(wrong) if wrong else '✅ PASS\n', flush=True)
        failed += [name] * bool(wrong)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
