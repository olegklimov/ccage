# CCage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a container that cannot write to your Mac and
reaches only the hosts you list. It works on a copy-on-write view of your project inside a Colima VM. When it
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
- **A whitelist of hosts.** The container reaches the hosts in `Dockerfile.ccage.hosts`, typically the
  package indexes, and the Claude API. Not the rest of the internet, not the VM, not `127.0.0.1` of the
  Mac. This wall is a DNS server and a firewall inside the VM, so every program is behind it without
  proxy settings. `--network` opens the internet for one run.
- **The image build is behind the same wall.** A dependency that turns out to be malware runs its install
  script there or in the cage, and in both places it cannot call home.
- **ANTHROPIC_API_KEY stays on the Mac.** The Claude API is reached through a proxy inside CCage on the
  Mac, which takes a random token instead of the real key.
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
  can leave. In CCage the container reaches the hosts you listed, and the key stays on the Mac.


## Better than a VS Code dev container

A dev container is there so that every developer on a team works with the same tools and libraries. It
is not built to hold anything in:

- The project is a writable mount. A change is on the Mac the moment it is written. In CCage it waits
  on the VM disk until you answer.
- VS Code forwards your ssh agent and git credentials into the container, so code there can push as you.
  In CCage neither is in the container or in the VM.
- The container has the internet. In CCage it reaches the hosts you listed.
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

ccage: The container changed 1 file. They are in the quarantine ~/Library/ccage/quarantine.noindex/..., outside of your project, until you decide:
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
pip install git+https://github.com/olegklimov/ccage
```

That puts `ccage` into `bin/` of your Python. Python 3.9 or newer, standard library only.
To work on ccage itself: clone it and `pip install -e .`, the command then runs the clone.


## Your project

1. It is a git repository, and you run `ccage` in its root.
2. Two files in the root configure the cage. You write neither by hand: at the first launch one model
   call writes both from the project's own `Dockerfile`, which is left alone.

   ```
   Dockerfile.ccage          the image: your toolchain and dependencies, plus Claude Code and bash
   Dockerfile.ccage.hosts    the hosts the build and the container may reach, one per line
   ```

   `Dockerfile.ccage` is an ordinary Dockerfile, `COPY` and `pip install` included. The build receives the
   files git tracks. CCage shows both files, asks, and builds. It builds again when `Dockerfile.ccage`
   changes. Without an API key or without a `Dockerfile`, CCage prints a prompt for an agent on the Mac
   that writes the two files.
3. You edit these two files on the Mac. A change to them made in the container never arrives. At exit
   CCage prints the hosts the container tried to reach and could not, the ones you trust go into `Dockerfile.ccage.hosts`.
4. A credential in the environment: `ANTHROPIC_API_KEY`, or `CLAUDE_CODE_OAUTH_TOKEN` for a subscription
   (`claude setup-token` prints one). The review needs the API key: with the token alone there is no
   model call, you choose at exit, and `--live` wants `--no-review` said.


## How strong it actually is?

Claude Code is not intentionally destructive, but it might be randomly destructive from time to time.

SI malware is malware driven by a superintelligent agent, built for hacking and spreading. It needs its
model, and the wall does not let it through: a model dangerous enough does not run on a local CPU. The
one model it can reach is Claude, through the proxy, on your account. The cage does not stop what the
malware's model prepared at home: an exploit for the VM's kernel, or a change written to pass the review.

The table holds for a hosts list of package indexes. A listed host that takes uploads from anybody
(GitHub, S3, a paste site) is a way out for your code and a way in for instructions.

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

- A line of `Dockerfile.ccage.hosts` covers its subdomains: `github.io` is every site there. Read the
  generated list before the build. It is written from a `Dockerfile` that an earlier cage could have changed.
- A site on the same CDN address as a listed host is reachable, by address with its own name in the request.
- The base image is pulled by the docker daemon, outside the wall, and is trusted.
- A build step runs as root in the VM with more privileges than the cage, so an escape is easier there.
- The refused list at exit has names only. A connect to a bare address is refused silently.
- A host reachable only by its address cannot be listed. `--network` is there for one run.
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
