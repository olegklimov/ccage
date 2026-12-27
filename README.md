# CCage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a locked-down Docker container, inside a Colima VM
that shares one directory with your Mac.

The closest analogy is `venv` for Python projects: it lets you install a project's own dependencies without
breaking your other Python projects. CCage adds isolation on top: define your environment as a Docker image
with any dependencies, install any libraries, and run whatever is necessary in a VM (not just a container)
that is hard to escape.

If you worry about an AI agent doing weird stuff, this is your solution.

If you worry about supply chain risk from the hundreds of libraries in your project, this is your solution.

```
cd ~/code/my-project
ccage help
ccage check        # probe the walls from inside: uid, capabilities, seccomp, sockets, mounts, .git, network
ccage bash         # an interactive shell in the same container
ccage              # Claude Code, no permission prompts, in the cage
```


## Better than just a Docker Container

A typical Docker VM on a Mac shares your whole home directory, so an agent that escapes the container has your
ssh keys and all your other projects.

- **One VM per project**, and the VM mounts that project and nothing else. Checked on every launch.
- **Hardened container**: no capabilities, `no-new-privileges`, not root, no docker socket.
- **`.git` is hidden** from the container, see below.
- **Only what `git status` shows stays on the Mac**: dependencies and build output live in the VM, and a launch
  refuses when anything else that git ignores is in the project.
- **The agent cannot change its own cage**: a changed `ccage.conf` does nothing until you run `ccage allow`.
- **`ccage check`** tests all of this from inside the real container.


## Addressed Attack Vectors

### `.git` is hidden or moved out

The danger: `git` on your Mac runs the scripts in `.git/hooks` and the commands in `.git/config`. An agent that
can write there does not need to escape the container: it just waits for your next `git status`.

How it is addressed: every `.git` is covered by an empty read-only mount in the container, so it cannot be read
or written from inside. `ccage gitout` goes further and moves the repository out of the project, to
`~/.ccage/git/`, so that an escape into the VM does not reach it either. `git` on the Mac works as before.
To undo: `rm .git && mv ~/.ccage/git/<name>.git .git && git config --unset core.worktree`

NOTE: Claude Code in the cage has no `git`, so you review and commit on the Mac.

NOTE: Hiding `.git` is a weaker protection, use `ccage gitout` for stronger protection.

NOTE: Multiple `.git` in subprojects are supported, when the subproject is at most 3 directories below the
project root (`a/b/c/.git` is found and hidden, `a/b/c/d/.git` is not).

### What git ignores does not stay on the Mac

The danger: the Mac runs things out of the project without you asking. An editor's language server and `npm run`
run `node_modules/.bin`, a test runner runs `.venv`. Git ignores these, so `git diff` never shows what the agent
wrote there. A list of suspicious places does not help: the agent reads the list and picks another place.

How it is addressed: there is no list. Every path that git ignores and that exists in the project stops the
launch, unless it is an empty directory. You have three answers for each, the first two in `ccage.conf`:

- `VOLUMES=(node_modules .venv dist)`: the directory lives in the VM as a named volume. The container has it,
  the Mac has an empty directory and nothing to run. It is also faster than the share.
- `IGNORED_OK=(.idea .DS_Store)`: the path may stay. For single files and for what the Mac itself creates.
  A name without a slash matches at any depth, `*` works.
- Delete it.

The agent can edit `.gitignore`, but that edit is in the diff too.

The cost: the language server of your editor on the Mac does not see `node_modules` or `.venv`.

NOTE: Caches that tools scatter over the tree (`__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`)
cannot be volumes. Move them in the image: `ENV PYTHONPYCACHEPREFIX=/tmp/pycache` or `PYTHONDONTWRITEBYTECODE=1`,
and the cache directory options of pytest, mypy and ruff.

NOTE: A `.env` in the project stops the launch like any ignored file. Putting it on `IGNORED_OK` means the agent
reads it. Secrets belong into a file outside the project that `ENV_FILES` names.

NOTE: Without a git repository in the project this check is off, and every launch says so.

### A `.git` the agent creates is renamed

The danger: a `.git` planted in a subdirectory. `git` on the Mac runs what its config says as soon as you `cd`
into it, or after `git add -A` in the project root, where it becomes a submodule.

How it is addressed: the launcher keeps a list of every `.git` from before the session, outside the VM. One that
is not on the list is renamed to `.git___UNTRUSTED`, so `git` does not take it for a repository, and the launcher
prints how to look at it, delete it or keep it. This happens when the session ends, also when the launcher got a
signal. After `kill -9` or a closed lid it happens at the next start, which first kills the container that was
left behind.

`ccage audit` does the same on the Mac at any time, without the VM, and exits 1 when it found something. The
messages at the end of a session can be scrolled away or imitated by the agent, which owns the terminal until
then. So before you touch `git` after a session, or during one: `ccage audit`.

It also fails when `core.hooksPath` points into the project. Husky and lefthook set that, and then `git commit`
on the Mac runs hook files the agent writes.

### The VM shares only the project

The danger: a container escape lands in the Linux VM, and the VM of a default Docker setup mounts your home
directory. Everything in it is then readable and writable: ssh keys, cloud credentials, other repositories.

How it is addressed: each project gets its own Colima VM that mounts the project directory and nothing else.
Every launch asks the VM what it really shares with the Mac, and refuses to start when that is more than
`ccage.conf` asks for. That catches a VM that was created or edited by hand.

### No ssh agent in the VM

The danger: your Mac runs an ssh agent, a background program that keeps your ssh keys unlocked so that `ssh`
and `git push` do not ask for the passphrase every time. Colima can make that agent available inside the VM.
Then anything that runs in the VM can use your keys too: log in to your servers, push to your GitHub
repositories, all under your name.

How it is addressed: the VM is started with `--ssh-agent=false`, so the agent stays on the Mac. `ccage check`
verifies it.

### No root, no capabilities

The danger: most kernel and runtime escapes need root in the container or a Linux capability such as
`CAP_SYS_ADMIN`. Many images also have `su`, `sudo` or a writable `/etc/passwd`, so a non-root user becomes root
in one step.

How it is addressed: the container runs as your uid with `--cap-drop ALL` and `no-new-privileges`, so setuid
binaries gain nothing. The default seccomp filter stays on.

### No container runtime socket

The danger: a container that can reach `docker.sock` can start a second, privileged container with any
directory of the VM mounted. That is root in the VM.

How it is addressed: the socket is never mounted. A `ccage.conf` that asks for it, or for `--privileged`,
`--cap-add`, `--device`, `--user`, `--security-opt` or a host namespace, is refused at launch. That check
catches known mistakes, it is not a wall: `ccage.conf` is bash, so read the diff that `ccage allow` shows.

### The agent cannot rewrite its own cage

The danger: `ccage.conf` is bash that runs on the Mac, and it is in the project, which the agent writes. One
added line there is code execution on the host at the next launch, or a new mount, or a dropped restriction.

How it is addressed: the launcher never reads the file in the project. `ccage allow` shows you the diff, asks,
and keeps a copy in `~/.ccage/allowed`, outside the VM. A launch runs that copy, and refuses when the file
in the project differs from it. For the same reason the launcher refuses to run when its own directory is
inside the project.

### The cage is tested, not assumed

The danger: a sandbox is only as good as its actual configuration, and one wrong flag or an old VM silently
removes a wall.

How it is addressed: `ccage check` starts the same container as a normal launch and probes it from inside:
uid, capabilities, seccomp, sockets, mounts, `.git`, network. Any `FAIL` line means exit code 1.


## 🚨 Not Addressed

If the agent writes malicious code in your project and you then run it on the host (Mac), this setup will not protect you.
You need to verify what the agent changes in your project, either yourself or with another, independent agent.

What the launcher does about it: only what `git status` and `git diff` show is left on the Mac after a session,
see above. That makes the review possible, it does not do it. Tracked files you run yourself are yours to read:
a `Makefile`, the scripts in `package.json`, tests, `.envrc`, `.vscode/tasks.json`.

Also not covered: outbound network is open, the container reaches what listens on `127.0.0.1` of your Mac, the
API key or subscription token is in the container. The full list is under [Known Limitations](#known-limitations).


## Install

Clone this repository somewhere outside your projects (the launcher refuses to run from inside a directory it would
mount) and put a symlink on your `PATH`:

```
git clone https://github.com/olegklimov/ccage ~/ccage
ln -s ~/ccage/ccage /usr/local/bin/ccage                     # or any other bin/ directory on your PATH
brew install colima docker
```


## Changes to Your Project

1. A `Dockerfile` in the project root, with Claude Code and bash in the image. The smallest one:

   ```dockerfile
   FROM node:22
   RUN npm install -g @anthropic-ai/claude-code
   ```

2. A `ccage.conf` next to it. An empty file is enough; the defaults are near the top of [ccage](ccage).
   For what git ignores, ports, env files and VM size:

   ```bash
   VOLUMES=(node_modules .venv dist)       # live in the VM, empty on the Mac
   IGNORED_OK=(.idea .DS_Store)            # ignored by git, may stay in the project
   VM_ARGS=(--cpu 8 --memory 16 --disk 100)
   ENV_FILES=(~/secrets/my-project.env)
   DOCKER_ARGS=(-p 8000:8000 -v my-project-cache:/cache)
   ```

   A project that already has `node_modules` or `.venv` on the Mac: the first launch names each path and stops.
   Put the directory into `VOLUMES`, delete it on the Mac, and install again inside the cage.

3. A credential in your environment, or in one of the `ENV_FILES`. Every launch needs it, `ccage check` too.
   Env files must be outside the project. One of:

   - `ANTHROPIC_API_KEY`, billed to the API.
   - `CLAUDE_CODE_OAUTH_TOKEN`, for a Claude subscription. Run `claude setup-token` on the Mac once, it prints
     the token. `/login` inside the cage works too, but is gone with the container.

   With both set, Claude Code uses the API key.

4. Allow it, launch it:

   ```
   ccage allow      # shows ccage.conf, asks, keeps a copy in ~/.ccage/allowed
   ccage            # the first launch starts the VM and prints the build command for the image
   ccage check      # do this once before you trust it
   ccage gitout     # optional: move .git out of what the VM shares
   ccage audit      # after a session, before you touch git
   ```

Optional: copy `CCAGE_AGENT.md` into the project and add `@CCAGE_AGENT.md` to its `CLAUDE.md`. It tells
Claude Code what the container is like: no root, no git, what survives a session.


## More

A Claude Code session does not survive the container: its home is `/tmp`. The VM stays up after the container
exits and keeps its memory: `colima stop --profile ccage-<name>`.

To throw a cage away: `colima delete --profile ccage-<name>`. The next launch makes it again.


## Known Limitations

- Outbound network is open.
- `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` is in the container, and with the open network it can be sent anywhere. An API key can sit in a workspace with a spend limit. A subscription token is valid for a year and spends your subscription: when in doubt, revoke it in your Claude account settings and run `claude setup-token` again.
- The container reaches `127.0.0.1` of the Mac: a database, a debug port, anything that listens there without a password. `ccage check` reports it as a note.
- Kernel flaws are not addressed. Keep Colima current.
- A `.git` that the container creates in a subdirectory is live until the session ends or `ccage audit` runs. After `git add -A` it is a submodule, and `git status` in the project root runs git inside it with its config.
- The same for ignored files: what the container writes into an ignored path is on the Mac until you delete it. The session's end and `ccage audit` report it, the next launch refuses, nothing removes it for you.
- `IGNORED_OK` is a hole you make: `.idea` on it means the agent can write run configurations that your IDE runs and `git diff` does not show.
- `core.hooksPath` is checked, a hook manager that reaches git another way is not. With `.git` as a directory an escape into the VM can change the config, after `ccage gitout` it cannot.
- A new volume is given to your uid by a one-off container of the project image that runs as root with `CAP_CHOWN` only, no network, and nothing but the volume.
- Your own `git clone` into the project while a session is open is renamed like one of the agent's. The message has the command to take it back.
- A bare repository layout (`HEAD`, `objects`, `refs` without a `.git`) planted in the project is not detected. `git config --global safe.bareRepository explicit` on the Mac closes that.
- With `.git` as a directory, `COPY . .` in the Dockerfile puts it into the image, where the container reads it. Use a `.dockerignore`.
- After `ccage gitout`, an escape into the VM can still rewrite the one-line `.git` file to point at a directory inside the project.
- `ccage gitout` refuses projects with submodules.
- Images and named volumes are per VM: a project that moves here builds once and starts with empty volumes.
- The image build is not in the cage: it runs as root in the VM, and the `Dockerfile` is not under `ccage allow`. Read it before running the build command.
- The terminal belongs to the container while it runs: it can print a line that looks like a `[ccage]` message, and on some terminals write the clipboard. Do not paste a command from a session without reading it.
- `CLAUDE.md`, `.claude/` and the project's `CCAGE_AGENT.md` are writable. They steer the next session in the cage, and any agent or editor that runs in the project outside of it.
- Two projects with the same directory name would share a VM, so the second one is refused.
