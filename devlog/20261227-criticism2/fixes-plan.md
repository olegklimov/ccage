# Fixes plan for criticism2/fable5-2.md

What is done, what differs from this plan and what was tested: fixes-report.md.

The invariant all of this serves: only what `git status` and `git diff` show crosses from the container to
the Mac. No list of suspicious places.

Decided since the first version of this plan:
- Ignored paths on the share are refused, not warned about.
- A new `.git` is renamed, not warned about.
- Patch exchange is not built now.


## Fix now (code)

F1. Stored state per project
    - `~/.ccage/state/<project path>/`, outside the VM, next to `allowed`.
    - Holds: the list of known `.git` paths, and a "session open" marker.
    - Everything below reads and writes it. The first launch of a project records what is there.

F2. The audit, and where it runs
    - One function, three callers: the exit of a session, the start of the next one, and `ccage audit`.
    - Exit: from a trap on EXIT, INT, TERM, HUP. The marker is cleared only when the audit finished.
    - Start: always. A leftover marker (kill -9, closed lid) is said out loud.
    - `ccage audit`: host only, no VM, no container. The one to run before touching git.
    - It does F3, F4 and F5.

F3. New `.git` is renamed to `.git___UNTRUSTED`
    - Any `.git`, any spelling, any depth, that is not on the stored list.
    - Never the root `.git`: that one keeps the changed-checksum warning from criticism1.
    - The target name must not exist. If it does, add a timestamp suffix: an agent that pre-creates
      `.git___UNTRUSTED/` would otherwise get its directory moved inside it, still called `.git`.
    - Prints per entry: what to look at (`config`, `hooks/`), then `rm -rf` first and `mv` back second.
    - After a `mv` back by hand, the next audit renames it again unless it is on the list:
      `ccage audit --trust <path>` adds it.

F4. Ignored paths on the share are refused
    - The list comes from git on the host:
      `git ls-files --others --ignored --exclude-standard --directory`
    - Every launcher call of git in the project carries
      `-c core.hooksPath=/dev/null -c core.fsmonitor=false`.
    - Each ignored path that exists must be one of:
        - the mount point of a volume from `VOLUMES` (F6)
        - an empty directory
        - on `IGNORED_OK` in the conf, which is under `ccage allow`
    - Otherwise: no launch. The message names the path and the conf line that fixes it.
    - At exit the same scan only reports, the refusal is at the next start.
    - No git repository in the project: the rule is skipped, with a note on every launch.

F5. `core.hooksPath` check
    - FAIL in the audit and in `ccage check` when `core.hooksPath` points into the project.
    - After `gitout` this is a real check, the config is outside the VM. In directory mode an escape into
      the VM can change the config, so it is weaker there, and the audit says so.

F6. `VOLUMES` in the conf
    - `VOLUMES=(node_modules .venv dist)`: project-relative directories that live in the VM, not on the Mac.
    - The launcher turns each into `-v <name>-<path with dashes>:$WORKDIR/<path>`.
    - A fresh named volume is owned by root and the container has no capabilities. On creating one, the
      launcher runs a one-off container: root, `--cap-drop ALL --cap-add CHOWN`, `--network none`, only that
      volume mounted, `chown` to the host uid.
    - `IGNORED_OK=(.env .idea .DS_Store)`: ignored paths that may stay on the share. For single files and
      for what the Mac itself creates.


## Document only

D1. README setup: `VOLUMES` for `node_modules`, `.venv` and build output is the default, with the cost
    (the editor's language server on the Mac does not see them).
D2. Scattered caches cannot be volumes. The image has to move them: `PYTHONPYCACHEPREFIX=/tmp/pycache`,
    `PYTHONDONTWRITEBYTECODE=1`, the cache directory options of pytest, mypy, ruff.
D3. `.env` in the project is refused by F4 unless listed. Say why: the agent reads it. Point at `ENV_FILES`
    outside the project.
D4. Replace the "what `git diff` does not show" paragraph in the README with the invariant above.
D5. The exit message can be scrolled away or imitated by the agent. `ccage audit` is the one to trust.
D6. CCAGE.md "Not run": add everything from this plan.


## Left alone

Later, as an optional mode
    - Patch exchange: the container works on its own copy, changes reach the Mac as a patch you review.
      Stronger on timing (nothing lands before you look), costs the live view and a two-way sync.

Needs a decision from you
    - `ccage git` wrapper that forces the safe flags for your own git commands.
    - Directory mode: require `gitout` for F4 and F5, or keep the weaker version.

Needs research or a real VM
    - How slow the ignored scan is on a large project.
    - Whether husky and lefthook have a second way in besides `core.hooksPath`.
    - Whether `git ls-files` with the two `-c` flags is safe against a hostile config in directory mode
      (`core.pager`, filter drivers and aliases should not be reached by this command, not verified).
    - Whether an empty mount point of a volume shows up on the Mac as an empty directory in every case.


## Order

1. F1 and F2: the state and the audit frame, with the existing `.git` checks moved into it.
2. F3: the rename.
3. F6: `VOLUMES` and `IGNORED_OK`. F4 is unusable without them.
4. F4: the refusal.
5. F5, then the docs.
