# CCage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a container that cannot write to your Mac and
cannot reach the internet. It works on a copy-on-write view of your project inside a Colima VM. When it
exits, you see what it changed and decide what arrives in the project.

If you worry about an AI agent doing weird stuff, or about one of the hundreds of libraries in your project
potentially having malware in it, this is for you.

```
cd ~/code/my-project
ccage                    # Claude Code in the cage, no permission prompts
ccage --live             # changes arrive from the sandbox to your editor, auto review
ccage bash               # a shell in the same container
ccage help
```


## Dangers

Your project pulls in hundreds of libraries, and every one of them runs code on your Mac: at install, at
import, in the test run. One rogue release among them is enough:

- It steals your passwords: ssh keys, cloud credentials, crypto, your banking and social media passwords if you
  are stupid enough to have those on the same computer. You don't have a phone backup with 2FA on the very same computer, right?
- It sends your code out, your current project and the ones next to it.
- It stays. A good piece of malware hides itself, too.

Claude Code with `--dangerously-skip-permissions` adds an agent that runs any command without asking. It
does not have to be rogue itself: a line hidden in a web page, an issue or the README of a dependency can
talk it into the same things.


## What CCage does

It uses Colima, which is a Linux virtual machine that in turn runs Docker. That allows to set up a strong
defense and still use a Dockerfile to define a suitable environment.

- **The container cannot write to the Mac.** CCage pulls changes over ssh, checks the bytes on the Mac,
  and only then writes into the project. One VM per project is enforced. The VM only gets the project
  directory read-only.
- **No network.** The container has no DNS and reaches one port: a proxy inside CCage on the Mac, which
  forwards to `api.anthropic.com` and nowhere else. Not the internet, not the VM, not `127.0.0.1` of the
  Mac. `--network` opens the internet for one run. This wall is firewall rules inside the VM that runs
  the container.
- **Dependencies run in the cage first.** The image build downloads them and runs none. Their install
  scripts and build scripts run in the cage, without the network.
- **ANTHROPIC_API_KEY stays on the Mac.** A proxy enforces a random token instead of the real key.
- **What git ignores leaves container.** Dangerous things like `node_modules`, caches live in the container and
  stay there for the next run. The Mac gets only what `git status` would show.
- **`.git` is read-only** in the container, and nothing with `.git` in its path is ever taken from it.
  You review and commit changes on Mac.
- **The container has almost no privileges.** One Linux capability (`DAC_OVERRIDE`), `no-new-privileges`,
  no docker socket. The VM has no ssh agent, so your keys cannot be used from it.


## Better than plain Docker

A container alone solves less than it seems:

- The VM behind Docker on a Mac shares your home directory, Colima and Docker Desktop both do by default.
  A process that escapes the container then has your ssh keys and other projects anyway. In CCage every
  project has its own VM, which shares that project and nothing else, read-only. An escape still finds
  the network in that VM, so this one project can leak. Your keys and other projects are not there to take.
- `docker run -v $PWD:/work` is a writable mount. The container writes straight into the project,
  `.git/hooks` and `node_modules` included, and nobody looks before the Mac runs it. In CCage the changes
  wait on the VM disk, and you see them before they arrive.
- A container has the internet, and the agent needs the API key inside it, so both the code and the key
  can leave. In CCage the container reaches one proxy on the Mac, and the key stays there.


## Better than a VS Code dev container

A dev container is there so that every developer on a team works with the same tools and libraries. It
is not built to hold anything in:

- The project is a writable mount. A change is on the Mac the moment it is written. In CCage it waits
  on the VM disk until you answer.
- VS Code forwards your ssh agent and git credentials into the container, so code there can push as you.
  In CCage neither is in the container or in the VM.
- The container has the internet. In CCage it reaches one proxy.
- The editor on the Mac trusts its server in the container. Microsoft's own docs warn that a compromised
  remote can run code on the local machine through that connection. CCage has no such channel: files
  come out over ssh and are checked on the Mac.


## Usage

By default the changes are reviewed on exit:

```
% ccage
 ▐▛███▛█   Claude Code v2.1.358
▝▜██████▀  Fable 5.2 · API Usage Billing
 ▝▝   ▝▝   ~/my_project
...

ccage: 1 file from the container, received into the quarantine ~/Library/ccage/quarantine.noindex/...
 horrible_script.sh | 17 ++++++++++-------
ccage: reviewing 1 text file (2k of diff) with claude-sonnet-5-6...
ccage: review: clean
ccage: nothing flagged: [a]ccept, [d]elete, [q]uarantine?
```

- Text and images can arrive. Everything else (binaries, archives) is flagged and you are asked.
- Never taken: symlinks, special files, files above 20M, names that are not UTF-8.
- One model call reads the diff and flags what looks like an attack: commands that download and run code,
  hooks, editor tasks, secrets being read, text that talks to the reviewer. Then you choose: nothing
  arrives without your answer.
- `--no-review` takes the model call away, and so does a missing `ANTHROPIC_API_KEY`. The question stays.
- `--accept` takes the question away: what a clean review passed arrives. Then a model is the only reader.
- Quarantined files stay outside the project. CCage prints a prompt to paste into an independent agent on
  the Mac, which reviews them and prints the `cp` commands.
- A file you changed on the Mac during the run keeps your version. The container's version can go to a
  branch `ccage/<name>`.


## Live mode

```
ccage --live                 # each batch arrives after a clean review
```

Normally the project on the Mac does not change until the container exits. With `--live` the two sides stay
in step while Claude Code works, so you can watch in your editor and edit along.

- Container to Mac: about once a second, the text and images the container changed arrive in the project,
  after the same checks as at exit and without a question.
- Mac to container: your edits of files that git tracks go into the container.
- It turns itself off when a file needs your decision: one that is not text and not an image, or a batch
  the review flagged. The container goes on, its changes wait for the exit, and you are asked there.
- A file changed on both sides keeps the Mac's version until the exit.
- Only one container per project can be live.

In live mode a model is the only reader, and you are not asked. With `--no-review` nobody reads: a change
is in your project the moment it is written, where your editor and build tools can run it.


## Install

```
brew install colima docker
git clone https://github.com/olegklimov/ccage ~/ccage
alias ccage='python3 ~/ccage/ccage.py'        # into ~/.zshrc
```

Python 3.9 or newer, standard library only.


## Your project

1. It is a git repository, and you run `ccage` in its root.
2. A `Dockerfile.ccage` in the root, with Claude Code and bash in the image. The project's own `Dockerfile`
   is left alone. The smallest one:

   ```dockerfile
   FROM node:22
   RUN npm install -g @anthropic-ai/claude-code
   ```

   Next to it `Dockerfile.ccage.dockerignore`, the list of files the build may see. The smallest one is
   a single line with `*`: no file of the project.

   The first launch starts the VM, shows the files the build receives and the Dockerfile, asks, and
   runs the build. The same happens after one of these files changed.
3. `Dockerfile.ccage` downloads dependencies and runs none of them. The build has the network, so a
   `pip install` or `cargo build` there gives every dependency the network. The install happens in
   the cage, from what was downloaded, into `.venv` in the project. See "Dependencies" below.
4. A credential in the environment: `ANTHROPIC_API_KEY`, or `CLAUDE_CODE_OAUTH_TOKEN` for a subscription
   (`claude setup-token` prints one). The review needs the API key: with the token alone there is no
   model call, you choose at exit, and `--live` wants `--no-review` said.


## Dependencies

The recipe for pip. `dockerfile_examples.py` runs it: nothing is installed in the image, the cage
installs without the network, the second launch finds `.venv` and installs nothing.

`Dockerfile.ccage`:

```dockerfile
FROM node:22
RUN npm install -g @anthropic-ai/claude-code
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv python3-pip
COPY requirements.txt ccage-setup.sh /deps/
RUN ! grep -vE '^(#.*| *([A-Za-z0-9._-]+==[A-Za-z0-9._+!-]+)?( *--hash=sha256:[0-9a-f]{64})*( *\\)?)$' /deps/requirements.txt
RUN pip3 download --only-binary :all: --require-hashes -d /wheels -r /deps/requirements.txt
RUN install -m 755 /deps/ccage-setup.sh /usr/local/bin/ccage-setup
```

`Dockerfile.ccage.dockerignore`:

```
# everything is ignored
*
# except
!requirements.txt
!ccage-setup.sh
```

`ccage-setup.sh`. CCage runs `/usr/local/bin/ccage-setup` of the image in the cage at every launch,
before `claude`:

```sh
#!/bin/sh
# Runs in the cage at every launch, before claude. There is no network here: the packages come from /wheels.
set -e
want=$(sha256sum requirements.txt)
[ "$(cat .venv/.ccage-setup 2>/dev/null)" != "$want" ] || exit 0
python3 -m venv .venv
.venv/bin/pip install -q --no-index --find-links /wheels --require-hashes -r requirements.txt
echo "$want" > .venv/.ccage-setup
```

And `.venv/` in `.gitignore`, so that it stays in the VM.

- `pip download --only-binary :all:` saves wheels and unpacks nothing. `pip install` in the build runs
  code: a source package runs its `setup.py`, and a wheel can carry a `.pth` file that runs at the next
  start of Python.
- The `grep` line is part of the recipe. It lets through comments and `name==version --hash=sha256:...`.
  Without it `requirements.txt` decides what pip does: a line `--no-binary :all:` in it, or a URL of a
  source archive, makes `pip download` run that package's build code, whatever the command line says.
- `requirements.txt` has hashes and every dependency of a dependency. `pip-compile --generate-hashes`
  writes such a file.
- A package without a wheel makes the download fail. Put it into a file of its own, fetch its archive
  with `ADD <url> /wheels/`, and download the wheels of its build tools (`setuptools`) the same way as
  the rest. The cage builds it at `pip install`, which checks the hash. Tried by hand, not in
  `dockerfile_examples.py`.
- The whitelist takes `*` on the first line, then `!` and a plain path per line: a file, or a directory.
  No wildcards.
- The build runs without BuildKit: no `RUN --mount`, no heredocs, no `# syntax=`.
- cargo: `cargo fetch --locked` in the build, `cargo build --offline` in the cage. Not tested.
- npm: `npm ci --ignore-scripts` in the build with the npm cache at a fixed path, `npm ci --offline` in
  the cage. Not tested.


## How strong it actually is?

Claude Code is not intentionally destructive, but it might be randomly destructive from time to time.

SI malware is malware driven by a superintelligent agent, built for hacking and spreading. It needs its
model, and the cage has no network to reach it: a model dangerous enough does not run on a local CPU. The
one model it can reach is Claude, through the proxy, on your account. The cage does not stop what the
malware's model prepared at home: an exploit for the VM's kernel, or a change written to pass the review.

The table holds for a `Dockerfile.ccage` that runs no dependency code. One `pip install` or `cargo build`
in it gives that dependency the network.

| How you run CCage | Random destruction | Generic supply chain malware            | Generic SI malware                     | Malware with knowledge of you      |
|-------------------|--------------------|-----------------------------------------|----------------------------------------|------------------------------------|
| default           | ✅                  | ✅ the review catches it, you look       | ✅ cannot reach its model, only Claude  | ❌ only you can stop it             |
| `--accept`        | ✅                  | ⚠️ the review catches only the obvious  | ⚠️ the same                            | ❌❌ can be tuned to pass the review |
| `--live`          | ✅                  | ⚠️ the review catches only the obvious  | ⚠️ the same                            | ❌❌                                 |
| `--network`       | ✅                  | ⚠️ sends your project out               | ⚠️ the same                            | ❌❌                                 |
| `--no-review`     | ✅                  | ❌❌ no check, files can run on arrival   | ❌❌                                     | ❌❌                                 |

Malware that breaks out of the container gets the network of the VM. That is hard: it needs a flaw in the
VM's kernel, so keep Colima current. With the network the project can leave, and the malware reaches its
model: generic malware becomes SI malware. It can then quickly craft a file that passes the review.

Your disk outside the project is behind a second wall, the hypervisor. Breaking through it is hard even
for an SI agent.


## 🚨 Limitations

**What you accept, you run.** A change that arrives in the project is run by your editor, your build tools,
your test runner and you. The review is one model call: it catches plain attacks, not a well disguised one.
Read the diff, or quarantine and let an independent agent read it.

Also:

- The image build runs as root in the VM, with the network. The base image, system packages and Claude
  Code are installed there and are trusted. It receives the files `Dockerfile.ccage.dockerignore` lists.
- CCage cannot tell a download from an install in `Dockerfile.ccage`. It shows the file before the
  build, and you read it.
- A changed lockfile is a request to the network at the next build. CCage flags it at exit, in every mode.
- The proxy refuses API requests that make Anthropic's servers connect out: `mcp_servers`, images and
  documents given by URL or file id, and every tool type that is not on its short list (`web_fetch` is not).
  Content block types are not on a list, a new one that fetches would pass. Web search passes: a query
  reaches a search engine.
- In the cage, Claude Code's WebFetch and remote MCP servers do not work. WebSearch does.
- The cage reads everything in the project directory: `.env`, what git ignores, the whole history. That is
  what leaves with `--network` or an escape.
- The terminal belongs to the container while it runs. It can print a line that looks like a `ccage:` one.
- `CLAUDE.md` and `.claude/` arrive like any other text, and steer every agent that runs in the project later.
- Containers of one project can talk to each other.
- A Claude Code session does not survive the container, its home is `/tmp`.
- Two projects with the same directory name would share a VM, so the second one is refused.
