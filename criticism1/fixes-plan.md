# Fixes plan for criticism1/fable5-2.md

Each point of the criticism is sorted into one of three groups: fix now, document only, or leave.
Nothing here is tested, by request.


## Fix now (code)

F1. `.GIT` on a case-insensitive volume (vector 1)
    - Launcher: find `.git` with `-iname`, and cover every spelling of it that exists on the host
      (`.git`, `.GIT`, `.Git`, ... 8 in total). On default APFS all 8 exist, on a case-sensitive volume one.
    - `ccage check`: probe all 8 spellings of each `.git`, FAIL when any of them is readable or writable.

F2. Planted nested repository (vector 2)
    - Drop the `exec` on the last line. After the container exits, list `.git` entries again (any case,
      any depth) and warn about each one that was not there before the session.
    - Same audit: checksum the root `.git` pointer file (or `config` and `hooks/` in directory mode)
      before and after, warn on a change.

F3. Env files (vector 6)
    - Refuse an `ENV_FILES` entry that is inside the project or is a symlink.
    - Source env files in a subshell and carry only `NAME=value` pairs back. A variable called `KEY`,
      `NAME` or `PATH` in an env file no longer changes the launcher.
    - Resolve `docker` to an absolute path before anything from an env file is exported.

F4. `DOCKER_ARGS` check (vector 7, and "can override --user")
    - Also refuse: `--privileged=...`, `--user`/`-u`, every `--security-opt`, `--uts=host`,
      `--cgroupns=host`, `--volumes-from`, `--mount`.
    - `-v /abs/path:...` only when the path is inside the project or a `VM_MOUNTS` entry, and is not
      a `.git`.
    - It stays a denylist. The docs say so (D5).

F5. `VM_ARGS` can turn the ssh agent back on ("No ssh agent in the VM")
    - Refuse `--ssh-agent` / `-s` in `VM_ARGS`, and put `--ssh-agent=false` after `VM_ARGS`.

F6. Two projects with the same directory name (vector 10)
    - `~/.ccage/names/<name>` records which path owns the profile `ccage-<name>`. A second path with the
      same name is refused.

F7. Uppercase directory name gives an invalid image tag (README list)
    - The default `IMAGE` is lowercased.

F8. Dockerfile build (vector 5), the cheap part
    - The "Run:" message says that the build runs as root in the VM and that the files should be read first.


## Document only

D1. Hooks that live in the worktree: husky, pre-commit, lefthook, `node_modules/.bin`, `.venv` (vector 3).
D2. Mac loopback is missing from README's "Not covered" line (vector 4).
D3. Terminal output after launch belongs to the agent (vector 8).
D4. `CLAUDE.md`, `.claude/`, `CCAGE_AGENT.md` are writable and steer later sessions (vector 9).
D5. README says a dangerous `DOCKER_ARGS` "is refused": reword, the check is a lint and the diff in
    `ccage allow` is the wall. A conf is bash and can do anything on the Mac once allowed.
D6. Bare repository layout and depth below 4 are not covered at launch. Recommend
    `git config --global safe.bareRepository explicit` on the Mac.
D7. `ANTHROPIC_API_KEY` is required, also for `ccage check`. Say so in the README setup.
D8. Sessions do not persist, each VM keeps its memory after exit. Mention in the README.
D9. `COPY . .` in directory mode bakes `.git` into the image: recommend `.dockerignore`.


## Left alone

Needs a decision from you
    - Put `BAKED_FILES` under `ccage allow` (vector 5). Changes the workflow for every Dockerfile edit, and
      `COPY` + `RUN` of project files still gets around it.
    - `ccage-enter.sh` hardcodes the model and settings for every user.
    - Replace the `DOCKER_ARGS` denylist with an allowlist. Breaks confs that exist today.
    - "Tested, not assumed" against CCAGE.md "Not run". Either run it on the Mac or change the heading.

Needs research or a real VM
    - Whether vector 1 is real at all (the test in the criticism), and whether 8 mounts over one host
      entry work on virtiofs.
    - Block host-gateway in the VM (vector 4). CCAGE.md already says why this is not done blind.
    - Verify with `docker inspect` from the host instead of the image's `sh`, `id`, `awk`.
    - Refuse case-insensitive volumes: that is every default Mac, F1 is the alternative.
    - Subscription login path instead of an API key.
    - Tests in the repository.
