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
Mac's `.git` read-only, runs as the Mac user's uid, with all capabilities dropped and no-new-privileges,
plus `CCAGE_DOCKER_ARGS`. Only the two credential variables are passed in. A small entry script writes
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

**At exit (`finish`).** After the container is gone, one batch over the whole upper layer:
- everything that is not text or an image is flagged;
- with `--review`, one call to `claude-sonnet-5-6` with the git diff of the text files, told to answer `OK`
  or `FLAGGED` with a line per file. Anything but a clean `OK` flags files; a verdict naming no file, a
  failed call, or a stopped answer flags all of them. No review above 200k of diff;
- a question comes when something is flagged, the diff is above 50k, `--live` was switched off, or plain
  `--review` reviewed text (not with `--review-and-accept`): accept all, delete flagged, quarantine
  flagged, quarantine everything. Without a terminal: quarantine everything;
- the quarantine is `~/Library/ccage/quarantine.noindex/<project>/<time>-<name>/` with `old/`, `new/`,
  `text.diff`, a `MANIFEST`, and a printed prompt for an independent agent;
- files changed on both sides: the Mac keeps its own, and ccage offers to put the container's versions on
  a branch `ccage/<name>` on top of the base commit;
- then the git-style list of what arrived, the count, and the count of never-taken paths;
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
