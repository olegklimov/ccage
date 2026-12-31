# Streamlining: what ccage requires from a project

The previous 20261230-criticism4/ drowned in complexity, needs re-thinking.


A virus arrives in:
1. Dependencies (for example the litellm scandal)
2. Misconfiguration, human error, errors in the project itself
3. Agent might be talked into doing weird stuff, essentially the same as human error
4. Over the network receiving crafted packets or files, at run time

Addressing (1) is especially tricky, because regular `docker build` runs with default caps and network.

The most effective weapon to stop SI malware is to not let it communicate with the mothership that has the smart model, local CPU models are not possible.

No network might itself be a problem, not every project can have no communication at all. Needs whitelist of hosts to communicate (IP or domain names).


## Idea (take 1)

- Each project has Dockerfile.ccage (committed to git or generated), written in such a way it only downloads dependencies, does not install them.
- Well it actually installs some dependencies: base image, tool chain for the programming language, claude code.
- Running `docker --context colima-my-project build -f Dockerfile.ccage` does not install much, only downloads.
- Starting `ccage` the first time installs all the libraries without network, so the virus cannot communicate with the mothership.


## Idea (take 3)

Dependencies are installed in the cage, the usual way (`pip install -r requirements.txt`), through a
whitelist of hosts. The configuration is two files in the project that the cage cannot change. Not tested.

```
Dockerfile.ccage          the toolchain and Claude Code, generated at the first start
Dockerfile.ccage.hosts    the hosts the cage may reach, one per line, generated empty
```

- No `Dockerfile.ccage`: ccage writes a default one into the project, shows it and builds. The user edits
  it later, or never. So a project adds nothing by hand.
- A change to these two files made in the cage never arrives on the Mac, in any mode, the same as `.git`.
  ccage prints that it skipped them. Only the user edits them, on the Mac.
- The build receives `Dockerfile.ccage` and no other file of the project.
- A rogue dependency runs in the cage first. It reaches the listed hosts, the mothership is not one.
- The list is enforced in the VM, by DNS and the firewall, so any program works unchanged. At exit ccage
  prints the hosts that were refused, as lines to add to `Dockerfile.ccage.hosts`.

Costs:

- A listed host that takes uploads (GitHub, npm, S3) is an exit, and a way in for instructions.
- `pip install` put into `Dockerfile.ccage` by mistake has the whole network, and no file of the project.


## Idea (take 4)

Relax project requirements.

```
Dockerfile                original container in a project, probably stripped, no CC
Dockerfile.ccage          generated from Dockerfile on first run, using the same model as review, has full toolchain and CC
Dockerfile.ccage.hosts    the hosts the cage may reach, one per line, also generated (typical pypi hosts and stuff)
```

Dependencies install, SI malware starts, cannot talk to the model, sits dormant. It might break out of docker into VM via a prebaked exploit,
then it gets network and you get pwned one way or another because SI.

So there's some incentive to only download packets in Dockerfile.ccage, then install in the cage with less caps.
How practically decisive are the additional caps, I don't know.
There might be a way to split Dockerfile.ccage + install_the_rest.sh but it looks ugly.

Threats (2)-(4) happen later in cage with less caps, that's as much as we can do.


## Plan

Take 4, without the split into download and install. The experiments ran, `streamlining-report.md` has
the results, `ccage.py` is not changed yet.

One wall, in one place: the VM lets containers reach the hosts in `Dockerfile.ccage.hosts` and nothing
else. The image build and the cage are both behind it. So it no longer matters where a dependency is
installed, and `Dockerfile.ccage` is an ordinary Dockerfile: `COPY`, `pip install`, `cargo build`.

What ccage does:

- First run, no `Dockerfile.ccage`: one model call writes it from the project's `Dockerfile`, with the
  toolchain and Claude Code added, and writes the hosts list. ccage shows both, asks, builds. Without an
  API key, or without a `Dockerfile`, ccage prints a prompt for an agent on Mac to generate it.
- The model is told to add no build step the original does not have. A build that fails prints its error
  and stops, the user fixes `Dockerfile.ccage`. No retry loop.
- The wall: `dnsmasq` and `nft`, both already in the Colima VM. The DNS server answers for the listed
  names, the firewall passes the addresses it answered. A program needs no proxy settings. The Claude API
  keeps its proxy on the Mac, the key stays there.
- The wall covers docker's default network only, so the build and the cage both run there. It replaces
  the firewall rules ccage has now.
- The build receives the files git tracks, so `.env` and `node_modules` stay out without a dockerignore.
- At exit: the names that were refused, as lines to add to the list.
- A change to the two files made in the cage never arrives on the Mac, like `.git`. The user edits them.
- `--network` stays: every host, for one run.

What goes away: `Dockerfile.ccage.dockerignore` and most of the code that packs the build context, the
setup script that runs at every launch, the recipe and its test, the canary package, flagging of lockfiles.
`ccage.py` should get smaller than it is now.

What the README has to say:

- A listed host that takes uploads is an exit. The generated list has package indexes, the user adds the rest.
- A line covers its subdomains: `github.io` is every site there. The user reads the list before the build,
  it is generated from a `Dockerfile` that an earlier cage could have changed.
- A site on the same CDN address as a listed host is reachable.
- The base image is pulled by the docker daemon, outside the wall.
- A build step has more privileges than the cage, so an escape is easier there.
- The refused list has names only, a connect to a bare address is refused silently.

Decided, say if not:

- The shared CDN is accepted. Something finer means reading TLS names, a proxy again.
- A host reachable only by IP is not supported. `--network` is there for one run.

Todo, experiments first, each a script in this directory:

- [x] try1: a DNS server in the VM that answers listed names only, and a firewall that follows it -- DONE dnsmasq and nft, both already in the VM, `wall.sh`
- [x] try2: `docker build` behind that wall: `pip install` reaches the index, `curl example.com` fails -- DONE with the legacy builder and with BuildKit
- [x] try3: the list of refused hosts, from a program that ignores `HTTPS_PROXY` -- DONE names only, from the DNS log, the last line of `try2.sh`
- [x] try4: the model call on two real Dockerfiles, a stripped one and a plain one, the results build -- DONE hosts right twice, one Dockerfile needed one line by hand
- [ ] the user reads the results, the plan is corrected -- plan corrected from the report, the user has not confirmed it
- [x] `ccage.py`: the wall, for the cage and the build -- DONE `VM_WALL`, `wall()`, `mac-test-cage.py wall` passes
- [x] `ccage.py`: generate the two files, never take them from the cage -- DONE `generate()`, `mac-test-cage.py generate` passes
- [x] `ccage.py`: remove what goes away -- DONE also `dockerfile_examples.py` and `ccage-trust-me/`. `ccage.py` did not get smaller: 53k to 57k, the prompt is 3k of it
- [x] README: "Your project", the table, "Limitations" -- DONE
- [x] `streamlining-report.md` -- DONE

