# Report: not much is safe to take into the project

Plan: `not-much-is-safe-plan.md`. All of it is in the code. It was checked offline only, see "Not tested".


## What changed

A change from the container now arrives in the project by itself only when three things agree: its file
type is in `Dockerfile.ccage.accept`, the review did not flag it, and the review did not say a tool on the
Mac runs it by itself. At exit one file that fails this holds all of them, and the user chooses where they
wait: quarantine, a branch, or delete. No answer copies them into the project. `--accept` is gone.

- **The list**, `ccage_pull.py`: `pull_accept()` reads the file into `S.accept`, `pull_listed()` decides for
  one path, every item of a batch gets `it.auto`. Matching is on the file name, case folded. `!` lines win.
  Images are on the list by themselves. The file is in `MAC_ONLY`, never taken from the container.
- **The review**, `ccage_review.py` and `prompt_review.txt`: a structured answer (`SCHEMA`, sent as
  `output_config.format`), per file `summary`, `attack`, `runs`. `review_judge()` returns one object with
  `flags`, `held`, `notes`, `big`. An answer that is not that JSON, or lacks a file, is a flag.
- **The exit**, `_finish()` in `ccage_cli.py`: quarantine, review, then `_diffstat()` with the summaries
  and a 🚨 or ✋ per file, then copy or `cli_ask()`. `_whole()` adds what `--live` already copied, so the
  quarantine and the branch show the whole run. `_branch()` makes one commit on the base of the run,
  `_instruct()` prints the prompt for either place.
- **`--live`**, `_batch()` in `ccage_live.py`: reviews and copies only listed files, held ones wait
  (`S.held`), a flag turns live off.
- **Generation**, `ccage_image.py` and `prompt_write_dockerfile.txt`: the model call that writes
  `Dockerfile.ccage` writes the list too, an existing list is kept.
- **Start**, `main()`: one line says what will be copied, when, and whether anybody reads it. Without the
  file it prints an example.
- **README**: Restricted Mode with the link, new "Usage", the table without `--accept`, new limitations.


## Where I left the plan

- Any name that starts with a dot is off the list, not only a directory: `*.js` would match `.eslintrc.js`.
- The dialog of `--live` on a flagged batch had "Allow", which copied flagged files. It is "Go on" now: the
  container continues, nothing is copied. The plan says a flagged review has no accept.
- Delete is offered after a flagged review too.
- A file changed on both sides is marked ✋ and forces the question. In the quarantine the agent's `cp`
  would replace the user's version, only the branch merges. The README says so.
- Without the list file images still arrive, and ccage prints an example list at start. It does not stop.
- What the review said in `--live` (flag or held) stays said at exit, even when the exit review differs.


## Not tested

`mac-test-offline.py` checks the list, the parsing of a given review answer, the list of files as printed,
`_whole()`, the branch in a scratch repository, and prints both prompts. 0 failed.

Nothing ran in a VM and no model was called. Open:

- that the API takes `output_config.format` with this schema together with `effort`, and that Sonnet's
  `runs` answers are sensible: tests that discovery imports may hold back every test file,
- the generating call with the third file, and what list it writes for a real project,
- a whole run: exit with and without the question, `--live` with a held file, the dialog,
- `review_examples.py`: it now captures the flags from `review_judge` and answers the question with delete,
- the VS Code link in the README was not opened.
