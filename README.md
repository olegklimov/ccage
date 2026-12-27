# ccage: a sandbox for Claude Code on macOS

Run Claude Code with `--dangerously-skip-permissions` in a locked-down Docker container, inside a Colima VM
that shares one directory with your Mac: the project. One VM per project, one bash launcher, nothing to install
in the image except Claude Code.

```
cd ~/code/my-project
ccage              # Claude Code, no permission prompts, in the cage
ccage bash         # a shell in the same container
ccage check        # probe the walls from inside, exit 1 when one is down
```


## Why not just `docker run`

A container is a weak wall and a typical Docker VM on a Mac shares the whole home directory. What gets out of
the container then has your ssh keys, your other repositories and your `.git/hooks`. ccage makes the VM the
wall and keeps what the VM holds of the host to the minimum:

| | |
|---|---|
| **One VM per project** | A Colima profile `ccage-<name>` that mounts the project and nothing else. Every launch asks the VM what it really shares, and refuses when it is more. No ssh agent forwarding. Your `default` Colima profile and docker context are not touched. |
| **Hardened container** | `--cap-drop ALL`, `no-new-privileges`, your uid instead of root, no runtime socket. `--privileged`, `--cap-add`, `--device`, host namespaces in the config: no launch. |
| **`.git` is hidden** | `git` on the host runs `.git/hooks` and `.git/config`, so a container that writes them runs code on your Mac. Every `.git` is covered by a read-only mount, and `ccage gitout` moves the repository out of the VM altogether. |
| **The agent cannot change its own cage** | The config is bash that runs on the Mac, and it is in a directory the container writes. So a launch only reads a copy that you allowed: `ccage allow` shows the diff and asks. |
| **Tested, not assumed** | `ccage check` runs inside the container that is really started and looks: capabilities, seccomp, sockets, mounts, `.git`, network. |

What it does not do: outbound network is open, the API key is in the container, the project itself is writable.
The full list is under "Open" in [CCAGE.md](CCAGE.md).


## Requirements

- macOS on Apple Silicon (the VM is started with `--vm-type vz --vz-rosetta`)
- [Colima](https://github.com/abiosoft/colima) and the `docker` CLI: `brew install colima docker`
- `ANTHROPIC_API_KEY` in the environment, or in an env file named in `ccage.conf`


## Install

Clone it somewhere outside of your projects (the launcher refuses to run from inside a directory it would
mount) and put a symlink on the `PATH`:

```
git clone https://github.com/olegklimov/ccage ~/ccage
ln -s ~/ccage/ccage /usr/local/bin/ccage
```


## Set up a project

1. A `Dockerfile` in the project root, with Claude Code and bash in the image. The smallest one:

   ```dockerfile
   FROM node:22
   RUN npm install -g @anthropic-ai/claude-code
   ```

2. A `ccage.conf` next to it. An empty file is enough, the defaults are in [CCAGE.md](CCAGE.md#the-conf).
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
