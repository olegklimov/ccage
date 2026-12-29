# CCage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a container that cannot write to your Mac and
cannot reach the internet. It works on a copy-on-write view of your project inside a Colima VM. When it
exits, you see what it changed and decide what arrives in the project.

If you worry about an AI agent doing weird stuff, or about one of the hundreds of libraries in your project
leaking your code, this is for you.

```
cd ~/code/my-project
ccage                    # Claude Code in the cage, no permission prompts
ccage --review           # the same, a model reviews the changes at exit
ccage bash               # a shell in the same container
ccage help
```


## What the cage is

- **One VM per project.** The VM shares the project directory with the Mac, read-only, and nothing else.
  Every launch reads the VM's mount table and refuses to start when it shares more.
- **The container cannot write to the Mac.** Its changes go to a layer on the VM disk. ccage pulls them
  over ssh, checks the bytes on the Mac, and only then writes into the project.
- **No network.** The container has no DNS and reaches one port: a proxy inside ccage on the Mac, which
  forwards to `api.anthropic.com` and nowhere else. Not the internet, not the VM, not `127.0.0.1` of the
  Mac. `--network` opens the internet for one run.
- **The API key stays on the Mac.** The container gets a random token that only the proxy accepts. The
  proxy puts the real key in, so a request cannot go out under somebody else's key either.
- **What git ignores never arrives.** `node_modules`, `.venv`, caches and build output live in the VM and
  stay there for the next run. The Mac gets only what `git status` would show.
- **`.git` is read-only** in the container, and nothing with `.git` in its path is ever taken from it.
- **A small container.** One capability (`DAC_OVERRIDE`), `no-new-privileges`, no docker socket, no ssh
  agent in the VM.


## At exit

```
ccage: 1 file from the container, received into the quarantine ~/Library/ccage/quarantine.noindex/...
 horrible_script.sh | 17 ++++++++++-------
ccage: reviewing 1 text file (2k of diff) with claude-sonnet-5-6...
ccage: review: clean
ccage: nothing flagged: [a]ccept, [d]elete, [q]uarantine?
```

- Text and images can arrive. Everything else (binaries, archives) is flagged and you are asked.
- Never taken: symlinks, special files, files above 20M, names that are not UTF-8.
- With `--review`, one model call reads the diff and flags what looks like an attack: commands that
  download and run code, hooks, editor tasks, secrets being read, text that talks to the reviewer.
- Quarantined files stay outside the project. ccage prints a prompt to paste into an independent agent on
  the Mac, which reviews them and prints the `cp` commands.
- A file you changed on the Mac during the run keeps your version. The container's version can go to a
  branch `ccage/<name>`.


## Flags

| | |
|---|---|
| (none) | at exit: text and images arrive, the rest is flagged |
| `--review` | at exit: a model reviews the text, then you choose |
| `--review-and-accept` | the same, and what a clean review passed arrives without a question |
| `--live` | text and images arrive as they happen, your edits of tracked files go in |
| `--network` | the container has the whole internet |
| `--name NAME` | a second container on the same project, with its own layer |
| `--forget` | throw away the layer of NAME: dependencies, caches, changes that did not arrive |

Environment: `CCAGE_VM_ARGS` (default `--cpu 4 --memory 12 --disk 100`), `CCAGE_DOCKER_ARGS`, `CCAGE_DEBUG=1`.


## Install

```
brew install colima docker
git clone https://github.com/olegklimov/ccage ~/ccage
alias ccage='python3 ~/ccage/ccage.py'        # into ~/.zshrc
```

Python 3.9 or newer, standard library only.


## Your project

1. It is a git repository, and you run `ccage` in its root.
2. A `Dockerfile` in the root, with Claude Code and bash in the image. The smallest one:

   ```dockerfile
   FROM node:22
   RUN npm install -g @anthropic-ai/claude-code
   ```

   Dependencies belong here too: the cage has no network for `pip install` or `npm install`. The first
   launch starts the VM and prints the `docker build` command. Read the Dockerfile, then run it.
3. A credential in the environment: `ANTHROPIC_API_KEY`, or `CLAUDE_CODE_OAUTH_TOKEN` for a subscription
   (`claude setup-token` prints one). `--review` needs the API key.


## 🚨 Not addressed

**What you accept, you run.** A change that arrives in the project is run by your editor, your build tools,
your test runner and you. `--review` is one model call: it catches plain attacks, not a well disguised one.
Read the diff, or quarantine and let an independent agent read it.

Also:

- With `--network`, the container can send the project anywhere. The API key is still not in it.
- Through the proxy, the container can spend on your account for as long as the run lasts.
- The proxy refuses API requests that make Anthropic's servers connect out (`mcp_servers`, the `web_fetch`
  tool). It is a list of known ones, a new one would pass. Web search passes: a query reaches a search engine.
- In the cage, Claude Code's WebFetch and remote MCP servers do not work. WebSearch does.
- A container escape lands in the VM, which has the network and reaches `127.0.0.1` of the Mac. Kernel
  flaws are not addressed, keep Colima current.
- The image build is not in the cage: it runs as root in the VM, with the network.
- The terminal belongs to the container while it runs. It can print a line that looks like a `ccage:` one.
- `CLAUDE.md` and `.claude/` arrive like any other text, and steer every agent that runs in the project later.
- Containers of one project can talk to each other.
- A Claude Code session does not survive the container, its home is `/tmp`.
- Two projects with the same directory name would share a VM, so the second one is refused.
- `CLAUDE_CODE_OAUTH_TOKEN` is not tested with the proxy yet.

To throw a cage away: `colima delete --profile ccage2-<name>`. The next launch makes it again.
