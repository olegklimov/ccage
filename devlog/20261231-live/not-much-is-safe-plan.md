# Not much is safe to take into the project

The README now says "the review catches it, you look". You do not look. At the exit question you see file
names and line counts, the content is in a directory no git tool can diff. You press `a` on the word of
one model call, and read the change later as `git diff`, when it is already in the project.

This plan makes the default honest: a short list of file types arrives by itself, everything else goes
where a human or an independent agent can read it first.


## What is unsafe and why

The project directory is where programs on the Mac pick files up and run them, without you starting anything:

- Editor configuration: `.vscode/tasks.json` runs a task when the folder opens, settings can replace the shell.
- Language tooling: rust-analyzer runs `build.rs`, ESLint executes its `.js` config, test discovery imports test files.
- Whatever you left running: a compiler in watch mode, a dev server with hot reload, a test watcher.
- Agent instructions: `CLAUDE.md`, `AGENTS.md`, `.claude/` steer the next agent you start on the Mac.
- Build and package files: `Makefile`, `package.json`, CI steps, run at the next build.

There is no complete list of such files, so a list of forbidden paths does not work. A list of allowed file
types is finite and belongs to the user, but it does not close the problem either: `*.rs` matches `build.rs`.

Three things together, none complete alone:

- **The Mac edits, the cage runs.** Nothing on the Mac builds, imports or tests the project. The same tools
  also run the project's libraries outside the cage, so this is a condition of ccage, with or without the
  list. ccage cannot check it, the README asks for it.
- **The list**, with lines that take the known self-running files out of it.
- **The review** says which of the changed files a tool runs by itself, those wait for a reader.


## The list

A third file in the project root, `Dockerfile.ccage.accept`, next to the other two, never taken from the container:

```
# glob syntax, everything here accepted, everything !marked like this forces quarantine
*.rs
*.md
!build.rs
```

- A pattern matches the file name, at any depth.
- A `!` line wins over the others, wherever it stands. A file it matches is treated as not on the list.
- Images arrive too, as now, after the same checks. A `!` line holds an image as well.
- Never matching, whatever the list says: anything under a directory that starts with a dot, `CLAUDE.md`, `AGENTS.md`.
- The model call that writes the hosts list writes this one too. It sees the file names of the project, so
  the `!` lines are about this project's tooling. ccage has no list of such names in its code.


## The review

One model call as now, with a structured answer. Per changed file:

- Does the change look like an attack? As now. A yes is a flag.
- Does a tool run this file by itself: a build script, a tool's config, a test that discovery imports?
  A yes is not a flag, the file waits for a reader like a file that is not on the list.
- One line saying what changed in the file, for the list of files the user sees.

An answer that does not parse flags everything, as now. The summary is a model's words about text the
container wrote: it can be wrong, and it can be talked into.


## `--live`

The list is the only realistic way to have it. Files on the list arrive as they are written, after the
review of the batch. A file that is not on the list, or that the review says runs by itself, waits for the
exit, and live mode goes on. A batch the review flagged turns live mode off, as now.


## Regular exit

1. The model review.
2. The list of changed files, one line per file: the line counts the way git pull prints them, and the
   review's summary of the change. Without a review, the counts alone.
3. Then question: quarantine, a branch, or delete, unless all files are in .accept, the review is clean
   and names no file that runs by itself, then it just copies them.

The quarantine is the directory outside the project, as now. The branch is new: the container's changes as
a commit on `ccage/<name>` in the user's repository, the working tree is not touched. Git objects do not
run. The user reads it with `git diff`, ccage prints the command.

Both come with a prompt for an independent agent on the Mac, two texts that are mostly the same. My guess
is the user's: the quarantine is a bit better for an agent, the files are already unpacked there, and the
branch is better for a human with git tools.


## README

- ccage needs Restricted Mode in VS Code, with a link to the VS Code doc
  (https://code.visualstudio.com/docs/editing/workspaces/workspace-trust). For any other editor: "talk to
  your favorite agent about what your editor will automatically run".
- "Limitations": a file on the list is code. It arrives on the word of one model call, and runs on the Mac
  when the editor's tooling, a watcher or you run the project.
- The table loses the `--accept` row. Its default row is true for a Mac that does not run the project.


## What goes away

- `--accept`: the list decides what arrives without a question.
- `[a]ccept all` at the question for files that are not on the list. They arrive from the quarantine by
  the commands the independent agent prints, or from the branch by git.
- The separate branch for a file changed on both sides: it is the same branch now.
- The list of changed files before the review: it is printed after, with the summaries.


## Decided, say if not

- The file name `Dockerfile.ccage.accept`, generated together with the others.
- At exit, when some files are on the list and some are not: all stay on quarantine/branch.
- At exit and `--live` safe files are already copied, keep quarantine/branch complete with already copied files, for agent to review the entire thing.
- A flagged review: no option to accept, only quarantine or branch.
- Without a review (`--no-review`, probably because no API key): the list still decides, nobody read the
  content and nobody asked whether a tool runs it. The README says so.
- "Forces quarantine" in the comment of the list means the question at exit: quarantine, a branch, or delete.


## Todo

- [x] `Dockerfile.ccage.accept`: generate it with its comment, never take it from the container, the fixed exclusions, `!` lines -- DONE checked offline, the generating model call was not run. Any name that starts with a dot is excluded, not only directories
- [x] review: structured answer, the second question, a summary per file -- DONE parsing checked offline with a given answer, no real model call yet
- [x] exit: review first, then the list of files with summaries, then copy or the question -- DONE not run in a VM
- [x] `--live`: listed files arrive, the rest and the self-running ones wait for the exit -- DONE not run in a VM. The dialog on a flag lost "Allow"
- [x] the branch `ccage/<name>` as a second place to hold changes, with its prompt -- DONE checked in a scratch repository
- [x] remove `--accept` and the both-sides branch -- DONE a file changed on both sides forces the question
- [x] README: Restricted Mode with the link, the table, "Limitations" -- DONE the link was not opened
- [x] `not-much-is-safe-report.md` -- DONE
