#!/usr/bin/env python3
"""Examples of Dockerfile.ccage: the image build downloads dependencies, the cage installs them.

    python3 dockerfile_examples.py [--list] [example ...]

It makes a scratch project in /tmp/ccage-dockerfile-examples, which gets its own VM
ccage2-ccage-dockerfile-examples. To remove all of it: colima delete --profile ccage2-ccage-dockerfile-examples,
and rm -rf /tmp/ccage-dockerfile-examples. For every example it writes the files of the example into the
project and calls ccage as the command line would:

    ccage --no-review --name dockerfile-examples bash -c '<a check>'

so the real build and the real cage run. Two things differ from a run by hand: the question before the build
is answered with yes, and the question at exit with "delete all". No model is called.

An example is the files of a project and a list of steps. A step is one of
    ('image', script, exit code)        the script runs in a container of the image, without the network
    ('cage', script, exit code)         a ccage launch. Nothing may wait at exit
    ('flagged', script, paths)          a ccage launch. At exit exactly these paths are flagged
The first cage step starts from an empty upper layer, later ones find what the earlier ones left.
Exit code 1 when a step came out differently.
"""
import importlib, os, shutil, subprocess, sys, time

PROJECT = '/tmp/ccage-dockerfile-examples'
NAME = 'dockerfile-examples'
EXAMPLES = {}

# Every line of requirements.txt is a comment, or name==version with sha256 hashes. Without this check the
# file decides what pip download does: a line "--no-binary :all:" or a URL of a source archive makes it run the
# package's build code, with the options below on the command line too. See try6 in devlog/20261230-criticism4.
STRICT = r"RUN ! grep -vE '^(#.*| *([A-Za-z0-9._-]+==[A-Za-z0-9._+!-]+)?( *--hash=sha256:[0-9a-f]{64})*( *\\)?)$' /deps/requirements.txt"

SETUP = '''#!/bin/sh
# Runs in the cage at every launch, before claude. There is no network here: the packages come from /wheels.
set -e
want=$(sha256sum requirements.txt)
[ "$(cat .venv/.ccage-setup 2>/dev/null)" != "$want" ] || exit 0
python3 -m venv .venv
.venv/bin/pip install -q --no-index --find-links /wheels --require-hashes -r requirements.txt
echo "$want" > .venv/.ccage-setup
'''

# ---- The recipe of the README for pip. The files are the README's, word for word.

EXAMPLES['readme-pip'] = ({
    'Dockerfile.ccage': '''FROM node:22
RUN npm install -g @anthropic-ai/claude-code
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv python3-pip
COPY requirements.txt ccage-setup.sh /deps/
%s
RUN pip3 download --only-binary :all: --require-hashes -d /wheels -r /deps/requirements.txt
RUN install -m 755 /deps/ccage-setup.sh /usr/local/bin/ccage-setup
''' % STRICT,
    'Dockerfile.ccage.dockerignore': '''# everything is ignored
*
# except
!requirements.txt
!ccage-setup.sh
''',
    'ccage-setup.sh': SETUP,
    'requirements.txt': 'idna==3.22 --hash=sha256:31a31af1332d71003834bba75d6ace36b5c68932a27e803d745d3fb0e78988e4\n',
    '.gitignore': '.venv/\n',
    '.env': 'SECRET=1\n',
    'src/app.py': 'import idna\nprint(idna.encode("ドメイン.テスト"))\n',
}, [
    ('image', 'ls /wheels/idna-3.22-py3-none-any.whl', 0),      # downloaded
    ('image', 'python3 -c "import idna"', 1),                    # and not installed
    ('image', 'test -e /deps/.env -o -e /deps/src', 1),
    ('cage', '.venv/bin/python src/app.py && claude --version && cp .venv/.ccage-setup .venv/first', 0),
    # the second launch: .venv is still there, and ccage-setup did not install again
    ('cage', '.venv/bin/python src/app.py && cmp .venv/.ccage-setup .venv/first && test .venv/first -nt .venv/.ccage-setup', 0),
    ('cage', '.venv/bin/python -c "import urllib.request; urllib.request.urlopen(\'https://pypi.org\', timeout=5)"', 1),
    ('flagged', 'echo "# a comment" >> requirements.txt; echo hi > notes.txt', {'requirements.txt'}),
    ('flagged', 'echo "!.env" >> Dockerfile.ccage.dockerignore; echo "RUN true" >> Dockerfile.ccage; echo hi > notes.txt',
     {'Dockerfile.ccage', 'Dockerfile.ccage.dockerignore'}),
])


def ccage(*argv):
    """One call of ccage. Returns (exit code, what was seen: built, and flags and paths when it asked at exit, S)."""
    import ccage
    ccage = importlib.reload(ccage)     # a fresh S, as a new process would have
    seen, build, choose = {'built': False}, ccage.build, ccage.choose

    def build2(*a):
        seen['built'] = True
        build(*a)

    def confirm(text):
        sys.stderr.write('ccage: %s? [y/N] y    (the answer of dockerfile_examples.py)\n' % text)
        return True

    def choose2(items, flags, hint=False):
        seen.update(flags=dict(flags), paths={it.path for it in items})
        return choose(items, flags)
    ccage.build, ccage.confirm, ccage.choose, ccage.ask = build2, confirm, choose2, lambda *a: 'r'
    sys.argv = ['ccage', '--no-review', '--name', NAME] + list(argv)
    try:
        rc = ccage.main()
    except SystemExit as e:
        rc = e.code
    return rc, seen, ccage.S


def run(name):
    files, steps = EXAMPLES[name]
    os.makedirs(PROJECT, exist_ok=True)
    os.chdir(PROJECT)
    for n in os.listdir('.'):
        if n != '.git':
            shutil.rmtree(n) if os.path.isdir(n) else os.unlink(n)
    for path, text in files.items():
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'w') as f:
            f.write(text)
    subprocess.run(['git', 'init', '-q'], check=True)
    ccage('--forget')       # an empty upper layer. It says so itself when the VM is not there yet
    wrong, launched, S = [], False, None
    for i, (kind, script, want) in enumerate(steps):
        print('-- %s: %s' % (kind, script), flush=True)
        t, got = time.time(), None
        if kind == 'image' and not launched:
            rc, seen, S = ccage('bash', '-c', 'true')      # the launch that builds
            launched = True
            if rc or not seen['built']:
                wrong.append('the first launch returned %s, built: %s' % (rc, seen['built']))
                break
        if kind == 'image':
            got = subprocess.run(S.docker + ['run', '--rm', '--network', 'none', '--entrypoint', '/bin/sh',
                                             S.name + '-cc:latest', '-c', script], capture_output=True).returncode
        else:
            got, seen, S = ccage('bash', '-c', script)
            launched = True
            if kind == 'flagged':
                got = {p for p in seen.get('flags', {}) if seen['flags'][p].startswith('the next image build')}
            elif 'paths' in seen:
                wrong.append('step %d: these waited at exit: %s' % (i + 1, ' '.join(sorted(seen['paths']))))
        print('   %s in %.1fs' % (got, time.time() - t), flush=True)
        if got != want:
            wrong.append('step %d (%s) gave %s, expected %s' % (i + 1, kind, got, want))
    return wrong


def main():
    names = sys.argv[1:]
    if names[:1] == ['--list']:
        for name, (files, steps) in EXAMPLES.items():
            print('%-20s %d files, %d steps' % (name, len(files), len(steps)))
        return 0
    unknown = [n for n in names if n not in EXAMPLES]
    if unknown:
        print('no such example: %s. See --list' % ' '.join(unknown))
        return 2
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # ccage.py, after the chdir too
    os.environ.setdefault('CCAGE_VM_ARGS', '--cpu 2 --memory 4 --disk 20')
    failed = []
    for name in names or EXAMPLES:
        print('== %s' % name, flush=True)
        wrong = run(name)
        print('❌ FAIL: %s\n' % '; '.join(wrong) if wrong else '✅ PASS\n', flush=True)
        failed += [name] * bool(wrong)
    print('%d examples, %d failed%s' % (len(names or EXAMPLES), len(failed), ': ' + ' '.join(failed) if failed else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
