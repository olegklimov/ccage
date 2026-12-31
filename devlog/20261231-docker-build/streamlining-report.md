# Report for streamlining-plan.md

State: the four experiments ran and the plan is implemented in `ccage.py` and the README, 2026-12-31.
Everything ran in the scratch VM `ccage2-ccage-dockerfile-examples`. The user has not confirmed the corrected
plan, and nothing is committed.

Verdict: the plan works as written. The wall is 35 lines of shell around two programs the Colima VM already
has. Both generated Dockerfiles built behind it, one of them after a one-line fix by hand.


## What is in `ccage.py` now

- `VM_WALL` and `wall(port)` replace `VM_NET` and `net()`: `wall.sh` plus the ports of the Claude API proxy.
  The rules are swapped at every call. dnsmasq restarts and the address set is emptied only when the hosts
  changed (its config file is compared), so a second cage or an exit does not cut a running download.
  The rules are not read back as `net()` did: the script runs under `set -e`.
- `hosts()` reads `Dockerfile.ccage.hosts`, a missing file is an empty list. `generate()` is the model call
  of `try4.py`, with "add no build step the original does not have" and the input marked as data.
  Without a key or a `Dockerfile` it prints `WRITE_AGENT`, a prompt for an agent on the Mac, and exits.
- `context()` is the tar of the tracked files. The image is rebuilt when `Dockerfile.ccage` changes, not
  when a tracked file does: a new dependency is installed in the cage and stays in the upper layer.
- `pull()` never takes the two files, in any spelling of the name, they are counted under "never taken".
- `refused()` prints the refused names at exit and after a failed build.
- Gone: the whitelist, `feeds()` and the flagging of what the build reads, `ccage-setup`, `open_network()`,
  `dockerfile_examples.py`, `ccage-trust-me/`. `--network` affects the cage only, the build is always
  behind the wall.
- `ccage.py` went from 53k to 57k, `WRITE` is 3k of that. The two removed things were 10k.

`mac-test-cage.py` runs the real build and cage. `wall`: pip in the build and in the cage reach the index,
`example.com` and `1.1.1.1` fail, `.env` is not in the build context, the proxy port answers, edits of the
two files in the cage do not arrive. `generate`: one model call, the image built at the first attempt.
Both pass.

Not tested: two cages at once, a hosts change while a cage runs, a VM that had the old `CCAGE` chain,
`--live`, `review_examples.py` after the change, the `WRITE_AGENT` prompt.


## The wall (`wall.sh`, try1)

- A second `dnsmasq` listens on `docker0`. For a listed name it asks the VM's resolver and puts every
  address of the answer into an nft set (`--nftset`). Any other name gets REFUSED and a line in its log.
- An nft table of three rules. DNS from `docker0` to any address is redirected to that dnsmasq. Other
  traffic from `docker0` passes for an address in the set, else it is rejected. IPv6 is rejected whole.
- Nothing was installed: Ubuntu 24.04 of Colima has dnsmasq 2.90 with nftset, and `nft` (`try0-vm-look.sh`).

`try1.sh`, from a container, hosts `pypi.org` and `files.pythonhosted.org`:

| Probe                                              | Result                  |
|----------------------------------------------------|-------------------------|
| `https://pypi.org`, `https://files.pythonhosted.org` | answer                |
| `https://test.pypi.org`, not on the list           | answers: a line covers its subdomains |
| `https://example.com`                              | no such name            |
| `example.com` asked at `8.8.8.8` directly          | REFUSED, by the wall's dnsmasq |
| `1.1.1.1:443`, the Mac `192.168.5.2:5000`, the VM `172.17.0.1:22` | refused  |
| `www.python.org` at the address of `pypi.org`      | 200: the shared CDN, as the plan feared |
| `www.fastly.com` at the same address               | fails, the certificate there is not Fastly's own |


## The build (`try2.sh`) and the refused names (try3, the last line of `try2.sh`)

- `pip install requests` works, `example.com` and `1.1.1.1` fail, in a `RUN` step of both builders: the
  legacy one from the Mac, BuildKit inside the VM. So the wall does not depend on the deprecated builder.
- The refused names come from the dnsmasq log with one line of awk: `8 example.com`.


## The model call (`try4.py`)

One call to `claude-sonnet-5-6`, the input is the project's `Dockerfile` and the names of the tracked
files. 3 to 5k output tokens. Results: `try4-*.Dockerfile.ccage`, `try4-*.hosts`.

| Example                                    | Hosts                    | Build                               |
|--------------------------------------------|--------------------------|-------------------------------------|
| `stripped`: `redeye/rust_internet_server`, a production image without a toolchain | 7, nothing refused | at the first attempt |
| `plain`: `kirchenmaus`, a dev image with Claude Code in it | 11, nothing that mattered refused | failed, then built after one line by hand |

- Both images run `claude --version`, bash and git under the flags of the cage.
- The hosts were right both times, with apt, NodeSource, npm, rustup, crates.io, pip, the torch index
  and its CDN name (`download-r2.pytorch.org`).
- The failure of `plain`: the model added `cargo build` of the project, which the original does not have,
  and did not copy one file the crate embeds. The model does more than asked rather than less.
- `stripped`: the model guessed three pip packages for a test suite without a requirements file.


## What the plan did not know

1. Only the default bridge is behind the wall
    - On a network made by `docker network create`, docker's own resolver answers the container and asks
      from the VM. Known docker behaviour, not tried here.
    - So the build and the cage both stay on `docker0`, and `--network` keeps its own bridge `ccage-open`.
2. A line covers its subdomains, dnsmasq has no exact match
    - `com` on the list is every `.com`. `try4.py` wants two labels, the last one letters.
    - `co.uk`, `github.io`, `evil.com` pass. The check is the user reading the list before the build.
    - The list is written from the project's `Dockerfile`, and the cage can have changed that file in an
      earlier run.
3. The refused list has names only
    - A connect to a bare address is rejected and not listed.
    - It has noise: `debian.map.fastlydns.net` was refused during apt, and apt worked.
4. An address stays in the set until the wall is set again. With the shared CDN: every site at an address
   that a listed name once had.
5. The build context is still a question
    - The plan drops `Dockerfile.ccage.dockerignore` and the packing code. Then the legacy builder sends the
      whole directory: `.env`, `target/`, `node_modules`.
    - `try4.py` sends what `git ls-files` names, 10 lines. Python's default tar format is not accepted by
      docker on stdin, GNU format is.
6. The wall replaces the chain `CCAGE` of iptables. `wall.sh` deletes its two jumps.


## Not done in the experiments

- A retry of the model call with the build error. Would have fixed `plain`. The plan decided against it.


## Left on this Mac

- In `ccage2-ccage-dockerfile-examples`: the wall with the hosts of `plain`, no `CCAGE` jumps, the images
  `try4-stripped` and `try4-plain`. `colima delete --profile ccage2-ccage-dockerfile-examples` removes all.
- `/tmp/try4-stripped.log`, `/tmp/try4-plain.log`.
