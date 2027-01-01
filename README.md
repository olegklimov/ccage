# CCage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a container that cannot write to your Mac and
reaches only the hosts you list. It works on a copy-on-write view of your project inside a Colima VM.
A model reviews the changes before they land in your project dir.

If you worry about an AI agent doing weird stuff, or about one of the hundreds of libraries in your project
potentially having malware in it, this is for you.

```
brew install colima docker
pip install git+https://github.com/olegklimov/ccage
export ANTHROPIC_API_KEY=...
cd ~/code/my-project
ccage                    # Claude Code in the cage, changes reviewed at exit
ccage --live             # listed file types arrive from the sandbox to your editor, auto review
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

Claude Code runs in a Docker container inside a Linux VM (Colima), one VM per project. `Dockerfile.ccage`
defines the environment, CCage generates the first version for you from your `Dockerfile`.

- **No access to your Mac from VM.** The VM sees only the project, read-only. Also, no docker socket, no ssh agent,
  minimum caps.
- **Only listed hosts are reachable.** `Dockerfile.ccage.hosts` lists them, typically package indexes. A
  firewall in the VM blocks the rest, for the docker build too, so malware in a dependency cannot call home.
- **Files arrive from the container to your project only after a review.** `Dockerfile.ccage.accept` lists
  the file types that arrive after a clean auto review, which blocks simple attacks. An image on that list
  is looked at by the model too.
  Other file types go to quarantine. Always to quarantine, whatever the list says: files that start with a dot,
  `Dockerfile*`, binary files.
  What git ignores (`node_modules`, caches) stays in the VM, and a change in `.git` is never copied.
- **Your API key stays on the Mac.** The container gets a throwaway token.
- **CCage needs [Restricted Mode](https://code.visualstudio.com/docs/editing/workspaces/workspace-trust) in VS Code** for the project folder.
  An editor might run project files by itself: tasks, build scripts, linter configs, test discovery.
  For other editors, talk to your favorite model about what your editor will automatically run.


## Better than plain Docker

A container alone solves less than it seems:

- The VM behind Docker on a Mac shares your home directory, Colima and Docker Desktop both do by default.
  A process that escapes the container then has your ssh keys and other projects anyway. In CCage every
  project has its own VM, which shares that project and nothing else, read-only.
- If you mount your project dir into the container writable (`-v` in docker, `volumes:` in compose), then
  the container changes go straight into it. Some files run on the Mac by themselves: a task in
  `.vscode/tasks.json` when VS Code opens the folder, `.git/hooks` when you commit.
- A container has internet access, a virus can connect to the mothership, use a strong model to continue the attack.


## Better than a VS Code dev container

A dev container is there so that every developer on a team works with the same tools and libraries. It
is not built to hold anything in:

- The project is a writable mount and the container has the internet => same dangers as plain Docker,
  say hello to a superintelligent virus.
- VS Code forwards your ssh agent and git credentials into the container, so code there can push as you.
  In CCage neither is in the container or in the VM.
- The editor on the Mac trusts its server in the container. Microsoft's own docs warn that a compromised
  remote can run code on the local machine through that connection. CCage has no such channel.


## Usage

By default the changes are reviewed on exit:

```
% ccage
ccage: 2 file types accepted after auto review without quarantine, they are in Dockerfile.ccage.accept
ccage: The container reaches the Claude API via proxy and 4 hosts of Dockerfile.ccage.hosts
 ▐▛███▛█   Claude Code v2.1.358
▝▜██████▀  Fable 5.2 · API Usage Billing
 ▝▝   ▝▝   /workspace/my_project
...

ccage: The container changed 3 files, held outside of your project in ~/Library/ccage/quarantine.noindex/...
ccage: Reviewing 3 text files (2k of diff) with claude-sonnet-5-6...
 src/app.py   | 17 ++++++++++-------  ✅ adds a --shout flag to greet()
 conftest.py  | 4 ++++                ✋ runs by itself: pytest imports conftest.py at test discovery
       adds a helper for tests that makes a temporary directory
 package.json | 2 +-                  ✋ not in Dockerfile.ccage.accept
       adds a test script
ccage: 0 files copied to your project directory
ccage: Edit Dockerfile.ccage.accept if you think the file type is safe to copy to project dir after auto review without quarantine: package.json
ccage: Keep the changes in the [q]uarantine directory, on a git [b]ranch, or [d]elete them?
```

Quarantine means the modified files stay in a directory outside the project, where you can check it yourself or send
an independent agent.

Auto review: ✅ found no problem, ❌ calls it an attack, ✋ the file waits for you because of what it is.

The `--live` flag allows to get files into your tree as they are written, after a review on the fly.
**You can participate in programming**, git-tracked files you edit are sent to the container.
The first file that cannot arrive by itself (✋ or ❌) turns the live mode off, a popup on the Mac tells you.

Try it, CCage explains what it does as you go.


## How strong it actually is?

Claude Code is not intentionally destructive, but it might be randomly destructive from time to time.

SI malware is a small program driven by a superintelligent model, built for hacking and spreading. A model
that dangerous does not fit on your CPU: it runs on the attacker's servers, and the program calls it over
the network. In the cage that call fails, and what is left is ordinary malware with a fixed script. The one
model it can reach is Claude, through the proxy, on your account: not built for attacks.

The cage cannot stop what the malware's model prepared at home: an exploit for the VM's kernel,
or a change written to pass the review.

| How you run CCage             | Random destruction | Generic supply chain malware | Generic SI malware | Malware with knowledge of you |
|-------------------------------|--------------------|------------------------------|--------------------|-------------------------------|
| default, `--live`             | ✅                 | ✅ (1)                       | ✅ (2)             | ❌ (3)                        |
| `--no-review`                 | ✅                 | ⚠️ (4)                       | ⚠️ (4)             | ❌❌                          |
| VS Code trusts project folder | ✅                 | ⚠️⚠️ (5)                     | ⚠️⚠️ (5)           | ❌❌                          |
| programming on host           | ❌                 | ❌❌                         | ❌❌               | ❌❌                          |

1. Malware needs to look for projects and modify their files, and disguise it well, so auto review misses it, and you miss it when looking at git diff.
2. Cannot reach its model, only Claude. A host that takes uploads (pypi.org) might be a slow communication channel, keep the hosts whitelist to a minimum.
3. Can be tuned to pass CCage review, you might still catch it.
4. Malware needs to look for projects and modify their files. Only you review it, do you trust yourself?
5. Malware needs to look for projects and modify their files. Only needs to pass auto review, too fast for you.

Malware that breaks out of the container gets the network of the VM. That is hard: it needs a flaw in the
VM's kernel, so keep Colima current. With the network the project can leave, and the malware reaches its
model: a generic malware becomes SI malware. It can then quickly craft a file that passes the review.

Your disk outside the project is behind a second wall, the hypervisor. Breaking through it is hard even
for an SI agent. But it has the network, so it can test local open ports, hack devices around your home, not fun.


## Complacency

**What you accept, you might run later.** A change that arrives in the project is potentially run by your editor,
your build tools, your test runner and you.
The auto review is not perfect, the author might tune malware code to pass reviews.
Read `git diff` before you run anything on the Mac.

You really don't want any of it to run immediately before you even look at it,
use [Restricted Mode](https://code.visualstudio.com/docs/editing/workspaces/workspace-trust) in VS Code.

BTW, a simple text editor is what you need these days, IDEs are outdated and dangerous.
Simple text editor and no development tools on host => danger level goes way down.

Still want to have a development environment on your Mac?
Want to run the result of your programming on your Mac?
Do not think if you use a container _sometimes_ your security is guaranteed, that's complacency.

You need to look at what you're accepting, quarantine it, ask your favorite agent if not sure.
Be mindful of the blast radius once you have a virus.
It's almost inevitable in the age of AGI you'll get one of these.
Backups, 2FA on a separate device, print passwords on paper instead of storing them in a file on the same device, consider programming and banking on two separate devices.
Reduce software you use on host to a minimum, update what you decided you need to have.
Don't trust this project either, send an agent to check the claims.


## Limitations

- A line of `Dockerfile.ccage.hosts` covers its subdomains: `github.io` is every site there. Read the
  generated list before the build.
- A site on the same CDN address as a listed host is reachable.
- The base image is pulled by the docker daemon, outside the firewall, and is trusted. A build step runs
  as root in the VM with more privileges than the cage, so an escape is easier there.
- A host without a name cannot be listed, `--network` opens the whole internet for one run.
- In the cage, Claude Code's WebFetch and remote MCP servers do not work: the proxy refuses API requests
  that make Anthropic's servers connect out. WebSearch works, a query reaches a search engine.
- The cage reads everything in the project directory: `.env`, what git ignores, the whole history.
- The terminal belongs to the container while it runs. It can print a line that looks like a `ccage:` one.
- The review knows the usual files that tools run by themselves, like `conftest.py` or `build.rs`. The real
  list is longer: every source file of a Rust macro crate, everything a test imports. Only an editor that
  runs nothing avoids the problem.
- A file you and the container both changed never arrives by itself. In the quarantine a `cp` would
  replace your version, the branch lets git merge the two.
- `.claude/` is never accepted from the container. `CLAUDE.md` and `AGENTS.md` are, when `*.md` is on the list:
  they steer the next agent you start on the Mac.
- The look at an image is one model call: it sees the first frame of an animation and a big picture scaled down.
- Two projects with the same directory name would share a VM.
