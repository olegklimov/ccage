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
- **The agent cannot change its own cage**: a changed `ccage.conf` does nothing until you run `ccage allow`.
- **`ccage check`** tests all of this from inside the real container.

Not covered: outbound network is open, the API key is in the container, the project itself is writable.
The full list is under "Open" in [CCAGE.md](CCAGE.md).


## Addressed Attack Vectors

### `.git` is hidden or moved out

The danger: `git` on your Mac runs the scripts in `.git/hooks` and the commands in `.git/config`. An agent that
can write there does not need to escape the container: it just waits for your next `git status`.

How it is addressed: every `.git` is covered by an empty read-only mount in the container, so it cannot be read
or written from inside. `ccage gitout` goes further and moves the repository out of the project, to
`~/.ccage/git/`, so that an escape into the VM does not reach it either. `git` on the Mac works as before.

NOTE: Claude Code in the cage has no `git`, so you review and commit on the Mac.

NOTE: Hiding .git is a weaker protection, use "ccage gitout" for stronger protection.

NOTE: Multiple .git in subprojects are supported, when the subproject is at most 3 directories below the
project root (`a/b/c/.git` is found and hidden, `a/b/c/d/.git` is not).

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
`--cap-add`, `--device`, `unconfined` or a host namespace, is refused at launch.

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

2. A `ccage.conf` next to it. An empty file is enough; the defaults are in [CCAGE.md](CCAGE.md#the-conf).
   For ports, volumes, env files and VM size:

   ```bash
   VM_ARGS=(--cpu 8 --memory 16 --disk 100)
   ENV_FILES=(~/secrets/my-project.env)
   DOCKER_ARGS=(-p 8000:8000 -v my-project-cache:/cache)
   ```

3. Allow it, launch it:

   ```
   ccage allow      # shows ccage.conf, asks, keeps a copy in ~/.ccage/allowed
   ccage            # the first launch starts the VM and prints the build command for the image
   ccage check      # do this once before you trust it
   ccage gitout     # optional: move .git out of what the VM shares
   ```

Optional: copy `CCAGE_AGENT.md` into the project and add `@CCAGE_AGENT.md` to its `CLAUDE.md`. It tells
Claude Code what the container is like: no root, no git, what survives a session.


## More

[CCAGE.md](CCAGE.md) has all of it: every config variable, what a launch does step by step, the `.git`
problem, the threat model by class of container escape, and what is still open.

To throw a cage away: `colima delete --profile ccage-<name>`. The next launch makes it again.
