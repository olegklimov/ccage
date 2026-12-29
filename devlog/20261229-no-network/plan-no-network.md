# Plan: no network by default

Written 2026-12-29. Nothing here is implemented.

## The goal

A container that cannot reach the internet, the Mac or the VM, with one exception: the Claude API, through
a proxy that runs inside `ccage.py` on the Mac. Two threats:

- an AI agent in the container that attacks other hosts or sends the project somewhere;
- a rogue library in the project's dependencies that does the same.

The default is closed. `--network` opens the rest of the internet for one run. A flag that closes the
network would not protect: the run where it is forgotten is the one that leaks.

## Findings so far

**Measured on the VM `ccage2-communism`, 2026-12-29:**
- The Mac is `192.168.5.2` in the VM (`host.lima.internal`), and it is also the default route.
- A server bound to `127.0.0.1:48731` on the Mac answered 200 from the VM and from a container on the
  default bridge. So a proxy that listens on the Mac's loopback only is reachable from the container, with
  no listener on any outside interface of the Mac.
- The resolver of the VM is the VM itself (`192.168.5.7`), so a container's DNS query goes to the VM's
  `INPUT` chain, not through `FORWARD`.
- `docker0` is `172.17.0.1/16`.

**From reading, not measured:**
- Rules by address alone (the pasted `sandbox-no-network` script) cannot tell accounts apart. A rogue
  library can call `api.anthropic.com` with the attacker's own key and upload the project to the attacker's
  account. The proxy closes this: it throws away the credential the container sent and puts in the real one.
- With the proxy, the real key or token is never in the container. That is a limitation the README lists today.
- The closed container also no longer reaches other ports on `127.0.0.1` of the Mac, another listed limitation.
- A user-defined docker network has a built-in resolver that dockerd answers from the VM side, past the
  `DOCKER-USER` rules. So closed containers stay on the default bridge.
- DNS is a leak channel by itself (data in the names of queries), so the closed container gets no DNS at
  all. It does not need any: the base URL is an address.
- An allow list of addresses for other hosts (`--network-allow` by address) is weak: PyPI, GitHub and npm
  are on shared CDNs, and an allowed CDN address allows every site on it.

## Is async needed? Does it need `pip install`?

No to both.

- `http.server.ThreadingHTTPServer` for the listener and `http.client` for the upstream connection are in
  the standard library. One thread per request. `ccage.py` already runs threads (`--live`, `vm()`).
- Streaming answers work with threads: read from the upstream with `read1()`, write to the container, flush,
  repeat. Claude Code makes a few requests at a time, not thousands.
- `asyncio` is also in the standard library, but it has no HTTP server or client. Async would mean HTTP
  parsing by hand or `aiohttp`, which is the `pip install` to avoid.
- TLS to the API is done by the Mac's Python with the default certificate checks, the same way `review()`
  already calls the API.

Estimated size: 80 to 100 lines in `ccage.py`.

## Design

### The proxy

- Starts in `main()` before `docker run`, as a daemon thread. Binds `127.0.0.1` port 0, so the system picks
  a free port. Every ccage process has its own proxy and its own port: several at once are fine, in one
  project or in several.
- A random token per run. The container gets:
  - `ANTHROPIC_BASE_URL=http://192.168.5.2:<port>`
  - `ANTHROPIC_API_KEY=<token>` when the Mac has an API key, else `CLAUDE_CODE_OAUTH_TOKEN=<token>`.
- For every request the proxy:
  1. refuses (403) unless `x-api-key` or `Authorization: Bearer` carries the token. The port is on the Mac's
     loopback, so other programs on the Mac and containers of other projects can reach it; without the
     token they get nothing;
  2. refuses unless method and path are on a short list. Start with `POST /v1/messages` and
     `POST /v1/messages/count_tokens`, and extend from what the first runs show;
  3. removes the credential headers and the hop-by-hop headers, sets the real credential and
     `Host: api.anthropic.com`;
  4. forwards to `api.anthropic.com:443` and nowhere else. The container cannot name the upstream;
  5. streams the answer back: with the upstream's `Content-Length` when there is one, otherwise chunked.
- Refused requests are counted, and the paths (through `show()`) are printed at exit. That is how the path
  list gets fixed in the first runs.
- Limits: a request body of at most 64M, an upstream read timeout of 10 minutes.

### Leaks through the API itself

With the real key, a request can still ask Anthropic's servers to connect out:

- `mcp_servers` in the body: the API connects to a server the request names. Direct leak.
- the server tool `web_fetch`: the API fetches a URL from the conversation, and the request writes the
  conversation. Direct leak.
- the server tool `web_search`: a query reaches a search engine. A narrow channel. Claude Code's WebSearch
  uses it.

So the proxy parses the JSON body of `/v1/messages` and refuses `mcp_servers` and tools whose type starts
with `web_fetch`. A body that is not JSON is refused. `web_search`: allowed in the first version, to decide
(see open questions).

### The rules in the VM

Run through `vm()` at every start, since they do not survive a VM restart:

- a chain `CCAGE`, entered from `DOCKER-USER` for `-i docker0`: `RETURN` for TCP to `192.168.5.2:<port>`
  of each running ccage of this project, then `REJECT`;
- `INPUT -i docker0 -j REJECT`: the container does not reach the VM (ssh, the resolver);
- the same reject in `ip6tables`, or a check that `docker0` has no IPv6.

Several containers in one project share the VM and `docker0`. Each ccage writes its port to
`~/Library/ccage/state/<project>/port.<name>`. A start takes a lock `net`, flushes the chain and fills it
again with the ports of the names whose locks are held. So a port from a killed ccage does not stay open
and later lead to some other program on the Mac. A container can connect to a sibling's proxy, and gets 403
there, because the token is different.

After the rules are set, ccage reads them back and stops when they are not what it wrote, like the mount
table check.

### `--network`

The container goes on a second docker network, `ccage-open`, made once per VM. The rules do not touch it,
and it has DNS. The proxy is used in the same way, so the key stays out of the container in both modes.
ccage prints one line at start: `the container has the whole internet`.

### Claude Code settings

In the entry script: `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, so that telemetry and update checks do
not retry against the wall.

## What the user pays in the closed mode

- `pip install`, `npm install`, `git clone` fail in the container. Dependencies go into the `Dockerfile`:
  the build has the network and does not have the project.
- Claude Code's WebFetch fetches from the container and fails. Remote MCP servers too.
- A dev server in the container is still reachable from the Mac through `-p` in `CCAGE_DOCKER_ARGS`:
  the rules reject what the container starts, not the answers.

## Not closed by this plan

- `CCAGE_DOCKER_ARGS` with `--network host` goes around the rules. It is the user's own setting.
- A container escape into the VM: the VM has the whole network and reaches the Mac's loopback. The proxy
  token is then the only thing between the VM and the key's use, and the token is in the container's
  environment. The key itself still does not leave the Mac.
- Leaks through the files that arrive on the Mac: that is the job of the review at exit.
- Spending: a rogue library can make API calls on the user's account for as long as the run lasts.

## Later: `--network-allow HOST,HOST`

The same proxy can serve `CONNECT host:443` for the listed hosts, and the container gets
`HTTPS_PROXY=http://x:<token>@192.168.5.2:<port>`. The proxy connects by name itself, so this filters by
host name, not by address, and the CDN problem above does not apply. pip, npm and curl follow `HTTPS_PROXY`.
Not in the first version.

## Steps

1. The proxy alone, with the container as open as today: base URL, token, path list, body check,
   streaming. Test: a Claude Code session in the container with an API key, then with a subscription token.
2. The rules, the port files, the read-back check. Default closed.
3. `--network` and the `ccage-open` network.
4. Help text, `completed.md`.

## Open questions and things to test

- Does Claude Code with `CLAUDE_CODE_OAUTH_TOKEN` follow `ANTHROPIC_BASE_URL` for all its calls? Not known.
- Which paths besides `/v1/messages` does Claude Code call? The refused list of step 1 answers it.
- Does anything in Claude Code send a chunked request body? The proxy would answer 411 and it would show.
- `web_search`: allow, or refuse it too and lose WebSearch in the closed mode?
- Does `api.anthropic.com` need anything from the client beyond the headers Claude Code sends, which the
  proxy passes on unchanged?
- A test script in this directory: from a closed container, `curl` to an outside address, to the Mac's
  loopback on another port, to the VM, a DNS query, and the proxy with a wrong token must all fail; the
  proxy with the right token must answer.
