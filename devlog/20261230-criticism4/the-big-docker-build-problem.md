# The big docker build problem

Verdict: the cage starts after the build, and the build is where the dependencies are installed. A rogue
one runs there as root, with the network and with every file the Dockerfile copies. It reaches its model
before the first closed launch. "Cannot reach its model" in the README table is not true for a project
whose Dockerfile installs anything.

Read from `ccage.py` and the README. Nothing below was run.


## What the build is

1. ccage does not run it
    `ccage.py:860` prints `docker --context colima-<profile> build --label baked=<hash> -t <name>-cc:latest
    <project root>` and exits. The user runs it. The label is a hash of the Dockerfile.

2. The context is the project root
    The `docker` client on the Mac reads the files that `COPY` names and sends them to the daemon in the
    VM. A `.dockerignore` limits that. ccage does not look for one.

3. `FROM` is the daemon
    It pulls the base image itself, with the network of the VM.

4. `RUN` is a container
    A temporary one on top of the previous layer. Root, the 14 default capabilities, no
    `no-new-privileges`, the default bridge. What it leaves on the filesystem is the next layer.

5. The image is what the cage runs
    Every closed launch starts from these layers.


## The attack

The example is the Dockerfile of `communism`:

```dockerfile
COPY server/Cargo.toml server/Cargo.lock ./
RUN mkdir src && echo 'fn main() {}' > src/main.rs && cargo build --release && rm -rf src
COPY server/src src
RUN touch src/main.rs && cargo build --release
```

1. One rogue crate among those in `Cargo.lock`. The first `cargo build` downloads it and runs its
   `build.rs`. Root, the network.
2. It calls its mothership. From here it is SI malware: a strong model drives it, live.
3. The second `cargo build` has `server/src` in the container, and the proc macros of every dependency run
   over it. The source, the network and third party code are in one place.
4. The source leaves. The cage has not run once.
5. It writes itself into a layer: a wrapper around `cargo`, a changed artifact in `target/`. It stays in
   the image.
6. A closed launch. No network now, and it does not need one: the payload was written by a model that read
   the source. It sees the whole project here, `.env` and the history too.
7. It plants a change, made for this project and for the public review. That is the last column of the
   README table, "Malware with knowledge of you", reached on the first day by generic malware.
8. The way back out for what it reads in the cage: a change to a file that the next build copies. The next
   build has the network. Narrow, and through the review.


## What it does not get

- At build time: the rest of the project. Only what `COPY` names.
- The API key, the disk of the Mac.
- A way into the project past the exit. Steps 6 and 7 still go through the review and the question.


## What was believed

- `plan-no-network.md`: "the build has the network and does not have the project". The second half holds
  for a Dockerfile that copies nothing.
- README, one line in "Limitations": "The image build is not in the cage: it runs as root in the VM, with
  the network." True, and the table above it says ✅.
- README, "Your project": "Read the Dockerfile, then run it." The Dockerfile has one line, `cargo build`.
  What runs is in `Cargo.lock`, some hundreds of crates.


## The escape is cheaper here too

- 14 capabilities and not one, `NET_RAW` and `MKNOD` among them. No `no-new-privileges`.
- The model is there while it tries. In the cage it has to bring a finished exploit.
- What an escape adds at build time: the read-only mount of the whole project, `127.0.0.1` of the Mac, the
  VMs of other projects, and a VM that stays compromised. See `devlog/20261229-no-network/colima-network.md`.


## Not tested: does `RUN` have the network today

- The rules reject what comes in from `docker0`. They are set at a closed launch and stay until the VM
  restarts.
- First build in a new VM: no rules yet, `RUN` has the network.
- A rebuild after a closed launch: the rules are in. If `RUN` sits on `docker0`, it has no network, while
  `FROM` still pulls. Then a changed Dockerfile fails to build until the VM restarts, and nobody chose that.
- If BuildKit goes another way than `docker0`, nothing is closed.
- The test, in a VM where a closed launch ran:

  ```
  printf 'FROM node:22\nRUN curl -sI https://example.com | head -1\n' | docker --context colima-<profile> build --no-cache -
  ```


## Options

O1. Download with the network, execute without it
    - cargo: `cargo fetch` downloads and runs no third party code.

      ```dockerfile
      COPY server/Cargo.toml server/Cargo.lock ./
      RUN mkdir src && echo 'fn main() {}' > src/main.rs && cargo fetch --locked
      RUN --network=none cargo build --release --offline && rm -rf src
      COPY server/src src
      RUN --network=none touch src/main.rs && cargo build --release --offline
      ```

    - npm: `npm ci --ignore-scripts`, then `RUN --network=none npm rebuild`.
    - pip: harder. A source package can run its `setup.py` at download. `--only-binary :all:` where it works.
    - apt: the scripts of a package run as root at install. Trusted like the base image is.
    - It is a discipline in the user's Dockerfile. ccage cannot enforce it, and a check of the Dockerfile
      for it would be a list of known installers.

O2. ccage runs the build, the network closed to the download hosts
    - The rule of `plan-no-network.md`: the default is closed, a flag opens it.
    - The CONNECT proxy by host name from "Later" in that plan. The build containers reach the proxy and
      nothing else, the proxy passes a list: the registries of cargo, npm, PyPI, Debian, Docker.
    - Malware still runs in the build and still stays in the image. It cannot call home and cannot send.
      That is generic malware in the cage, which is what the table rates.
    - Gap: a registry also takes uploads. `npm publish` under the attacker's account goes to the host the
      downloads come from. crates.io and PyPI upload to other hosts than they serve from. To verify.
    - Gap: the attacker's own package comes in. A fresh payload, not a conversation with a model.
    - To solve: `FROM` is pulled by the daemon, not from a build container. The daemon needs the proxy too,
      or the base images are pulled in a step of their own.
    - The list of hosts is a list. It is one of places that serve, and a new place fails closed.

O3. The source stays out of the build
    - An image for the cage needs the dependencies only, the cage mounts the project.
    - Build time malware then knows the list of dependencies and not the code. Steps 3 and 4 are gone, and
      step 7 is a guess again.
    - For `communism` the stage is shared with `Dockerfile.railway`: a stage of its own with `--target`, or
      a second file.
    - Also a discipline. ccage could build with a context that has only the files a manifest names. To think.

Proposal: O2 as the default, since it is the only one ccage enforces. O3 and O1 in the README as what a
Dockerfile for the cage looks like.


## To decide

- Whether ccage runs the build. Today the user reads the Dockerfile and runs the command. With O2 the
  command needs the proxy, so ccage has to start it.
- The flag that opens the build's network, and its name.
- The README until this is in: the ✅ in "Generic SI malware" holds for an image that was built without a
  rogue dependency. One line above the table, or ⚠️.
