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

Claude Code runs in a Docker container inside a Linux VM (Colima), one VM per project. A Dockerfile still
defines the environment.

- **No access to your Mac from VM.** The VM sees only the project read-only. The container works
  on its own copy, and at exit CCage shows what changed and you decide what arrives.
- **The container has almost no privileges.** No docker socket, no ssh agent, one Linux capability.
- **Only listed hosts are reachable.** `Dockerfile.ccage.hosts` lists them, typically package indexes. A
  firewall in the VM blocks the rest, for the image build too, so malware in a dependency cannot call home.
- **Files arrive from container to your project via a list and a review.** `Dockerfile.ccage.accept` lists
  the file types that arrive by themselves, an automated review blocks simple attacks, and everything else
  waits for a reader. Changes in `.git`, `node_modules`, caches, etc. are completely ignored.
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

**CCage needs [Restricted Mode](https://code.visualstudio.com/docs/editing/workspaces/workspace-trust) in
VS Code** for the project folder. An editor runs project files by itself: tasks, build scripts, linter
configs, test discovery. It also runs the project's libraries that way, outside the cage. For any other
editor, talk to your favorite agent about what your editor will automatically run. The Mac edits, the cage
runs: tests and dev servers go into `ccage bash`.

By default the changes are reviewed on exit:

```
% ccage
ccage: Changes the container makes to *.py *.md are copied into your project when the container exits, after an AI review. That list is Dockerfile.ccage.accept, it keeps out conftest.py setup.py. Any other change waits outside of your project for you or an agent of yours to read it
ccage: the container reaches the Claude API via proxy and 4 hosts of Dockerfile.ccage.hosts
 ▐▛███▛█   Claude Code v2.1.358
▝▜██████▀  Fable 5.2 · API Usage Billing
 ▝▝   ▝▝   ~/my_project
...

ccage: The container changed 3 files. They are held outside of your project, in ~/Library/ccage/quarantine.noindex/...
ccage: reviewing 3 text files (2k of diff) with claude-sonnet-5-6...
ccage: review: clean
   src/app.py   | 17 ++++++++++-------  adds a --shout flag to greet()
✋ conftest.py  | 4 ++++               a fixture with a temporary directory
       runs by itself: pytest imports conftest.py at test discovery
✋ package.json | 2 +-                 adds a test script
ccage: Nothing is copied into your project this time: 2 files ✋ not on the list of Dockerfile.ccage.accept, or run by a tool on the Mac without you starting anything. All the changes wait ...
ccage: [q]uarantine, [b]ranch, [d]elete?
```

`Dockerfile.ccage.accept` is yours, CCage writes the first one together with `Dockerfile.ccage`:

```
# glob syntax, everything here accepted, everything !marked like this forces quarantine
*.py
*.md
!conftest.py
!setup.py
```

- A pattern is for the file name, at any depth. Images arrive too. Never: names that start with a dot,
  `CLAUDE.md`, `AGENTS.md`, binaries, archives.
- Never taken at all: symlinks, special files, files above 20M, names that are not UTF-8.
- One model call reads the diff. It flags what looks like an attack: commands that download and run code,
  hooks, editor tasks, secrets being read, text that talks to the reviewer. It also names the files a tool
  runs by itself, like `build.rs`, and writes a line about every change.
- When every changed file is on the list and the review has nothing to say, the changes arrive without a
  question. Otherwise none of them does, and you choose where they wait for a reader:
  - the quarantine, a directory outside the project,
  - a branch `ccage/main` in your repository: one commit, your working tree is not touched, `git show` reads it.
- Both come with a prompt to paste into an independent agent on the Mac, which reviews them.
- `--live` copies listed files as they are written, after a review on the fly. Anything else waits for the
  exit. You can change files in your editor, they get transported to the container. Once anything suspicious
  is found, live turns off and the question appears on container exit.


## How strong it actually is?

Claude Code is not intentionally destructive, but it might be randomly destructive from time to time.

SI malware is malware driven by a superintelligent agent, built for hacking and spreading. It needs its
model, and the restricted network does not let it through. That helps a lot because a model dangerous enough
does not run on a local CPU. The one model it can reach is Claude, through the proxy, only on your account.

The cage cannot stop what the malware's model prepared at home: an exploit for the VM's kernel,
or a change written to pass the review.

| How you run CCage   | Random destruction | Generic supply chain malware            | Generic SI malware                     | Malware with knowledge of you      |
|---------------------|--------------------|-----------------------------------------|----------------------------------------|------------------------------------|
| default             | ✅                  | ✅ listed files are reviewed, the rest waits for a reader | ✅ cannot reach its model, only Claude  | ❌ can be tuned to pass the review |
| `--live`            | ✅                  | ⚠️ the same, and a watcher on the Mac runs it at once | ⚠️ the same                            | ❌❌                                 |
| `--no-review`       | ✅                  | ❌❌ listed files arrive unread          | ❌❌                                     | ❌❌                                 |
| programming on host | ❌                  | ❌❌                                      | ❌❌                                     | ❌❌                                 |

The first row is true for a Mac that does not run the project: Restricted Mode in the editor, tests in the
cage. A file on the list is code, and it arrives on the word of one model call.

Malware that breaks out of the container gets the network of the VM. That is hard: it needs a flaw in the
VM's kernel, so keep Colima current. With the network the project can leave, and the malware reaches its
model: a generic malware becomes SI malware. It can then quickly craft a file that passes the review.

Your disk outside the project is behind a second wall, the hypervisor. Breaking through it is hard even
for an SI agent. But it has network, so it can test local open ports, hack devices around your home, not fun.


## 🚨 Limitations

**What you accept, you run.** A change that arrives in the project is run by your editor, your build tools,
your test runner and you. The review is one model call: it catches plain attacks, not a well disguised one.
A file type in `Dockerfile.ccage.accept` arrives on that word alone, so keep the list short, and read
`git diff` before you run anything on the Mac.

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
- `!build.rs` and the review's "a tool runs this file" cover the known names. Which file a tool runs is
  decided on the Mac: every source file of a Rust macro crate, everything a test imports. Only an editor
  that runs nothing closes it.
- With `--no-review` nobody asks whether a tool runs a file, the list alone decides.
- The line about each change in the list of files is a model's words about text the container wrote.
- A file you and the container both changed never arrives by itself. In the quarantine the agent's `cp`
  would replace your version, the branch lets git merge the two.
- `CLAUDE.md` and `.claude/` never arrive by themselves. Once you take them, they steer every agent that
  runs in the project later.
- Containers of one project can talk to each other.
- Two projects with the same directory name would share a VM, so the second one is refused.
