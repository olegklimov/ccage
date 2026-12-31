# CCage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a container that cannot write to your Mac and
reaches only the hosts you list. It works on a copy-on-write view of your project inside a Colima VM. When it
exits, you see what it changed and decide what arrives in the project.

If you worry about an AI agent doing weird stuff, or about one of the hundreds of libraries in your project
potentially having malware in it, this is for you.

```
brew install colima docker
pip install git+https://github.com/olegklimov/ccage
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

Claude Code runs in a Docker container inside a Linux VM (Colima), one VM per project. A Dockerfile still
defines the environment.

- **No access to your Mac from VM.** The VM sees only the project read-only. The container works
  on its own copy, and at exit CCage shows what changed and you decide what arrives.
- **The container has almost no privileges.** No docker socket, no ssh agent, one Linux capability.
- **Only listed hosts are reachable.** `Dockerfile.ccage.hosts` lists them, typically package indexes. A
  firewall in the VM blocks the rest, for the image build too, so malware in a dependency cannot call home.
- **Files arrive from container to your project via review** An automated review blocks simple attacks,
  and completely ignores changes in `.git`, `node_modules`, caches, etc.
- **Your API key stays on the Mac.** The container gets a throwaway token.


## Better than plain Docker

A container alone solves less than it seems:

- The VM behind Docker on a Mac shares your home directory, Colima and Docker Desktop both do by default.
  A process that escapes the container then has your ssh keys and other projects anyway. In CCage every
  project has its own VM, which shares that project and nothing else, read-only.
  You really don't want your home directory to be mounted if the virus manages to escape from container to the VM.
- If you mount your project dir into the container writable (`-v` in docker, `volumes:` in compose), then
   the container changes go straight into it. Some files run on the Mac by themselves: a task in
   `.vscode/tasks.json` when VS Code opens the folder, `.git/hooks` when you commit.
- A container has internet access, a virus can connect to the mothership, use a strong model to continue the attack.


## Better than a VS Code dev container

A dev container is there so that every developer on a team works with the same tools and libraries. It
is not built to hold anything in:

- The project is a writable mount. A change is on the Mac the moment it is written => same dangers.
- VS Code forwards your ssh agent and git credentials into the container, so code there can push as you.
  In CCage neither is in the container or in the VM.
- The container has the internet => same dangers, say hello to a superintelligent virus.
- The editor on the Mac trusts its server in the container. Microsoft's own docs warn that a compromised
  remote can run code on the local machine through that connection. CCage has no such channel.


## Usage

By default the changes are reviewed on exit:

```
% ccage
ccage: the container reaches the Claude API via proxy and 4 hosts of Dockerfile.ccage.hosts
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
- One model call reads the diff and searches for anything that looks like an attack: commands that download and run code,
  hooks, editor tasks, secrets being read, text that talks to the reviewer, then you choose what to do.
- Quarantined files stay outside the project. CCage prints a prompt to paste into an independent agent on
  the Mac, which reviews them.
- `--accept` removes question on exit.
- `--live` accepts changes as they happen, after review on the fly. You can change files in your editor, they
  get transported to the container. Once anything suspicous found, live turns off and a question will appear
  on container exit.


## How strong it actually is?

Claude Code is not intentionally destructive, but it might be randomly destructive from time to time.

SI malware is malware driven by a superintelligent agent, built for hacking and spreading. It needs its
model, and the restricted network does not let it through. That helps a lot because a model dangerous enough
does not run on a local CPU. The one model it can reach is Claude, through the proxy, only on your account.

The cage cannot stop what the malware's model prepared at home: an exploit for the VM's kernel,
or a change written to pass the review.

| How you run CCage   | Random destruction | Generic supply chain malware            | Generic SI malware                     | Malware with knowledge of you      |
|---------------------|--------------------|-----------------------------------------|----------------------------------------|------------------------------------|
| default             | ✅                  | ✅ the review catches it, you look       | ✅ cannot reach its model, only Claude  | ❌ only you can stop it             |
| `--accept`          | ✅                  | ⚠️ the review catches only the obvious  | ⚠️ the same                            | ❌❌ can be tuned to pass the review |
| `--live`            | ✅                  | ⚠️ the review catches only the obvious  | ⚠️ the same                            | ❌❌                                 |
| `--no-review`       | ✅                  | ❌❌ no check, files can run on arrival   | ❌❌                                     | ❌❌                                 |
| programming on host | ❌                  | ❌❌                                      | ❌❌                                     | ❌❌                                 |

Malware that breaks out of the container gets the network of the VM. That is hard: it needs a flaw in the
VM's kernel, so keep Colima current. With the network the project can leave, and the malware reaches its
model: a generic malware becomes SI malware. It can then quickly craft a file that passes the review.

Your disk outside the project is behind a second wall, the hypervisor. Breaking through it is hard even
for an SI agent. But it has network, so it can test local open ports, hack devices around your home, not fun.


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
- Two projects with the same directory name would share a VM, so the second one is refused.
