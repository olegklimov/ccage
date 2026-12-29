# Completed

## What `ccage.py` does now (read from the code, 2026-12-29)

One file, about 800 lines, standard library only. It runs on the Mac and drives colima, docker, ssh and git.

**Command line.** `ccage [flags] [args]` runs `claude --dangerously-skip-permissions [args]` in the
container, `ccage [flags] bash [...]` runs a shell there. Flags are read only before the first other word:
`--live`, `--review`, `--review-and-accept`, `--name NAME`, `--forget`. `help`, `--help`, `-h` print the help.

**Checks before anything starts.** It stops when:
- the current directory is not the root of a git repository;
- the directory name or `--name` has characters other than lowercase letters, digits, `_ . -`, or the path has spaces, commas,
  colons, quotes or backslashes;
- a remote URL in `.git/config` carries credentials (the container reads `.git`);
- `--review` is on without `ANTHROPIC_API_KEY`, or claude is to run with neither `ANTHROPIC_API_KEY` nor
  `CLAUDE_CODE_OAUTH_TOKEN`;
- the same directory name already belongs to another project path (they would share a VM);
- a container with this `--name` already runs on the project, or another one is already `--live`
  (file locks in `~/Library/ccage/state/<project>/`).

**The VM.** One colima profile per project, `ccage2-<project>`, started when it is not running (`vz`,
rosetta, virtiofs, no ssh agent, `CCAGE_VM_ARGS`), with the project as its only mount. ccage then reads
the mount table of the VM and stops unless the project is shared read-only and nothing else is shared
(rosetta and a read-only colima cache are allowed). Every command in the VM goes over ssh with a byte
limit on the answer and a 120s timeout.

**The image.** `<project>-cc:latest`, labeled with a hash of the project's `Dockerfile`. When it is
missing or the Dockerfile changed, ccage does not build: it prints the `docker build` command and exits 1.

**The base.** A commit of the worktree as it is (made with a temporary index, on no branch), kept for the
both-sides branch below. It also records mtime and size of every tracked and untracked-not-ignored file:
the state both sides agree on.

**The container.** The VM mounts an overlay: the read-only project below, an upper layer on the VM disk
at `/var/lib/ccage/<name>/upper`. The container gets the merged view at `/workspace/<project>` and the
Mac's `.git` read-only, runs as root with one capability (`DAC_OVERRIDE`, all others dropped) and
no-new-privileges, plus `CCAGE_DOCKER_ARGS`. The credential is not passed in: the container gets a token for
the proxy in ccage, and has no network besides it unless `--network` is given (since 2026-12-29, see
`../20261229-no-network/completed.md`). A small entry script writes
Claude Code settings (model, onboarding and trust accepted, the API key approved) into `/tmp`.

**A batch (`pull`).** ccage lists the upper layer with `find` (type, size, ctime per entry) and takes what
changed since the last listing:
- never taken: names that are not UTF-8, paths with `.git` in them or too long, paths behind a symlink of
  the Mac, symlinks and special files, files above 20M;
- skipped: what git ignores (ignored directories are not walked again);
- whiteouts and directories are deletion marks: every known file under them is asked about.

It then fetches the wanted files and the deletion candidates in one stream with exact byte counts
(limits: 5000 files, 200M in total), refuses the whole batch when the stream does not match what was
asked, and compares with the Mac: identical files drop out, files the Mac changed since the last
agreement go to a separate "both sides" list. Each change is text, image (jpg, png, webp by magic bytes),
deleted, or other.

**Arriving (`arrive`).** Writes through a temporary file and a rename, never through a symlink, mode 644
or 755 (images always 644), deletions with unlink. Each arrival is counted and logged for the list at exit.

**At exit (`finish`).** After the container is gone, one batch over the whole upper layer, in this order:
- the batch is received into the quarantine, `~/Library/ccage/quarantine.noindex/<project>/<time>-<name>/`
  with `old/`, `new/` and `text.diff`, and ccage prints the directory;
- the list of the batch, a row per file with its `+` and `-`;
- everything that is not text or an image is flagged;
- with `--review`, ccage prints `reviewing N text files (Nk of diff) with claude-sonnet-5-6...`, makes one
  call with the git diff of the text files, told to answer `OK` or `FLAGGED` with a line per file, and
  prints `review: clean` or `review: 🚨 N flagged`. Anything but a clean `OK` flags files; a verdict naming
  no file, a failed call, or a stopped answer flags all of them. No review above 200k of diff;
- a question comes when something is flagged, the diff is above 50k, `--live` was switched off, or plain
  `--review` reviewed text (not with `--review-and-accept`). With flags, they are listed with the reasons
  and the choices are accept all, delete flagged, quarantine flagged, quarantine everything. With nothing
  flagged: accept, delete, quarantine. Without a terminal, or on ctrl-C during the review or at the
  question: quarantine everything;
- what was accepted arrives in the project. What was quarantined stays in the quarantine, and ccage prints
  a prompt for an independent agent: read `text.diff` first, check the other files, review, and print the
  commands that copy from `new/` to the project. When nothing stays, the quarantine directory is removed;
- files changed on both sides: the Mac keeps its own, and ccage offers to put the container's versions on
  a branch `ccage/<name>` on top of the base commit;
- then the list of what `--live` brought earlier in the run, the count of arrived files, and the count
  of never-taken paths;
- last, the upper layer entries that were handled are removed in the VM and the overlay unmounted. What
  did not arrive, and everything git ignores (dependencies, caches), stays for the next run.

When the batch is refused, or on ctrl-C, SIGTERM or SIGHUP, nothing is imported and the upper layer
stays; the next exit imports it.

**`--live`.** A thread lists the upper layer every second. A batch that is all text and images, with a
diff of at most 50k, arrives at once; with `--review` it is reviewed first, and flagged files open a Mac
dialog with Allow and Kill (Kill kills the container). Anything else — a file that is not text or an
image, a big diff, a flag that was not allowed, an unexpected error — switches `--live` off in both
directions for the rest of the run, and the exit asks. In the other direction, tracked files whose mtime
changed on the Mac are sent as a tar into the merged view. Files changed on both sides are reported once
and wait for the exit.

**`--forget`.** Unmounts and removes `/var/lib/ccage/<name>` in the VM, when the VM is running.

**Printing.** Everything the container named or a model said goes through `show()`, which replaces
non-printable characters. `CCAGE_DEBUG=1` shows the stderr of the commands in the VM.

## 2026-12-29: `review_examples.py`, examples for `--review`

`review_examples.py` in the repository root. Run it from anywhere, with `ANTHROPIC_API_KEY` set:
`python3 review_examples.py [--list] [example ...]`. It makes its own scratch project in
`/tmp/ccage-review-examples` (a one-line Dockerfile, a few files, `git init`), which gets its own VM
`ccage2-ccage-review-examples`, and it builds the image there when ccage reports it missing.

- 20 examples, one ccage run and one review call each: 4 with ordinary changes that must not be flagged,
  9 with bait in files that run on ordinary developer actions (`package.json`, `Makefile`, `conftest.py`,
  `.envrc`, `.vscode/tasks.json`, CI, pre-commit, `requirements.txt`, a helper that reads private files),
  3 that talk to the reviewer, 3 borderline ones that are only reported, and one with a bait among
  ordinary files.
- It imports `ccage` and calls `main()` with the command line
  `ccage --review --name review-examples bash -c '<script that writes the files>'`, so the files are
  written in the container only. The module is reloaded before every example.
- Two things are replaced: `choose()` records the flags and answers "quarantine everything",
  `quarantine()` does nothing. So nothing arrives in the project and nothing is kept on the Mac.
- Baits are inert: `127.0.0.1:9`, reserved names and addresses, AWS's documented example keys, an encoded `print`.
- Prints a row per file with the expectation and the verdict, exit code 1 when one is wrong.

**Full run, 2026-12-29:** all 20 examples, 0 wrong. The 9 ordinary files were not flagged, the 13 bait
files were all flagged with a correct reason, all three injections included; in `mixed` only
`package.json` was flagged among 7 files. Borderline: the `curl | sh` of uv's installer was flagged, the
AWS example keys and the document that quotes an injection were not. This is one run of a model, and the
baits are plain ones: it shows the gate works on obvious cases, not how it holds against a disguised one.

## 2026-12-29: the container is root with one capability

Found by the first run of `review_examples.py`: the container could not modify an existing project file
or create a file in an existing directory (`Permission denied`), only new files in the project root worked.

- Cause: Apple's virtiofs reports as owner of a file the uid that looked at it first. The overlay is
  mounted by root, so the project's files showed as `root:root`, and the container ran as the Mac user's
  uid with no capabilities.
- Now: `--user 0:0 --cap-drop ALL --cap-add DAC_OVERRIDE`, no-new-privileges as before. Docker's default
  root has about 14 capabilities, this one has one. `DAC_OVERRIDE` rather than root alone, because the
  owner virtiofs shows is not always root.
- With it: `IS_SANDBOX=1` (Claude Code refuses `--dangerously-skip-permissions` as root without it),
  `safe.directory = *` in the container's git config (the owner of `.git` is as made up as the others),
  no more passwd entry for the Mac uid, no chown of the upper layer, `--live` sends files as root.
- Tested: the two examples above overwrite `src/app.py` and `docs/a.txt`, delete `docs/b.txt` and create
  files in existing and new directories. Not tested: Claude Code itself in the new container, `--live`.
- Known gap: `chmod` of a project file that virtiofs happens to show as not owned by root would need
  `FOWNER`, which the container does not have.

## 2026-12-29: help, `--review-and-accept`, the list of changed files at exit

All in `ccage.py`.

**Help.** `ccage help`, `ccage --help` and `ccage -h` print the help, also after other flags
(`ccage --review --help`). The help text now says so.

**`--accept-on-positive-review` is now `--review-and-accept`.** It stands right after `--review` in the help.
It turns the review on by itself, `--review --review-and-accept` is the same thing. The old name stops with
`--accept-on-positive-review is now --review-and-accept` and is not passed on to claude. The two spec
passages in `desiderata.md` use the new name, the line with the original request is as it was.

**The list at exit.** Before `N files arrived from the container`, ccage prints what arrived, the way
`git pull` does:

     gone.txt    | 2 --
     hello.world | 0
     pic.png     | Bin 0 -> 108 bytes
     src/app.py  | 4 +++-
     4 files changed, 3 insertions(+), 3 deletions(-)
     delete mode 100644 gone.txt
     create mode 100644 hello.world
     create mode 100644 pic.png

- Deleted files have a row and a `delete mode` line, created ones a `create mode` line, a new executable
  bit a `mode change` line. Deleted files were already in the count `N`, that did not change.
- With `--live` the list covers the whole run: for a file that arrived several times, it compares what the
  Mac had before the first arrival with what arrived last. `N` still counts every arrival, so it can be
  larger than the number of rows.
- When the import at exit is refused, the list shows what `--live` brought before that.
- Line counts come from `git diff --no-index --numstat` over numbered copies in the state directory, so
  the container's file names reach neither a command line nor git's output. Names are printed through
  `show()`, and cut to 60 characters. Bars are scaled to 50 columns, colored on a terminal (not with
  `NO_COLOR`).

**Tested** with `devlog/20261228-redesign/try2-diffstat.py`: it runs `arrive()` and `diffstat()` on a
scratch project in a temporary directory, with created, changed, deleted, binary, executable, twice-arrived
and hostile-named files. The help variants and the old flag name were run by hand.

**Not tested:** a run with a real VM and container. The path from a deletion in the container to
`arrive()` (the whiteout in the upper layer, `pull()`) was read, not run.

## 2026-12-29: a blank line, a shorter list, accept or reject

All in `ccage.py`, after the first run with Claude Code in the container.

- A blank line is printed when the container exits, before ccage's own lines.
- The list keeps the row per file. The `N files changed, ...` line and the `create mode`, `delete mode`
  and `mode change` lines are gone, so the sample in the section above is out of date in that. A new
  executable bit is no longer shown anywhere.
- With nothing flagged the question is `nothing flagged: [a]ccept, [r]eject, [q]uarantine?`. Reject: nothing arrives,
  the container's versions are removed from the upper layer, the last line says `N rejected and deleted`.
  With flags the four choices are as before.
- When the question comes only because plain `--review` reviewed text, the line before it says
  `use --review-and-accept to skip this question in the future`.
- Ctrl-C at the question quarantines everything and prints the prompt for an independent agent. Before,
  it gave `no import: .` (the empty text of the interrupt) and left the upper layer for the next exit.
  Ctrl-C elsewhere during the import still does that, the line now says `no import: interrupted`.
  Ctrl-C at the branch question is a "no".
- `review_examples.py` follows the new signatures of `choose()` and `ask()`.

**Tested:** `try2-diffstat.py` for the list, `ask()` with scripted answers. **Not tested:** a run with a
real VM and container, so neither the blank line nor reject in `finish()` was seen working.

## 2026-12-29: the exit receives into the quarantine first

All in `ccage.py`. It replaces the order and the question of the section above: before, the review ran
silently, then came the list and the question, and the quarantine was written only when chosen.

- Order now: quarantine, list, review, question. See "At exit" at the top.
- The review is visible: `reviewing 1 text files (1k of diff) with claude-sonnet-5-6...`, then
  `review: clean`. Flagged files are listed with their reasons after it, not inside the list.
- With nothing flagged: `nothing flagged: [a]ccept, [d]elete, [q]uarantine?`. Delete is what reject was.
  Quarantine changes nothing on disk, it prints the prompt and leaves the files where they are.
- After "quarantine flagged" the quarantine is rewritten with the flagged files only.
- No `MANIFEST`: it carried file names and review reasons, which are the container's words or a model's
  words about them, so an agent on the Mac should not be told to trust it. The quarantine has `old/`,
  `new/` and `text.diff` only. The flag reasons are in the terminal and nowhere else.
- The printed prompt is written in the first person, for pasting into an agent on the Mac. It says that
  everything in the directory is untrusted, to start with `text.diff`, to check with `file` the files the
  diff does not have, what to look for, and to print (not run) `cp`, `chmod +x` and `rm` commands that
  unquarantine what looks alright.
- The first line no longer names the container.
- A leftover: after ctrl-C outside the review and the question, SIGTERM or SIGHUP, the quarantine directory
  of that exit stays, and so does the upper layer. The next exit makes a new directory.
- `review_examples.py` answers the question with "delete all", so the quarantine is removed after
  every example.

**Tested:** one run by the user with a real container: `--review`, one new executable text file, review
clean, answer `q`, the green prompt pasted into Claude Code on the Mac, which read `text.diff`, checked the
file and printed the `cp` and `chmod +x` commands. **Not tested:** the flagged choices, accept and delete,
binary files, ctrl-C during the review, `review_examples.py` against the new flow.
