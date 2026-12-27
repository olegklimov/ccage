# CCage review 2: what the agent leaves behind for the Mac to run

Verdict: the main open problem is executable files left in the project after a session, and the warning added
in criticism1 does not solve it.

Nothing below was run.


## The problem

The project is writable from the container, and the Mac later runs things out of it without you asking:

- `node_modules/.bin`, `.venv`: run by your editor's language server, by `npm run`, by a test runner.
- husky, pre-commit, lefthook: they point git at hook scripts inside the worktree, so `git commit` on the
  Mac runs files the agent wrote.
- A planted `.git` in a subdirectory (criticism1, vector 2).

Most of these are git-ignored, so `git diff` never shows the change.


## Why the current warning is not enough

1. It is a list of places
    The exit audit looks for new `.git` entries only. Any list of suspicious paths loses: the repository is
    public, the agent reads the list and picks a place that is not on it.

2. A killed launcher prints nothing
    There is no trap. `kill`, a closed terminal or a closed lid skips the audit.

3. The next start prints nothing
    Nothing is stored between sessions, so a skipped audit is gone for good.

4. The exit is the wrong moment
    The danger is your next host command, not the end of the session. The agent owns the terminal until
    then and can push the warning off screen or print lookalikes before it.


## What can be more than a warning

### A. Keep git-ignored trees off the Mac

Named volumes for `node_modules`, `.venv`, build output:

    DOCKER_ARGS=(-v myproj-node_modules:/workspace/myproj/node_modules)

They live in the VM, so the Mac has nothing to execute. Also faster than virtiofs.

Cost: the editor's language server on the Mac no longer sees them.

### B. Enforce "everything on the share is visible to git"

With A in place, the agent can only leave tracked or untracked files on the Mac, and those show in
`git status` and `git diff`.

The launcher can check it without a list: any ignored path that exists on the host share is a refusal or a
warning. The agent can edit `.gitignore`, but that edit is in the diff.

### C. Git on the Mac does not run worktree hooks

Husky and lefthook work through `core.hooksPath`. After `gitout` the config is outside the VM, so:

- the launcher can verify `core.hooksPath` is unset or points outside the project
- a `ccage git` wrapper can force `-c core.hooksPath=/dev/null -c core.fsmonitor=false`

The wrapper is a wall, the verification is a check.

### D. Patch exchange (redesign)

The container works on its own copy, and changes reach the Mac only as a patch you review. Nothing ignored
ever crosses. This is the full version of A and B.

### Stays unsolvable

Tracked files you run yourself: `Makefile`, `package.json` scripts, tests. That is the review the README
already describes under "Not Addressed".


## Better placement for the warning

- Before launch: a snapshot and a "session open" marker in `~/.ccage/state/<project path>/`, outside the VM.
- On exit: the audit runs from a trap on EXIT, INT, TERM and HUP. The marker is cleared only when the audit
  finishes.
- On every start: a marker that is still there (kill -9, closed lid) means the audit runs first and asks
  for a keypress before the launch.
- On demand: `ccage audit`, to run before you touch git. This is the placement that matters most.
