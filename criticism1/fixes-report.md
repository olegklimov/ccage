# Fixes report for criticism1/fable5-2.md

Nothing was run. Both scripts were only parsed (`bash -n ccage`, `sh -n ccage-check.sh`), no launch, no
VM, no container. Every code change below is unverified until the first `ccage check` on the Mac.

Numbers refer to fixes-plan.md.


## Done in code

F1. `.GIT` spelling (vector 1): `ccage`, `ccage-check.sh`
    - The launcher finds `.git` with `-iname` and puts a cover on every one of the 8 spellings that exists
      on the host.
    - `ccage check` probes the 8 spellings and FAILs on any that is readable or writable.
    - Biggest risk of this whole change: on default APFS that is 8 mounts over one host entry. If docker
      or virtiofs refuses the second one, no project launches. Then revert the `for v in ...` loop in `ccage`.
    - Whether the hole existed in the first place is still unknown.

F2. Audit after the session (vector 2): `ccage`
    - The `exec` is gone. The launcher warns about every `.git` (any case, any depth) that was not there
      before, and about a changed root `.git` file, or `config` and `hooks/` in directory mode.
    - It only warns. The exit code is still the container's.
    - Cost: two `find` runs over the whole project per session, slow with a large `node_modules`.
    - Not caught: a bare repository layout, husky-style hooks.

F3. Env files (vector 6): `ccage`
    - An entry inside the project, or a symlink, is refused.
    - Files are sourced in a subshell, and their values are exported only in the subshell that execs docker.
      `KEY`, `NAME`, `PATH` in an env file no longer touch the launcher.
    - `docker` is resolved to an absolute path once, after the conf is read.
    - Behaviour change: a conf with `ENV_FILES=(.env)` stops launching.

F4. `DOCKER_ARGS` (vector 7): `ccage`
    - Newly refused: `--privileged=...`, `--user`, `-u`, every `--security-opt`, `--uts=host`,
      `--cgroupns=host`, `--volumes-from`, `--mount`, and `-v /path` outside the project and `VM_MOUNTS`
      or onto a `.git`.
    - All seven examples from the criticism are now refused.
    - Behaviour change: a conf that uses `--mount`, `--user` or any `--security-opt` stops launching.
    - Still a denylist, and a conf that defines a `docker()` function still wins.

F5. ssh agent through `VM_ARGS`: `ccage`
    - `--ssh-agent` and `-s` in `VM_ARGS` are refused, and `--ssh-agent=false` is now the last flag.
    - `-s` as the short form is from memory of colima's flags, not checked.

F6. Same directory name (vector 10): `ccage`
    - `~/.ccage/names/<name>` holds the owning path, written at the first launch. Another path with that
      name is refused, with the two commands that free the name.
    - Behaviour change: a project that was moved needs `rm ~/.ccage/names/<name>`.

F7. Uppercase name: the default `IMAGE` is lowercased. The colima profile name is not.

F8. Build message: it now says the build runs as root in the VM and to read `BAKED_FILES` first.


## Done in docs

CCAGE.md
    - Conf table and the text under it: env files outside the project, `-v` paths, name ownership.
    - "What a launch does": the 8 spellings, the longer refusal list with "not a wall", new step 7 (audit).
    - ".git": planted nested repository from the project root, `safe.bareRepository explicit`, worktree
      hooks, `.dockerignore` (D1, D6, D9).
    - "Open": the build is outside the cage, the terminal, writable agent instructions (D3, D4).

README.md (you were editing it at the same time, my lines went in around yours)
    - "Not covered" line: Mac loopback (D2).
    - Runtime socket section: the check is not a wall (D5).
    - "Not Addressed": what `git diff` does not show, and the new `.git` warning (D1).
    - Setup: `ANTHROPIC_API_KEY` is required, also for `ccage check` (D7).
    - "More": sessions do not persist, the VM keeps its memory (D8).


## Not done

Your decision
    - `BAKED_FILES` under `ccage allow`.
    - The hardcoded model and settings in `ccage-enter.sh`.
    - An allowlist for `DOCKER_ARGS`.
    - README heading "The cage is tested, not assumed" next to CCAGE.md "Not run". Left as it is.
    - CCAGE.md "Not run" does not mention the code added today. It is in the same state: not run.

Research or a real VM
    - The vector 1 test from the criticism, before and after gitout.
    - Blocking host-gateway in the VM.
    - `docker inspect` from the host instead of the image's own tools in `ccage check`.
    - A subscription login path.
    - Tests in the repository.


## First things to run when you do test

1. `ccage check` in a project on default APFS. It shows whether the 8 covers mount at all (F1).
2. A launch with an env file, to see the key and the other names arrive in the container (F3).
3. `ccage bash -c 'mkdir -p sub/.git'`, then exit. The warning should name `sub/.git` (F2).
