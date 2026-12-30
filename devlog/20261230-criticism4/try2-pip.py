#!/usr/bin/env python3
"""try2 and try4: pip downloads in the build and installs in the cage.

    python3 try2-pip.py

Everything runs in containers of the VM ccage2-ccage. Nothing of it is a ccage launch: the cage is played by
docker run with the flags ccage uses and --network none, on a directory in the container's own layer.

1. lock: a container with the network makes requirements.txt with hashes: requests and what it needs, all
   wheels (try2). docopt 0.6.2 has no wheel on PyPI, its archive is fetched by URL and hashed into
   requirements-source.txt (try4).
2. build: Dockerfile.ccage below, the context is a tar on stdin with three files.
3. the image: no dependency is installed in it.
4. the cage: ccage-setup installs from /wheels, twice, with the time of each run.
5. a Dockerfile that asks pip download --only-binary :all: for docopt: the build must fail.
"""
import io, subprocess, sys, tarfile, time

D = ['docker', '--context', 'colima-ccage2-ccage']
BASE = 'python:3.12-slim'
SDIST = 'https://files.pythonhosted.org/packages/source/d/docopt/docopt-0.6.2.tar.gz'
CAGE = ['--network', 'none', '--user', '0:0', '--cap-drop', 'ALL', '--cap-add', 'DAC_OVERRIDE',
        '--security-opt', 'no-new-privileges', '-e', 'HOME=/tmp', '-w', '/workspace/proj']

DOCKERFILE = '''FROM %s
COPY requirements.txt requirements-source.txt /deps/
RUN pip download --only-binary :all: --require-hashes -d /wheels -r /deps/requirements.txt
''' % BASE
# what a package without a wheel needs: its archive, and the wheels of its build tools
SOURCE = '''RUN pip download --only-binary :all: -d /wheels setuptools==75.6.0
ADD %s /wheels/
''' % SDIST
SETUP = '''COPY ccage-setup.sh /usr/local/bin/ccage-setup
RUN chmod +x /usr/local/bin/ccage-setup
'''
CCAGE_SETUP = '''#!/bin/sh
# Runs in the cage at every launch. There is no network there, the packages come from /wheels.
set -e
want=$(cat requirements.txt requirements-source.txt | sha256sum | cut -d' ' -f1)
[ "$(cat .venv/.ccage-setup 2>/dev/null)" != "$want" ] || exit 0
python -m venv .venv
.venv/bin/pip install -q --no-index --find-links /wheels --require-hashes -r requirements.txt -r requirements-source.txt
echo "$want" > .venv/.ccage-setup
'''


def sh(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, **kw)
    return p.returncode, (p.stdout + p.stderr).decode(errors='replace')


def build(tag, files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w') as tar:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(text.encode()), 0o644
            tar.addfile(info, io.BytesIO(text.encode()))
    return sh(D + ['build', '--network', 'ccage-open', '-f', 'Dockerfile.ccage', '-t', tag, '-'], input=out.getvalue(),
              env={'DOCKER_BUILDKIT': '0', 'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin'})


def main():
    sh(D + ['network', 'create', 'ccage-open'])
    print('== 1. lock')
    rc, out = sh(D + ['run', '--rm', '--network', 'ccage-open', BASE, 'sh', '-c', '''
pip download -q --only-binary :all: -d /w requests==2.32.3 >/dev/null 2>&1 || exit 1
cd /w && sha256sum *
python -c "import urllib.request, hashlib; print(hashlib.sha256(urllib.request.urlopen('%s').read()).hexdigest(), ' docopt-0.6.2.tar.gz')"
''' % SDIST])
    if rc:
        print(out)
        return 1
    # two files: pip download --only-binary :all: fails on a file that names a package without a wheel
    req = src = ''
    for line in out.splitlines():
        digest, _, name = line.partition(' ')
        if len(digest) != 64:       # what docker says while it pulls the image
            continue
        pin = '%s==%s --hash=sha256:%s\n' % (*name.strip().replace('.tar.gz', '').split('-')[:2], digest)
        req, src = req + pin * name.endswith('.whl'), src + pin * name.endswith('.tar.gz')
    print('requirements.txt\n%s\nrequirements-source.txt\n%s' % (req, src))
    files = {'requirements.txt': req, 'requirements-source.txt': src}

    print('== 2. build')
    t = time.time()
    rc, out = build('ccage-try2', dict(files, **{'Dockerfile.ccage': DOCKERFILE + SOURCE + SETUP, 'ccage-setup.sh': CCAGE_SETUP}))
    print('\n'.join(l for l in out.splitlines() if l.startswith('Step') or 'rror' in l or 'Success' in l))
    print('%.0fs' % (time.time() - t))
    if rc:
        print(out)
        return 1

    print('== 3. the image')
    print(sh(D + ['run', '--rm'] + CAGE + ['ccage-try2', 'sh', '-c', '''
ls /wheels
python -c "import requests" 2>&1 | tail -1
pip list 2>/dev/null'''])[1])

    print('== 4. the cage')
    print(sh(D + ['run', '--rm'] + CAGE + ['ccage-try2', 'sh', '-c', '''
cp /deps/*.txt .
for n in first second; do
    a=$(date +%s%N); ccage-setup; echo "$n ccage-setup: exit $?, $(( ($(date +%s%N) - a) / 1000000 )) ms"
done
.venv/bin/python -c "import requests, docopt; print('requests', requests.__version__, 'docopt', docopt.__version__)"
.venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://example.com', timeout=5)" 2>&1 | tail -1
du -sh .venv | cut -f1'''])[1])

    print('== 5. pip download --only-binary :all: for a package without a wheel')
    rc, out = build('ccage-try2-nowheel', dict(files, **{'Dockerfile.ccage': DOCKERFILE.replace('requirements.txt\n', 'requirements-source.txt\n')}))
    print('the build returned %d' % rc)
    print('\n'.join(l for l in out.splitlines() if 'ERROR' in l))
    sh(D + ['rmi', '-f', 'ccage-try2', 'ccage-try2-nowheel'])


if __name__ == '__main__':
    sys.exit(main())
