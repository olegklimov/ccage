# Fixes plan for the-big-docker-build-problem.md

Read from `ccage.py`, the README and `research/colima-network.md`. Nothing here was run.

The rule all of this serves: no dependency code runs in the build. The build downloads, the cage executes.


## What is important

1. The Mac is protected during the build
    - The printed build command goes to the project's VM (`--context`, `ccage.py:860`). That VM shares the
      project read-only and nothing else.
    - A `RUN` step has no mounts. `COPY` is a one way copy made by the docker client on the Mac.
    - So a rogue dependency in the build gets no keys, no other projects, no write to the project. The
      same as in the cage.

2. The project's source leaks, and the malware reaches its model
    - A dependency that executes in a `RUN` step has the network and the files `COPY` sent.
    - Those files leave. It talks to its model. It writes itself into the image, with a payload made for
      this project.
    - "Cannot reach its model" in the README table is false for such a Dockerfile.

3. The build container is weaker than the cage
    - Root, 14 capabilities, no `no-new-privileges`. `docker build` has no flag for any of the three.
    - O1 of the first document, "execute in the build, without the network", is dropped for this reason:
      it runs the malware in the weaker container.

4. The network of the build stays open
    - With F1 no dependency code runs in the build, so the open network has no rogue code to serve.
    - O2 (the proxy with a list of hosts) is dropped. A CONNECT proxy sees host names only, and a registry
      takes uploads too. For npm and Docker Hub on the same host as the downloads, as far as I know.
      Not verified.
    - Whether `RUN` sits on `docker0` is left untested. F1 does not depend on it.


## Fix now

F1. The Dockerfile of a cage: a toolchain and downloads
    - No step that executes a dependency: no `cargo build`, no install scripts, no `setup.py`.
    - The compile happens in the cage, on the mounted project. Build output is ignored by git, so it stays
      in the VM for the next run.
    - cargo: `cargo fetch --locked` in the Dockerfile, `ENV CARGO_NET_OFFLINE=true`.
    - npm: `npm ci --ignore-scripts` on the lockfile to fill the cache, `npm ci --offline` in the cage.
    - pip: `pip download --only-binary :all: -d /wheels`, `pip install --no-index --find-links /wheels` in
      the cage.
    - README "Your project": this rule and the three examples, in place of "Dependencies belong here too".
    - Cost: the first run in a new cage compiles everything. `--forget` throws it away again.

F2. The source stays out of the build
    - `Dockerfile.dockerignore` next to the Dockerfile, a whitelist:

      ```
      *
      !server/Cargo.toml
      !server/Cargo.lock
      ```

    - The docker client on the Mac applies it. A `COPY` of anything else fails, whatever the Dockerfile says.
    - It is for `Dockerfile` only, a production Dockerfile in the same project is not affected.
    - ccage: no build command without this file, and its first line must be `*`. This is the one part
      ccage can enforce.
    - It is a second wall behind F1. It counts when a Dockerfile breaks F1 by mistake, and against the
      toolchain layer (C2).

F3. README, the claims
    - The table: "cannot reach its model" holds for a Dockerfile that follows F1. Said in one line above
      the table.
    - "Limitations": the line about the build says what runs there (the toolchain layer) and what does not.
    - "Read the Dockerfile, then run it" stays. With F1 the Dockerfile shows everything that runs in the
      build.

F4. `communism`
    - Its Dockerfile shares a stage with `Dockerfile.railway`, and that stage compiles. The cage gets a
      Dockerfile of its own: toolchain, Claude Code, `cargo fetch`.


## Cannot be fixed

C1. F1 is a discipline
    - ccage cannot tell a download from an execution. A check of the Dockerfile would be a list of known
      installers.
    - A Dockerfile with `cargo build` in it still works, and is as open as today.

C2. The toolchain layer executes, as root, with the network
    - The base image, `apt install`, the install of Claude Code. `npm install -g @anthropic-ai/claude-code`
      runs the packages it depends on.
    - Trusted like the base image is. With F2 it sees the lockfiles and not the source.

C3. pip packages without a wheel
    - They run `setup.py` at download. `--only-binary :all:` fails for them. A decision per package.

C4. Malware in the cage
    - It runs at the first compile, stays in the build output in the VM, reads the whole project, `.env`
      and the history too.
    - It has no network and never had its model. What it plants goes through the review and the question.
    - By design: the cage controls what leaves the project and what arrives in it. Any code can run
      inside.

C5. An escape
    - From the cage or from a build step: the project read-only and the network of the VM. The project
      leaves, the malware reaches its model.
    - After F1 no dependency code is in a build step, so the escape has to start in the cage: one
      capability, `no-new-privileges`.
    - Closing the network of the VM is option 2 of `research/colima-network.md`. Not in this plan.

C6. The way back out through the next build
    - Malware in the cage changes `Cargo.lock`: a git dependency on its own host, data in the URL. The next
      `cargo fetch` sends it.
    - It goes through the review. Lockfile diffs are rarely read by a person.


## To decide

- F2: refuse without `Dockerfile.dockerignore`, or warn.
- C6: whether a change to the Dockerfile, `Dockerfile.dockerignore` or a lockfile is always flagged at exit.
  The cage has no network, so a lockfile changes rarely there.
- Whether ccage runs the build. Then a build cannot go to the default VM by a mistyped command. Not needed
  for anything above.


## To test before the README says it

- The docker of Colima honours `Dockerfile.dockerignore`.
- `cargo build --offline` in the cage finds what `cargo fetch` left in the image.
- `npm ci --offline` works from the cache of `npm ci --ignore-scripts`.
