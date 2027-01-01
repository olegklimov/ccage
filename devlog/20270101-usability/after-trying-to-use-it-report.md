# Report: after trying to use it

Plan: `after-trying-to-use-it-plan.md`, with the user's four answers in it. The code is written and checked
offline. Nothing ran in a VM and no model was called, see "Not tested".


## What changed

- **One decision per file**, `pull_why()` in `ccage_pull.py`, replaces `pull_listed()`. Every item of a batch
  has `it.why`: empty when `Dockerfile.ccage.accept` takes the file, else the reason in plain words. First
  match wins: "a dot-file", "a Dockerfile", "a binary file", "excluded by a ! line", "not in
  Dockerfile.ccage.accept" (`OFF_LIST`), "an image above 7.5M". `MAC_ONLY` is gone: `Dockerfile.ccage` and its
  two lists go to the quarantine like any `Dockerfile*`. `CLAUDE.md` and `AGENTS.md` are normal `.md` files.
  An image loses its executable bit there, so the branch agrees with the project.
- **The review**, `ccage_review.py`: a binary file is no longer a flag. `_look()` is one model call per image
  that is on the list, prompt in `prompt_review_image.txt`. A failed call is a flag. More than `MAX_IMAGES`
  (10) images at once: no call, all of them held. `review_judge()` keeps its shape: `flags` is ❌, `held` is ✋.
- **The list at exit**, `_diffstat()` and `_finish()` in `ccage_cli.py`: ❌ only from the review, ✋ for
  `it.why`, for `held` and for a file changed on both sides, ✅ for the rest the review read. The hint to edit
  the list names only `OFF_LIST` files.
- **`--live`**, `_batch()` in `ccage_live.py`: a batch arrives whole or `--live` stops. A file with `it.why`
  stops it without a model call. `_popup()` is a dialog with one button that nobody waits for, the dialog
  with "Kill" stays for a flag.
- **Generation**: `ACCEPT_IMAGES` in `ccage_pull.py` is appended by `image_generate()` when the model left
  it out, the same lines are in `prompt_write_dockerfile.txt` and in the example printed at start.
- **Texts**: `CCAGE_AGENT.md`, README ("What CCage does", the example, `--live`, two limitations), `ccage help`.


## Where I left the plan

- The network sentence of `CCAGE_AGENT.md` is as the user wrote it (answer 1).
- No special reason for the two lists of ccage, they say "a Dockerfile" (answer 2).
- The popup is a dialog, not a notification: a notification of `osascript` can be switched off by the user
  and then nothing shows.


## Not tested

`mac-test-offline.py` here: the decision for 20 paths, the review with given answers (text, a good image, an
image with instructions, one the API refuses, 11 images, `--no-review`), the list as printed, five batches
of `--live`. 0 failed.

Open, all need the VM and an API key:

- the image call itself: that the API takes an image block with `output_config.format`, and what Sonnet
  says about a real screenshot and a picture with instructions in it,
- a whole run with a zip, a `Dockerfile`, a dot-file, and `--live` with the popup,
- `review_examples.py` and `devlog/20261231-docker-build/mac-test-cage.py`: the second one expects that edits
  of `Dockerfile.ccage` in the cage are "never taken", now they reach the question at exit,
- `devlog/20261231-live/mac-test-offline.py` calls `pull_listed()`, it is a trace of the old code.
