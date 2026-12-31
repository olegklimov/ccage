# The code split, 2026-12-31

`ccage.py` (1184 lines, one file) became seven flat modules and two prompt files. No behaviour changed: code
was moved and renamed, nothing was dropped. The list of what could be dropped is at the bottom, not done.

## The modules

Each imports only from the ones above it, so there is no import cycle and `python3 ccage_cli.py` works
from a clone as well as the installed `ccage`.

| file | lines | what is in it | called from outside |
|---|---|---|---|
| `ccage_base.py` | 86 | `S` (the state of one run), the limits, `Refused`, `say` `die` `show` `count`, `git`, `stamp`, `lock`, `prompt` | all of it |
| `ccage_vm_ops.py` | 232 | the `VM_*` shell scripts, running them over ssh, the wall, the start of the VM | `vm`, `vm_listing`, `vm_parse`, `vm_wall`, `vm_refused`, `vm_start` |
| `ccage_pull.py` | 141 | one batch from the upper layer, the paths never taken, writing into the project | `pull_batch`, `pull_arrive`, `pull_linked` |
| `ccage_review.py` | 91 | old/ and new/ with their diff, the model call, the verdict | `review_stage`, `review_model`, `review_judge`, `MODEL` |
| `ccage_live.py` | 83 | `--live`: the thread, the dialog, Mac to container | `live_loop` |
| `ccage_image.py` | 122 | `Dockerfile.ccage`, the hosts, the build | `image_hosts`, `image_generate`, `image_build`, `image_confirm` |
| `ccage_cli.py` | 452 | the help text, the list at exit, the choice, the quarantine, the branch, `main` | `main`, `cli_choose`, `cli_ask` |
| `ccage_proxy.py` | 185 | not touched | `Proxy`, `told` |

`prompt_review.txt` is the review prompt. `prompt_write_dockerfile.txt` is the part of the Dockerfile prompt
that the model call and the prompt for an agent share, their two endings stay in `ccage_image.py`.
Both are read by `prompt()` in `ccage_base.py`, from the directory of the modules.

## Names

snake_case. A function that another file calls starts with the prefix of its module (`vm_`, `pull_`,
`review_`, `live_`, `image_`, `cli_`), a function used in its own file only starts with `_`.
Two exceptions: `main`, and the vocabulary of `ccage_base.py` (`say`, `die`, `show`, `count`, `git`,
`stamp`, `lock`, `prompt`, `S`), which every file uses and which kept its short names.

Renamed: `listing` `parse` `wall` `refused` `start_vm` got `vm_`; `pull` is `pull_batch`, `arrive`
`pull_arrive`, `linked` `pull_linked`; `stage` `model` `judge` got `review_`; `hosts` `generate` `build`
`confirm` got `image_`; `choose` `ask` got `cli_`.

## pip

`pyproject.toml` moved from setuptools to hatchling: setuptools ships a data file only inside a package
directory, and a directory named `ccage` cannot exist next to the old bash launcher `ccage`. hatchling
puts `ccage_*.py` and `prompt_*.txt` into site-packages as they are, the command is `ccage = ccage_cli:main`.
README's Install section says `pip install` in place of the alias.

## Tests

`review_examples.py` and `devlog/20261231-docker-build/mac-test-cage.py` import `ccage_cli` and patch
`cli_choose`, `cli_ask`, `ccage_image.image_confirm`. For a fresh `S` they drop every `ccage_*` from
`sys.modules`, a reload of one module would keep the old `S` of `ccage_base`.

- `mac-test-same-text.py` here: the prompts, the `VM_*` scripts, `ENTER`, the help text and the limits are
  equal to the ones of the old `ccage.py`, 27 constants.
- `mac-test-cage.py wall`: PASS, the real VM, build, wall, pull and quarantine.
- `pip install` into a venv: `bin/ccage help` works from another directory, both prompts load from site-packages.
- pyflakes: clean on all modules.
- Not run: `--live`, and the review with a real model call (`review_examples.py`).

## Not done

- The old launcher is still tracked and nothing uses it: `ccage` (bash), `ccage-enter.sh`, `ccage-check.sh`,
  `CCAGE_AGENT.md`.
- What can be dropped without much loss, biggest first: `--live` (now all of `ccage_live.py`, plus `got`,
  `told`, `flags`, `ask`, `last`, `log`, `seen`, `prune` in `S`), `_branch`, `image_generate` with the model
  ending of the prompt, `_diffstat`, the four-way choice, `--name`, `--network`.
