# The network of a Colima VM, and what a container escape gets

Written 2026-12-29. Colima 0.10.1, Lima 2.1.1, vz, macOS (Darwin 27.2).

Verdict: the closed network of ccage and the container are one wall. The rules are iptables inside the VM,
in the kernel that an escape breaks. The VM itself has the whole network, and Colima has no flag to take it
away. What holds after an escape is what the Mac enforces: the disk, the API key, the import.


## How the VM gets its network

Read from `~/.colima/_lima/colima-ccage2-ccage/lima.yaml`, `~/.colima/_lima/_config/networks.yaml` and the
process list:

- `networks: - lima: user-v2`. That is a user-mode NAT (gvisor-tap-vsock) in a process on the Mac:
  `limactl usernet`. The VM has no vmnet address (`colima list` shows none).
- One `limactl usernet` process serves all Colima VMs of this `COLIMA_HOME`: the ccage ones, the old
  `ccage-*` ones and the default profile. They share the subnet `192.168.5.0/24`.
- The gateway `192.168.5.2` (`host.lima.internal`) is `127.0.0.1` of the Mac.
- Every connection of a VM leaves the Mac as a connection of that one process. It is the only place where
  the VM's traffic could be filtered from outside the VM.
- `colima start --help` has `--dns`, `--gateway-address`, `--network-address`, `--network-mode`,
  `--port-forwarder`. Nothing closes the outbound network.
- Port forwarding rules in `lima.yaml`: a port the VM listens on is forwarded to the same port on the Mac,
  guest `0.0.0.0` to host `0.0.0.0`, guest `127.0.0.1` to host `127.0.0.1`, ports 1 to 65535, TCP and UDP.
  `--port-forwarder none` exists.
- Mounts: `~/Library/Caches/colima` and the project, both `writable: false`. `forwardAgent: false`.


## Measured: root in the VM

In `ccage2-ccage` (`192.168.5.8`), over `colima ssh`. This is what a process has after a container escape.
Each line is a TCP connect, nothing was sent.

| Target                                          | Result       |
|-------------------------------------------------|--------------|
| `https://example.com`                           | 200          |
| `1.1.1.1:443`                                   | connects     |
| `192.168.5.2:9090`, a language server on `127.0.0.1:9090` of the Mac | connects |
| `192.168.5.2:5000`, AirPlay on the Mac          | connects     |
| `192.168.5.2:22`, nothing listens there         | refused      |
| `192.168.10.254:80` and `:53`, the router of the LAN | connects |
| `192.168.5.7:22`, the VM `ccage2-communism`     | connects     |
| `192.168.5.1:22`, the default Colima VM         | connects     |

Also seen in that VM: `INPUT` and `OUTPUT` have policy ACCEPT and no rules, `DOCKER-USER` is empty, the
chain `CCAGE` does not exist. The rules of ccage are set at a closed launch and do not survive a VM restart,
and no closed launch ran since this VM started. `br_netfilter` is not loaded.


## What holds after a container escape

| What                              | Enforced by                                  | After an escape                      |
|-----------------------------------|----------------------------------------------|--------------------------------------|
| The disk outside the project      | the Mac: the hypervisor shares the project read-only | holds                        |
| The API key                       | the Mac: the proxy in ccage                  | holds, the token works until the run ends |
| What arrives in the project       | the Mac: import checks, review, the question | holds                                |
| The project staying inside        | the VM's kernel: iptables on `docker0`       | gone at once                         |
| `127.0.0.1` of the Mac, the LAN, other VMs | the VM's kernel: the same rules     | gone                                 |

What leaves with the project: everything in the directory, so `.env` and other files git ignores, and the
whole history in `.git`.

The step from the VM to the Mac does not have to be a second kernel or hypervisor flaw. A service on
`127.0.0.1` of the Mac that asks for no password is enough, and a developer's Mac has those.

The VM is persistent. A process that owns it stays for every later run of that project, until
`colima delete`. It can also lie to the two checks ccage reads from the VM (the mount table, the rules read
back). Those checks find a wrong setup, not a dishonest VM. The mounts themselves are set on the Mac, a VM
cannot add one.


## Options

Not one of them was tried.

1. `--port-forwarder none` in `colima start`
    - The VM can then open no port on the Mac.
    - To test: the docker socket is still forwarded (it is its own rule in `lima.yaml`). `-p` in
      `CCAGE_DOCKER_ARGS` would stop reaching the Mac.
    - Applies when a VM is created.

2. Close the VM's network on the Mac
    - The only option that makes an escape survivable for the leak.
    - `sandbox-exec` (`/usr/bin/sandbox-exec` is there) around `colima start`: outbound denied, except
      localhost. The usernet process is a child and inherits it.
    - Needs a `COLIMA_HOME` of ccage's own. With the shared one, a ccage VM joins the usernet process that
      is already running, which is not in the sandbox.
    - The image build and `--network` then need a way out through ccage: the CONNECT proxy by host name
      from "Later" in `devlog/20261229-no-network/plan-no-network.md`.
    - The profile is fixed when the VM starts, the proxy port is picked per run. To close the Mac's
      loopback too, the proxy needs fixed ports per project.
    - Not known: whether a vz VM starts under it, whether `colima start` can fetch the VM image there.
      Apple calls `sandbox-exec` deprecated.
    - The experiment: a scratch profile started under the sandbox, then the probes of the table above.

3. gVisor, `--runtime=runsc`
    - A second kernel between the container and the VM's. The escape gets harder, what it costs stays.
    - Not known: arm64 in this VM, the speed of the overlay with `node_modules`.

4. Rules in the VM for the VM's own traffic
    - No. Root in the VM deletes them. It would be a claim without a wall.


## For the README

- "No network" is a property of the container, and of a container that holds.
- "Shares the project and nothing else" is about the disk. The network of the VM is shared with everything.
- One capability and `no-new-privileges` belong to the container (`docker run` flags). The VM is a root
  Linux with the internet.
- No sentence should say that the VM has no network before option 2 is in.
