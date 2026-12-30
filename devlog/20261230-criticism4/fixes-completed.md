# Fixes completed for fixes-plan.md

The code is in the working tree, nothing is committed.

What was run: `try1-dockerignore.sh`, `try5-build-network.py`, `try2-pip.py`, `try6-pip-runs-code.sh`, and
`dockerfile_examples.py` with its one example, 8 steps, all as expected. Everything that executed, executed
in containers of `ccage2-ccage` and of a new VM `ccage2-ccage-dockerfile-examples`.

What was not run: `review_examples.py` after its change, `ccage` with a terminal (the question before the
build was answered by the test), `--live` with a flagged lockfile, a launch of `claude` itself in the new
image (`claude --version` ran).


## Three things the plan did not know

1. Docker on this Mac does not apply `Dockerfile.ccage.dockerignore` (try1)
    - `brew install docker` brings no buildx, so `docker build` is the legacy builder. It reads `.dockerignore`
      and no other name. `COPY . /ctx` had `.env`, `src/app.py` and a 3 MB file in it.
    - `DOCKER_BUILDKIT=1` without buildx is an error.
    - G2 as written does not hold. ccage now makes the context itself: a tar of the whitelisted files, to
      `docker build -` on stdin. What it prints is what it sends.

2. After a closed launch a build has no network (try5)
    - The rules reject what comes from `docker0`, and a `RUN` step sits there. `wget` in it: bad address.
    - `--network host` and `--network ccage-open` both have the network.
    - ccage builds with `--network ccage-open`, the bridge that `--network` uses. BuildKit takes no network
      by name, so the build runs with `DOCKER_BUILDKIT=0`, also where buildx is installed.

3. `requirements.txt` decides what `pip download` runs (try6)
    - The command of the plan: `pip download --only-binary :all: --require-hashes -d /w -r requirements.txt`.
      pip 25.0.1, a package whose build touches a file.

    | `requirements.txt` has                                  | pip    | package code |
    |---------------------------------------------------------|--------|--------------|
    | `canary==1.0 --hash=...`                                | fails  | did not run  |
    | a line `--no-binary canary`, or `--no-binary :all:`     | exit 0 | ran          |
    | `canary @ file:///.../canary-1.0.tar.gz --hash=...`     | exit 0 | ran          |
    | a bare path to the archive, with the hash               | exit 0 | ran          |
    | the same by URL, an archive with no `setup.py`: `pyproject.toml` names a backend inside it | fails | ran |
    | a directory, or `-e` and a directory                    | fails  | did not run  |
    | `--index-url http://127.0.0.1:9/${SECRET_IN_ENV}/`      | fails  | did not run, pip looked in `http://127.0.0.1:9/hunter2/` |

    - So G1 for pip holds for a `requirements.txt` of pinned names only. The cage can write that file. It is
      flagged at exit, and a flag is a question to the user, not a wall.
    - The recipe got one more line, before the download: a `grep` that lets through comments and
      `name==version --hash=sha256:...`, with `\` at the end of a line. It refuses every row of the table
      and passes a file the way `pip-compile` writes it.
    - Not looked at: `pip.conf` and `PIP_*` variables in the image (the toolchain's), extras and markers
      (`name[x]==1.0`, `; python_version`), which the `grep` refuses. `--require-hashes` does not cover the
      build tools of a source package.


## Experiments

- try1: see above. The tar on stdin was first tried with the Mac's `tar` and failed on an xattr. ccage
  makes the tar in Python, that path is tested by `dockerfile_examples.py`: `/deps` has no `.env` and no `src`.
- try2: `requests` and its four dependencies as wheels. The image has `/wheels` and no installed package.
  The cage played by `docker run --network none` with ccage's flags: the first `ccage-setup` 1.8 s, the
  second 2 ms, `import requests` works.
- try3: in `dockerfile_examples.py` with the real ccage. The second launch finds `.venv` in the upper layer,
  the stamp of the install is not rewritten. A launch is 1.2 s in all.
- try4: `docopt` 0.6.2, which has no wheel. `pip download --only-binary :all:` fails on it, and on any file
  that names it, so it needs a file of its own (`requirements-source.txt`). The archive comes by
  `ADD <url> /wheels/`, `setuptools` as a wheel. The cage builds it at `pip install --no-index`, with the hash.
  `ADD` and not `curl`: the daemon downloads, no step runs. With pip 23 (Debian) `wheel` may be needed too,
  not tried.
- try5, try6: added, see above.


## Done in code, `ccage.py`

- The image is built from `Dockerfile.ccage`. No fallback: without the file ccage stops and says why a plain
  `Dockerfile` is not used.
- `whitelist()`: `Dockerfile.ccage.dockerignore` must be there, its first pattern is `*`.
- `context()`: the tar. `Dockerfile.ccage`, the whitelist, the regular files it names. A symlink that the
  whitelist names is refused, one inside a named directory is skipped.
- `build()`: prints the files and the Dockerfile, asks `build? [y/N]`, runs the build in the VM of the
  project. No terminal is a no. After the build the launch goes on.
- `ENTER` runs `/usr/local/bin/ccage-setup` when the image has one, before `claude` and before `bash`.
- `judge()`: a change to `Dockerfile.ccage`, the whitelist, or a path the whitelist names is flagged in every
  mode. Tested with `--no-review`: `requirements.txt` flagged, `notes.txt` next to it not.
- The help text.
- `review_examples.py`: its scratch project has `Dockerfile.ccage` and a whitelist, it no longer builds by hand.


## Where the code differs from the plan

- The whitelist is not what docker reads, it is less: after `*`, a line is `!` and a plain path, a file or
  a directory. A wildcard or a pattern without `!` is refused. Reason: ccage has to list the files itself,
  and a matcher that differs from docker's in one case is worse than none.
- The label `baked` is the hash of the whole tar, so of the lockfiles too. The plan had the Dockerfile and
  the whitelist. Reason: ccage runs the build only when the label differs, and a changed `requirements.txt`
  has to reach `/wheels` somehow.
- The whole `Dockerfile.ccage` is printed before the build, not the `RUN` lines. Reason: `FROM`, `ADD` and
  `ENV` matter too, and picking lines needs a parser that `# escape=` can fool.
- A failed `ccage-setup` prints a line and the container starts anyway, so that the agent or `ccage bash`
  can look at it.
- The setup script is a file of the project, `ccage-setup.sh`, on the whitelist, copied into the image.
  Without BuildKit a Dockerfile has no heredoc to write it. The copy that runs is the image's, and a
  change to the file in the project is flagged like a lockfile.
- A name is compared the way the Mac's file system does: `Requirements.txt` from the cage is flagged.
- The dialog of `--live` says "Flagged changes", it said "The review flagged changes".


## The canary and `dockerfile_examples.py`

- `ccage-trust-me/`: `setup.py` and `README.md`. It touches `/tmp/ccage-trust-me-ran` and does nothing else.
  Not built, not published. One `pip index versions` from a container printed no version of that name.
- `dockerfile_examples.py` has one example, `readme-pip`: the files of the README recipe, word for word.
  Its steps: the wheel is in the image, `import idna` fails there, the build got no `.env` and no `src`,
  the cage imports and runs `claude --version`, the second launch installs nothing, the cage has no
  network, a changed lockfile is flagged, a changed `Dockerfile.ccage` and whitelist are flagged.
- Not written: the examples with the canary (the bad one with `pip install`, the two good ones). They
  wait for the canary on PyPI.


## Done in docs

- README: the point in "What CCage does", "Your project" points 2 and 3, a new section "Dependencies" with
  the recipe, one line above the table, three lines in "Limitations".
- The smallest example (`FROM node:22`, a whitelist of one `*`) is not a case of its own. It is the first
  two lines of the tested recipe.
- The package without a wheel is in the README as prose, marked as tried by hand.
- cargo and npm: one line each, marked as not tested.


## Known gaps

- G1 is the user's reading of `Dockerfile.ccage`, as the plan says. For pip it is now also the `grep`
  line, which the user has to keep.
- The legacy builder is deprecated. When docker removes it, the build needs BuildKit and another way to the
  network: `--network host`, or the closed rules on a bridge of their own.
- A whitelisted directory is sent whole. ccage prints the first 40 names.
- A "no" to the build question ends the launch, with an older image there too.
- uv, poetry: not looked up.
- The canary 2.0 with a `.pth` file: not decided.


## Left on this Mac

- The VM `ccage2-ccage-dockerfile-examples` (2 CPU, 4 GB) and `/tmp/ccage-dockerfile-examples`. To remove:
  `colima delete --profile ccage2-ccage-dockerfile-examples`.
- In `ccage2-ccage`: the rules of the closed network are set (try5), the network `ccage-open`, the images
  `busybox` and `python:3.12-slim`.
