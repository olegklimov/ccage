# Fixes plan for the-big-docker-build-problem.md

Read from `ccage.py`, the README and `devlog/20261229-no-network/colima-network.md`. Nothing here was run.


## The paradigm

The build downloads, the cage executes. The image holds a toolchain and a cache of downloaded packages.
The cage has a Dockerfile of its own, `Dockerfile.ccage`. It has no step that runs code from a dependency:
no compile, no install script, no `setup.py`. The build receives the lockfiles and no other file of the
project. The project's own `Dockerfile` and `.dockerignore` are not used and not touched.

A dependency runs for the first time in the cage, when a setup script or the agent installs from the cache.
There it has the whole project, no network, one capability, and every file it changes goes through the
review and the question. This is the place ccage was built to hold untrusted code in, so all untrusted code
goes there. The install goes into the project directory (`.venv`), which git ignores, so it stays in the VM
and is done once per cage.

pip is the package manager this plan tests. For cargo and npm the same shape is written down and not tested.


## Why it works

Malware needs three things in one place to do damage that the review cannot stop: its own code running,
the network, and the project. The build has the network. The cage has the project. With the paradigm,
dependency code runs in the cage only, so it never has the network.

### G1. No dependency code runs in the build

- The guarantee: a rogue dependency is a file in the image until the cage starts. It sends nothing, it
  does not talk to its model, it writes nothing into the image.
- Why it holds, pip: `pip download --only-binary :all: --require-hashes -d /wheels -r requirements.txt`
    - It saves wheel files and unpacks nothing.
    - `--only-binary :all:` refuses a source package. Without it `pip download` runs the package's build
      code to read its metadata.
    - `--require-hashes`: what is downloaded is what `requirements.txt` names.
- `pip install` in the build breaks G1, with wheels too
    - A source package runs `setup.py` or its build backend at install.
    - A wheel can carry a `.pth` file, and Python runs those at every start. The next step that starts
      Python, the next `pip` too, runs the dependency's code.
- In the cage: `python -m venv .venv`, then `.venv/bin/pip install --no-index --find-links /wheels -r requirements.txt`.
- A package without a wheel: the download fails, which is the safe direction. Then, per package:
    - fetch the archive with `curl` by URL and hash into `/wheels`, with the wheels of its build tools.
      The cage builds it at `pip install --no-index`. To test.
    - or install it in the toolchain layer, trusted like the base image.
- Not tested, the same shape:
    - cargo: `cargo fetch --locked` in the build, `cargo build --offline` in the cage.
    - npm: `npm ci --ignore-scripts` in the build with `ENV npm_config_cache=` at a fixed path (the home
      of the cage is `/tmp`), `npm ci --offline` in the cage.
    - uv, poetry: not looked up whether they have a download that runs nothing.
- Needed from code:
    - Nothing can enforce G1. ccage cannot tell a download from an execution in a Dockerfile. It shows the
      `RUN` lines before the build.
    - A place to run the install before `claude`. ccage replaces the entrypoint of the image with its own
      script (`ENTER`, `ccage.py:713`), so an `ENTRYPOINT` in the Dockerfile is ignored. `ENTER` runs
      `/usr/local/bin/ccage-setup` when the image has one. The Dockerfile writes that script.
    - The script is in the image and not in the project, where anything in the cage could rewrite it. It
      runs at every launch, so it has to be quick when nothing changed.
- Check later: the canary `ccage-trust-me` and `dockerfile_examples.py`, see the plan. No marker in the
  image after the build. The marker is there after the install in the cage.

### G2. The build receives the lockfiles and nothing else

- The guarantee: whatever runs in the build (the toolchain layer, or a dependency when G1 is broken by
  mistake) has the list of dependencies and no source, no `.env`, no history.
- Why it holds: `Dockerfile.ccage.dockerignore`, a whitelist. The docker client on the Mac applies it before
  anything is sent to the VM.

  ```
  # everything is ignored
  *
  # except
  !requirements.txt
  ```

    - The last line that matches wins, so `*` comes first.
    - A comment is a line that starts with `#`. A `#` after a pattern is part of the pattern.
    - The name ties it to `Dockerfile.ccage`. Other builds of the project keep their own `.dockerignore`.
- Needed from code: ccage builds with `-f Dockerfile.ccage`, and has no fallback to a plain `Dockerfile`:
  a production Dockerfile compiles. It refuses to build without the whitelist, whose first pattern must be
  `*`. It prints the files the whitelist lets through.
- Check later: a Dockerfile with `COPY . /ctx` built in the VM. `/ctx` has the whitelisted files only.

### G3. The build runs in the VM of the project

- The guarantee: the build is as far from the disk of the Mac as the cage is. An escape from a build step
  finds the project read-only and no other file of the Mac.
- Why it holds: the build command carries `--context colima-ccage2-<project>`. Every launch reads the mount
  table of that VM and refuses when it shares more.
- Needed from code: ccage runs the build itself. Today it prints the command, and a build typed by hand
  goes to the default VM, which shares the home directory.
- Check later: the mount check in `start_vm()` runs before the build too.

### Outside the guarantees

- The toolchain layer executes as root with the network: the base image, `apt install`, the install of
  Claude Code and the npm packages it depends on. Trusted like the base image. With G2 it has the lockfiles.
- A pip package without a wheel needs a decision per package, see G1.
- Malware in the cage reads the whole project and stays in `.venv` in the VM. It can plant a change, the
  review and the question decide.
- The install is repeated in a new cage: the first run, after `--forget` or `colima delete`, under another
  `--name`. Also every time when it goes outside the project directory, that is in the container's own
  layer and gone at exit.
- Malware in the cage can change a lockfile so that the next download requests its own host with data in
  the URL. It goes through the review.
- An escape from the cage gets the network of the VM, and the project leaves. Closing the network of the
  VM is option 2 of `devlog/20261229-no-network/colima-network.md`.
- A build step is root with 14 capabilities, and `docker build` has no flag to lower that. With G1 no
  dependency code is there to use them.


## Plan

Experiments, in `devlog/20261230-criticism4/`:

- [x] try1: Colima's docker honours `Dockerfile.ccage.dockerignore`, `COPY . /ctx` has the whitelist only.
      It does not: see `fixes-completed.md`
- [x] try2: pip, `pip download --only-binary` in the build, `pip install --no-index` into `.venv` in the cage
- [x] try3: `.venv` is still there at the next launch, and the install is quick then
- [x] try4: a source archive fetched by `curl`, built in the cage by `pip install --no-index`. By `ADD`

The canary, `ccage-trust-me` on PyPI:

- [x] the package: `setup.py` touches `/tmp/ccage-trust-me-ran`, does nothing else, the description says so
- [ ] 1.0 is published as a source package only, so that every install runs `setup.py`
- [ ] to decide: 2.0 as a wheel with a `.pth` file that touches the marker at the start of Python
- [ ] publish under an account with 2FA, the name stays ours

`dockerfile_examples.py`, a dummy repo that depends on the canary:

- [ ] it creates the repo in a temporary directory: `git init`, `requirements.txt` with the canary pinned by hash
- [ ] each case writes `Dockerfile.ccage` and the whitelist, builds, looks for the marker in the image
- [ ] bad example, `pip install` in `Dockerfile.ccage`: the marker is in the image (the canary works)
- [ ] good example, `pip download --only-binary :all:`: the build fails, 1.0 has no wheel
- [ ] good example with the archive fetched by `curl`: no marker in the image, the marker appears in the cage
- [x] every example in the README is a case here, the README is not changed without a green run.
      One example so far, `readme-pip`, the cases with the canary are not written

Code, `ccage.py`:

- [x] the image is built from `Dockerfile.ccage` with `-f`, no fallback to a plain `Dockerfile`
- [x] refuse the build without `Dockerfile.ccage.dockerignore` whose first pattern is `*`
- [x] `ENTER` runs `/usr/local/bin/ccage-setup` before `claude` and before `bash`, when the image has one
- [x] before the build, print the `RUN` lines and the files the whitelist lets through, then ask.
      The whole Dockerfile is printed
- [x] run the build, in place of printing the command
- [x] include `Dockerfile.ccage.dockerignore` in the hash of the `baked` label. The hash is of the whole context
- [x] at exit, always flag a change to `Dockerfile.ccage`, `Dockerfile.ccage.dockerignore` or a lockfile
- [x] the help text: "installs belong into the Dockerfile" becomes "downloads"

Documents:

- [x] README, the changes below
- [x] `fixes-report.md`: what was done, what differs from this plan, what was tested. It is `fixes-completed.md`


## README, preliminary

For after the code and the experiments, if they hold.

- "What CCage does", a new point:
  **Dependencies run in the cage first.** The image build downloads them and runs none. Their install
  scripts and build scripts run in the cage, without the network.
- "Your project", point 2. The file is `Dockerfile.ccage`, the project's own `Dockerfile` is left alone.
  The smallest example stays. "Dependencies belong here too" is replaced:
  `Dockerfile.ccage` downloads dependencies and runs none of them. The install happens in the cage, from
  that cache, into `.venv` in the project. Next to it, `Dockerfile.ccage.dockerignore` lists the lockfiles
  the build may see. CCage shows both and runs the build.
- One recipe, for pip, the one `dockerfile_examples.py` tests: `Dockerfile.ccage` with `pip download` and
  the `ccage-setup` script, and the whitelist. cargo and npm in one line each, marked as not tested.
- "Your project", a new point: what to do with a package that has no wheel.
- Above the table, one line:
  The table holds for a `Dockerfile.ccage` that runs no dependency code. One `pip install` or
  `cargo build` in it gives that dependency the network.
- "Limitations", the line about the build is replaced:
  The image build runs as root in the VM, with the network. The base image, system packages and Claude
  Code are installed there and are trusted. It receives the files `Dockerfile.ccage.dockerignore` lists.
- "Limitations", a new line:
  A changed lockfile is a request to the network at the next build. CCage flags it at exit.


## What the project becomes

ccage started as a container that keeps an agent away from the Mac. After four rounds of criticism it is a
route for untrusted code, with a fixed place for each step: packages are downloaded in the build, where
nothing of theirs runs. They run in the cage, where nothing leaves. What they produce arrives on the Mac
after the review and your answer.

The claims come in three strengths:

1. The disk of the Mac and the keys. Enforced on the Mac by the hypervisor and the proxy. Holds after a
   container escape, and during the build.
2. The project staying private. Enforced by the container and the rules in the VM. Holds while the
   container holds, and while the Dockerfile follows the paradigm.
3. What arrives in the project. One model call and you. Holds against plain attacks.

The user's part has grown. Before: read the diff. Now also: write `Dockerfile.ccage` so that it downloads
and runs nothing of a dependency, and keep the whitelist short. ccage checks the whitelist and shows the
rest. Tested for pip. For other package managers the user carries the proof.
