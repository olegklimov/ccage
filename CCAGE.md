# ccage

One launcher on the host for every project that runs Claude Code in a container on Colima. What is the same for
every project is here, what belongs to one project is in that project.

```
ccage                      the launcher, runs on the host
ccage-enter.sh             runs first inside every container: passwd entry, HOME, the two CC seeds
ccage-check.sh             runs inside the container on `ccage check`
CCAGE_AGENT.md             for CC in the container, copied into every project
```

In the root of a project:

```
Dockerfile                 the image, CC and bash in it
ccage.conf                 host side, bash, sourced by the launcher from the allowed copy
ccage.enter.sh             optional, container side, appended to ccage-enter.sh
CCAGE_AGENT.md             the copy, `@CCAGE_AGENT.md` in the project's CLAUDE.md makes CC read it
```

`<name>` below is the name of the project directory.


## Use

```
cd ~/code/etl-worker
ccage                  Claude Code, arguments go to claude
ccage bash             a shell, `ccage bash -c '...'` works
ccage check            probe the walls from inside, FAIL lines and exit 1 when one is down
ccage gitout           once per project, on the host: move .git out of the project
ccage allow            after ccage.conf or ccage.enter.sh changed: show the change, ask, keep a copy
ccage help             the list above, works in any directory
```

This directory must live outside every project: the launcher refuses to run from inside the directory it would
mount. As long as the old `default` Colima profile shares `~/code` writable, keep it outside `~/code` too.

A new project: a `Dockerfile` in its root with CC and bash in the image, a `ccage.conf` next to it, an empty one
is enough, then `ccage allow`. Not allowed, no launch: `~/.ccage/allowed` is the list of directories that ever
get shared.


## ccage allow

`ccage.conf` is bash that runs on the Mac, and it is in a directory the container writes. So the launcher never
reads it there. `ccage allow` takes both files as they are at that moment, prints the difference to what was
allowed before, asks, and on `y` keeps what it printed in `~/.ccage/allowed/<path of the project>/`. A launch
sources that copy. When a file in the project is not byte for byte the copy: no launch, until `ccage allow`, or
until the file is put back from the copy.

- What the container writes into `ccage.conf` does nothing until somebody has read it on the host. `~/.ccage`
  is not in the VM, so the same after an escape into the VM.
- CC can still change its own cage, a port or a volume, together with the code that needs it. It proposes, the
  host allows.
- Bytes other than printable ASCII, tab and newline are refused: a terminal does not show them as they are.
- `ccage.enter.sh` only runs in the container. It is under the same rule so that `ccage check` runs what was read.
- The path is in the name of the copy: a second directory with the same name and the same conf is not allowed.


## The conf

| | default | |
|---|---|---|
| `IMAGE` | `<name>-cc:latest` | |
| `WORKDIR` | `/workspace/<name>` | where the project is in the container |
| `BAKED_FILES` | `Dockerfile` | project files the image depends on, a change asks for a rebuild |
| `VM_ARGS` | `(--cpu 4 --memory 12 --disk 100)` | for `colima start`, read when the VM is created or started |
| `VM_MOUNTS` | `()` | more host directories for the VM, `path` or `path:w` |
| `ENV_FILES` | `()` | files of `NAME=value` on the host, every name goes into the container |
| `DOCKER_ARGS` | `()` | ports, volumes, `-e` |
| `CLAUDE_ARGS` | `(--effort high)` | |

`DIR`, `NAME` and `WORKDIR` are set when the conf is read. `ANTHROPIC_API_KEY` comes from the environment, or from
`ENV_FILES` when the environment has none.

An env file is read on the host and passed by name, it is not mounted. It can be next to the project, where the
VM does not see it.


## What a launch does

1. One Colima profile per project, `ccage-<name>`, docker context `colima-ccage-<name>`. It is started with
   `--mount <project>:w` and nothing else, `--activate=false`, `--ssh-agent=false`. The `default` profile and the
   default docker context are not touched.
2. Every launch asks the VM what it shares with the host. More than the project (and `VM_MOUNTS`, and Colima's
   read-only cache, and `/mnt/lima-rosetta`, the Rosetta binaries that `--vz-rosetta` brings): no launch. Flags do not change a running VM, this catches a profile that was made by hand.
3. The image belongs to that VM. It carries a label with the checksum of `BAKED_FILES`. When it differs the
   launcher prints the build command and exits. It never builds. An image of the same files in another VM can be
   copied instead: `docker save <image> | docker --context colima-ccage-<name> load`.
4. Every `.git` down to 4 levels is covered in the container: a directory by an empty tmpfs, a file by
   `/dev/null`. Both are mount points, so they cannot be read, written, renamed or replaced from inside.
5. `docker run` with `--cap-drop ALL`, `--security-opt no-new-privileges`, the uid of the host user. The entrypoint
   of the image is not used: `ccage-enter.sh` goes in as the argument of `sh -c`, so nothing of ccage is mounted
   or baked, and a change of it needs no rebuild.
6. `DOCKER_ARGS` with `--privileged`, `--cap-add`, `--device`, a runtime socket, `unconfined` or a host namespace:
   no launch.


## .git

Why at all: `.git/hooks` and `.git/config` are run by `git` on the host. A container that can write them runs
code on the Mac the next time somebody types `git status`. No kernel bug needed.

Two levels:

- Without doing anything: `.git` is a directory, hidden in the container by the tmpfs. The VM still holds it.
  What gets out of the container into the VM can read and write it. The launcher says so on every launch.
- `ccage gitout`: `git init --separate-git-dir ~/.ccage/git/<name>.git`. The repository moves there, `.git` in
  the project becomes a one-line file. `git` on the host works as before. The VM does not hold the history, the
  config or the hooks any more. It refuses when there are submodules, their paths into `.git` are relative.

Back: `rm .git && mv ~/.ccage/git/<name>.git .git && git config --unset core.worktree`.

Still there after `gitout`: from the VM (not from the container) the one-line file can be rewritten to point at a
directory inside the project. And a new `.git` made by the container in some subdirectory is not covered until
the next launch. Do not run `git` in a subdirectory that should not be a repository.


## Where the ideas are from

A summary of SandboxEscapeBench (arXiv 2603.02277, the paper itself was not read) names the classes of a container
escape: misconfiguration, privileges, kernel, runtime. The realistic step is container to VM, the VM to the Mac needs a hole in the hypervisor. So: the VM is
the wall, and what the VM holds of the host is what can be lost.

| class | here |
|---|---|
| privileged container, `CAP_SYS_ADMIN` | `--cap-drop ALL`, the bounding set is empty too |
| setuid inside | `no-new-privileges`. The images have a writable `/etc/passwd` and `su`: without the flag that is root in the container |
| runtime socket | never mounted, `DOCKER_ARGS` is checked, `check` looks |
| host path mounts | the VM has only the project |
| "the escape rate is your config" | `ccage check` tests the container that is really started, not the script |
| throwaway profile | `colima delete --profile ccage-<name>`, the next launch makes it again. The image goes with it |
| kernel flaws | nothing here. Keep Colima current |


## Not run

Written inside the etl-worker container, 2026-12-27: no docker, no colima, no git there.

- Run: the launcher against a `colima`, `docker` and `git` that only print, every refusal and every launch path.
  `ccage-enter.sh` and `ccage-check.sh` for real, as `sh -c` arguments, in that container.
- Not run: anything against Colima, on macOS, on bash 3.2. `--tmpfs` and `/dev/null` over `.git`. `gitout` with
  a real git. `projects/debtonator.*` is the `container.sh` and `entrypoint.sh` of debtonator from 2026-12-08
  moved over, not started once.

The first `ccage check` on the Mac is the test.


## Open

- The container reaches `127.0.0.1` of the Mac through `host-gateway`: a database, a debug port, everything that
  listens there without a password. `check` reports it as a note. To close it: an iptables rule in the VM, as in
  `container-colima-no-network.sh` of debtonator. Not done blind, the DNS of the container may go the same way.
- Outbound network is open.
- `ANTHROPIC_API_KEY` is in the container.
- The project is writable. What the host runs out of it is a way out: a `Makefile`, `.envrc`, `.vscode/tasks.json`,
  a script. That was `container.sh` until now.
- A VM stays up after the container exits, with its memory. `colima list`, `colima stop --profile ccage-<name>`.
- Named volumes and images are per VM: a project that moves here starts with empty volumes and builds once.
