#!/usr/bin/env python3
"""try4: one model call writes Dockerfile.ccage and the hosts list from a project's Dockerfile, the result builds.

    python3 try4.py NAME PROJECT_DIR

The two generated files stay next to this script as try4-NAME.Dockerfile.ccage and try4-NAME.hosts. When they
are there already, no model call: edit them and run again. The build runs in the scratch VM behind the wall
(wall.sh) with the generated hosts, with the legacy builder, on a context of the files git tracks. Then the
names the wall refused, and `claude --version` in the image under the flags of the cage.
"""
import io, json, os, re, subprocess, sys, tarfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = 'ccage2-ccage-dockerfile-examples'
DOCKER = ['docker', '--context', 'colima-' + PROFILE]
MODEL = 'claude-sonnet-5-6'
PROMPT = '''Below is the Dockerfile of a project, and the files git tracks there. Write two files for ccage, \
a sandbox that runs the coding agent Claude Code in a container to work on this project.

1. Dockerfile.ccage, the image of that container.
- A development image: the last stage has the whole toolchain of the project (compilers, package managers, \
test runners), not a stripped runtime. For a multi-stage production Dockerfile that means building on the \
build stage.
- The project's dependencies are installed or compiled in the image, the way the original does it, so that \
work starts without a download.
- It has bash, git, and Claude Code as `claude` on the PATH: `npm install -g @anthropic-ai/claude-code`, \
which needs Node.js 20 or newer.
- At run time the project directory is mounted over /workspace/{name}, the working directory. Sources that \
a COPY put into the image are not what the agent edits. Keep what a build step produced (a cargo target \
directory, a virtualenv) outside /workspace/{name}, and say where with ENV when the tool needs to know.
- The container runs as root with a single capability, DAC_OVERRIDE, and HOME=/tmp. ENTRYPOINT and CMD are \
not used. No USER.
- The build context is the tracked files listed below. COPY only what a step needs.
- Keep the original's base image and versions where you can. Comments: short, only where the file differs \
from the original in a way a reader would not guess.

2. Dockerfile.ccage.hosts, the hosts the build and the container may reach. Everything else is refused, \
by DNS and a firewall.
- One host name per line, no scheme, no path, no wildcard. A name covers its subdomains.
- Every host a RUN step of your Dockerfile.ccage downloads from, redirects and CDNs included, and the \
package indexes of the project's languages, for adding a dependency later.
- Not the registry of the base image, that pull is outside the wall. Not api.anthropic.com.
- No host that takes uploads from anybody (github.com, S3) unless a step cannot work without it.

Answer with the two files and nothing else:

<dockerfile>
...
</dockerfile>
<hosts>
...
</hosts>

The project's Dockerfile:

<original>
{dockerfile}
</original>

Tracked files{cut}:

<files>
{files}
</files>'''


def generate(name, root, tracked):
    with open(os.path.join(root, 'Dockerfile')) as f:
        original = f.read()
    cut = '' if len(tracked) <= 300 else ', the first 300 of %d' % len(tracked)
    prompt = PROMPT.format(name=name, dockerfile=original, files='\n'.join(tracked[:300]), cut=cut)
    body = {'model': MODEL, 'max_tokens': 8000, 'output_config': {'effort': 'medium'},
            'messages': [{'role': 'user', 'content': prompt}]}
    head = {'content-type': 'application/json', 'anthropic-version': '2026-10-21',
            'x-api-key': os.environ['ANTHROPIC_API_KEY']}
    req = urllib.request.Request('https://api.anthropic.com/v1/messages', json.dumps(body).encode(), head)
    with urllib.request.urlopen(req, timeout=300) as r:
        ans = json.load(r)
    text = ''.join(b.get('text', '') for b in ans['content'] if b.get('type') == 'text')
    print('the model call: %s, %s' % (ans.get('stop_reason'), ans.get('usage')))
    d = re.search(r'<dockerfile>\n(.*?)</dockerfile>', text, re.S)
    h = re.search(r'<hosts>\n(.*?)</hosts>', text, re.S)
    if not d or not h:
        sys.exit('the answer has no two files:\n' + text)
    return d[1], h[1]


def main():
    name, root = sys.argv[1], os.path.abspath(sys.argv[2])
    out_d = os.path.join(HERE, 'try4-%s.Dockerfile.ccage' % name)
    out_h = os.path.join(HERE, 'try4-%s.hosts' % name)
    tracked = subprocess.run(['git', 'ls-files', '-z'], cwd=root, capture_output=True, check=True).stdout.decode().split('\0')[:-1]
    if not os.path.exists(out_d):
        d, h = generate(name, root, tracked)
        with open(out_d, 'w') as f:
            f.write(d)
        with open(out_h, 'w') as f:
            f.write(h)
    with open(out_h) as f:
        hosts = [s.strip() for s in f.read().splitlines() if s.strip() and not s.startswith('#')]
    # A line covers its subdomains, so a bare `com` would be every .com: at least two labels, the last one letters.
    # This is syntax only. co.uk or evil.com pass, the user reading the list is the check.
    bad = [h for h in hosts if not re.fullmatch(r'([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}', h)]
    if bad:
        sys.exit('not host names: %r' % bad)
    print('hosts: ' + ' '.join(hosts))

    with open(os.path.join(HERE, 'wall.sh'), 'rb') as f:
        subprocess.run(['colima', 'ssh', '--profile', PROFILE, '--', 'sudo', 'bash', '-s'] + hosts, stdin=f, check=True)
    ctx, n = io.BytesIO(), 0
    # GNU format: with the default one the tar starts with an extended header, and docker takes stdin for a Dockerfile
    with tarfile.open(fileobj=ctx, mode='w', format=tarfile.GNU_FORMAT) as tar:
        tar.add(out_d, arcname='Dockerfile.ccage')
        for p in tracked:
            f = os.path.join(root, p)
            if os.path.isfile(f) and not os.path.islink(f):
                tar.add(f, arcname=p)
                n += 1
    print('the context: %d files, %dk' % (n, len(ctx.getvalue()) // 1000))
    log = '/tmp/try4-%s.log' % name
    with open(log, 'wb') as f:
        rc = subprocess.run(DOCKER + ['build', '-t', 'try4-' + name, '-f', 'Dockerfile.ccage', '-'], input=ctx.getvalue(),
                            stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, DOCKER_BUILDKIT='0')).returncode
    lines = open(log, errors='replace').read().splitlines()
    print('\n'.join([s for s in lines if s.startswith('Step ')] + ['...'] + lines[-12:]))
    print('the build: %s, the whole log is %s' % ('FAILED' if rc else 'ok', log))

    dns = subprocess.run(['colima', 'ssh', '--profile', PROFILE, '--', 'sudo', 'cat', '/var/log/ccage-dns.log'],
                         capture_output=True, text=True).stdout.splitlines()
    refused, asked = set(), ''
    for s in dns:
        if 'query[' in s:
            asked = s.split()[-3]
        elif 'is REFUSED' in s:
            refused.add(asked)
    print('refused names: %s' % (' '.join(sorted(refused)) or 'none'))
    if not rc:
        probe = 'claude --version && bash --version | head -1 && git --version && echo "home $HOME, in $PWD"'
        subprocess.run(DOCKER + ['run', '--rm', '--user', '0:0', '--cap-drop', 'ALL', '--cap-add', 'DAC_OVERRIDE',
                                 '--security-opt', 'no-new-privileges', '-e', 'HOME=/tmp', '--entrypoint', '/bin/sh',
                                 'try4-' + name, '-c', probe])
    return rc


if __name__ == '__main__':
    sys.exit(main())
