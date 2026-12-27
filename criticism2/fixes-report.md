# Fixes report for criticism2/fable5-2.md

F1 to F6 are in `ccage`, D1 to D5 in the README. Numbers refer to fixes-plan.md.

What was run: `criticism2/stubtest.sh`, 19 cases, in a throwaway Linux container with bash 5.2 and git 2.43, where
`colima` and `docker` are stubs. Every case does what the test says it should.

What was not run: anything on the Mac (only `bash -n` under bash 3.2), anything against a real VM, a real
volume, a real container. See the last section.


## Done in code (`ccage`)

F1. Stored state
    - `~/.ccage/state/<project path>/`: `gits` (every `.git` from when no session was open), `gitsum` (checksum
      of the root `.git`), `open.<pid>` (one marker per launcher with a container). `CCAGE_STATE` moves it.
    - The launcher refuses to run when the state directory is inside the project.

F2. The audit and its callers
    - End of a session: from a trap on EXIT. HUP, INT, TERM: the audit runs, the marker stays.
    - Start: a marker whose launcher is dead means a session without its audit. The start kills the container
      that launcher left behind (found by the label `ccage.pid`), then audits.
    - `ccage audit`: host only, no VM. Exit 1 when it found something.
    - `ccage check` runs a container too, and is now inside the same frame.

F3. Rename to `.git___UNTRUSTED`
    - Any `.git` not on the list, any spelling, any depth, only while a marker exists.
    - If the target name exists, a timestamp and pid are appended.
    - Prints look, delete and keep commands. `ccage audit --trust <path>` takes a path named `.git` only.

F4. Ignored paths on the share are refused
    - At start: no launch, each path with the conf line that fixes it. At exit and in `ccage audit`: a report.
    - Allowed: a directory with no file in it, a match in `IGNORED_OK`.
    - Asked in the project root and in every directory with a `.git` on the list, so a nested repository's own
      `.gitignore` counts.
    - No repository at the root: the check is off, with a note on every launch.

F5. `core.hooksPath`
    - FAIL line in the audit, at every launch and in `ccage check` (which then fails) when it points into the
      project. A relative value counts as inside. With `.git` as a directory the ok line says it is weaker.

F6. `VOLUMES` and `IGNORED_OK` in the conf
    - `VOLUMES=(node_modules web/node_modules)` becomes `-v <name>-web-node_modules:$WORKDIR/web/node_modules`.
    - Refused: absolute, `..`, `.git`, whitespace, two paths with the same volume name, a symlink on the way.
    - A new volume is chowned by the one-off container from the plan. When that fails the volume is removed.
    - `IGNORED_OK` entries are shell patterns. Without a slash they match at any depth.


## Where the code differs from the plan

- F4 does not use `--no-empty-directory`. With it, git drops an ignored file that sits in an untracked
  directory next to other untracked files (`src/a.pyc` next to a new `src/b.py`). Seen in the container. The
  launcher takes `--directory` and tests for emptiness itself.
- F4, the mount point of a volume: the plan lets it pass. The code wants it empty on the Mac, and refuses when it
  has files. Reason: the container can rename the parent directory of a nested mount point and make a new one
  beside it, and stale files there are what the Mac runs anyway.
- F2, "start: always": the rename runs only while a marker exists. Without one, a new `.git` is yours and goes
  on the list. The ignored scan does run at every start.
- F2, the list is no longer rewritten at the end of a session, only at a start with no session open.


## Holes in the previous round's F1 to F3, fixed

- A second session in the same project (`ccage` and `ccage bash`) rewrote the list, with the first session's
  `.git` on it, and removed the first one's marker. Now one marker per launcher, and no rewrite while any is open.
- A rename that fails (`chmod 555` on the parent) was followed by a rewrite of the list, which made the `.git`
  trusted for good. Now the marker stays and the next start refuses until it is gone.
- A directory name with a newline could put a line of the agent's choice on the list. The list skips such names.
- `ccage audit` died on a `ccage.conf` that the session changed. It now warns and goes by the allowed copy.
- `ccage audit` between sessions renamed your own `git clone`. With no marker it renames nothing.
- Paths in messages are quoted (`%q`), a file name cannot write escape sequences to the terminal through them.


## Done in docs

README.md
    - D1, D2, D3: new section "What git ignores does not stay on the Mac", and `VOLUMES`, `IGNORED_OK` in setup.
    - D4: the "what `git diff` does not show" paragraph is replaced by the invariant.
    - D5: new section "A `.git` the agent creates is renamed", says that `ccage audit` is the one to trust.
    - "Known Limitations": five new lines.

CCAGE_AGENT.md
    - One bullet: nothing ignored stays in the project, where dependencies and caches go.

D6 has nowhere to go, `CCAGE.md` no longer exists.


## Known gaps

- Ignored files written during a session are on the Mac until you delete them. Nothing removes them.
- `ccage audit` during a session: the container can make a new `.git` right after.
- Your own `git clone` into the project during a session is renamed.
- A stale marker whose pid now belongs to another process of yours counts as a live session: no rewrite of the
  list until that process ends. It fails to the safe side, your new `.git` is renamed.
- The launcher runs git in every directory with a `.git` on the list. With `.git` as a directory, after an
  escape into the VM, that is git reading a hostile config. `ls-files`, `rev-parse` and `config --get` should
  not reach a pager, a filter or an alias. Not verified.
- One `find` over the whole project per start and per audit, one `git ls-files` per repository.


## Not done

- The two open decisions in the plan: a `ccage git` wrapper, and whether directory mode should require `gitout`.
- Patch exchange.
- Whether husky and lefthook have a second way in besides `core.hooksPath`.


## Not tested, run these on the Mac

The stub test says nothing about Docker, virtiofs, bash 3.2 at run time or Apple git 2.54.

1. An existing project with `node_modules`: `ccage`. Expect the refusal with the path. Add `VOLUMES`, `ccage allow`,
   `rm -rf node_modules`, `ccage bash -c 'touch node_modules/x && ls -ld node_modules'`. Expect your uid as owner,
   and `ls -A node_modules` on the Mac empty.
2. The same when the image already has a directory at `$WORKDIR/node_modules`: docker copies it into a new
   volume with its owner, the chown may not be the last word.
3. `ccage bash -c 'mkdir -p sub/.git'`. Expect `sub/.git___UNTRUSTED` and the three commands.
4. `ccage bash`, close the terminal window. Then `ccage bash` again. Expect "ended without its audit", and
   "its container is still running: killed" when it was.
5. `ccage bash` in two terminals, `mkdir -p two/.git` in the first, exit the second. Expect the rename.
6. `ccage audit` on a large project, for the time it takes.
7. `ccage check`: expect the `core.hooksPath` line before the probes of the container.
