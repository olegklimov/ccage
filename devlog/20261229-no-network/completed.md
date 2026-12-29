# Completed

## 2026-12-29: no network by default, the proxy

The plan is `plan-no-network.md`. Steps 1 to 3 are done, in `ccage_proxy.py` (new, 130 lines) and `ccage.py`.

**What a run does now.**
- Default: the container reaches one thing, the proxy of its ccage on the Mac. No DNS, no internet, no
  other port of the Mac, not the VM.
- `--network`: the container has the whole internet and DNS, and ccage says so at start:
  `--network: the container has the whole internet`. The API still goes through the proxy.
- In both modes the real `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` stays on the Mac. The container
  gets a random token `sk-ant-ccage-...` under the same name, and `ANTHROPIC_BASE_URL=http://192.168.5.2:<port>`.
  With both credentials on the Mac, the API key is used and only that name goes in.
- `ccage bash` without a credential starts no proxy: the closed container then reaches nothing.
- At exit, when the proxy refused something:
  `the proxy passed N requests to the Claude API and refused: GET /v1/files: path (1), ...`

**The proxy (`ccage_proxy.py`).** Standard library, a thread per request, no async. `ccage.py` imports it.
- Listens on `127.0.0.1`, on a port the system picks: one proxy per ccage process.
- A request must carry the token (`x-api-key` or `Authorization: Bearer`), else 403.
- Only `POST /v1/messages` and `POST /v1/messages/count_tokens` (a query string is passed on), else 403.
- The body must be JSON with a `Content-Length`, at most 64M. Refused: a non-empty `mcp_servers`, tools
  whose type starts with `web_fetch` or `mcp`. The body is parsed and written again, so the API reads what
  was checked.
- The credential headers of the container are dropped, the real one is set, the upstream is always
  `api.anthropic.com:443`.
- The answer is streamed back as it comes, with the upstream's `Content-Length` or chunked. One request per
  connection.
- Refusals are answered in the shape of an API error (`ccage proxy: refused, ...`), so Claude Code shows them.

**The rules in the VM (`VM_NET`, `net()` in `ccage.py`).**
- A chain `CCAGE`: `RETURN` for TCP to `192.168.5.2` on the proxy port of every closed ccage that runs on
  the project, then `REJECT`. `DOCKER-USER` jumps to it for `-i docker0`.
- `INPUT -i docker0 -j REJECT`, and both rejects in `ip6tables`.
- The chain is replaced with `iptables-restore --noflush`, in one step: a container that runs is never
  without rules while another one starts.
- The ports are in `~/Library/ccage/state/<project>/port.<name>`. Every start and every exit rebuilds the
  chain under the lock file `net`, from the names whose locks are held. A port of a killed ccage is dropped
  at the next start or exit of any ccage on the project.
- The script prints the rules back and ccage stops (`no network setup: ...`) when they are not what it set.
- The Mac's address is read from the VM (`host.lima.internal`) and must look like an IPv4 address.

**`--network`.** The container goes on the docker network `ccage-open`, made when it is missing. The rules
are on `docker0` only.

**Also.** The closed container gets `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`. `pyproject.toml` lists
`ccage_proxy`. The help has `--network` and three lines about the closed mode.

**Different from the plan.**
- The chain is rebuilt at exit too, not only at start.
- Tool types starting with `mcp` are refused as well.
- `web_search` is allowed (the open question of the plan is still open).

**Tested, 2026-12-29:**
- `try1-proxy.py`, on the Mac with the real key: 13 cases. Wrong token, the real key as token, other paths,
  not JSON, `mcp_servers`, `web_fetch` are refused. A message, a streamed message (7 events, chunked),
  `count_tokens` pass, an API error passes through as it is.
- `try2-walls.sh` in a closed container of `~/code/communism` (`--name nettest`): outside addresses on 443
  and 80, an outside name, the API with a pinned address, other ports of the Mac, the VM, the resolver,
  IPv6 and DNS all fail. The proxy answers 403 without the token, a message with the token, 403 for
  `/v1/files`. The credential in the container is the proxy token.
- The same with `--network`: outside addresses, names and DNS work, the proxy works the same.
- The rules in the VM after both runs: `CCAGE` holds only the reject, the port files are gone.
- Claude Code 2.1.358 in the closed container, `-p` mode, API key: answered; Bash `curl` failed with
  "Could not resolve host"; WebSearch worked; WebFetch failed ("Unable to verify if domain example.com is
  safe to fetch"). The proxy refused nothing in these runs.

**Not tested:**
- An interactive Claude Code session. It may call paths the proxy refuses, the line at exit will show them.
- `CLAUDE_CODE_OAUTH_TOKEN` (the subscription): not set on this Mac. Whether Claude Code sends everything
  through `ANTHROPIC_BASE_URL` with it is not known.
- Two containers on one project at the same time, and a ccage killed with `kill -9` (the dropped port).
- `--live` and `review_examples.py` with the new code.
- A VM restart between runs (the rules are set again at every start, so it should not matter).

## 2026-12-29: the "find devices on local networks" question, errors of the proxy

The first run by the user (`python3.14 ~/ccage/ccage.py --review`) brought the macOS question
`Allow "Python" to find devices on local networks?`, before the banner of Claude Code. The answer was
"Don't Allow". The session started all the same and ccage printed no error.

- **The cause is not proven.** The suspect: `http.server.HTTPServer` asks the resolver for the name of
  `127.0.0.1` when it binds (`socket.getfqdn`). It is the one network step of the proxy that runs at start
  and whose denial breaks nothing, which fits what was seen. The system log had nothing on it.
- **Changed:** the proxy binds without that lookup (`Server.server_bind` in `ccage_proxy.py`).
- **Not checked:** whether the question is gone. macOS asks once per program, and this Python has its
  answer. A Python that was not asked yet (`python3.13`, `python3.12` are installed) would show it.
- `try3-localnet.py` runs every network step of the proxy alone, then the old lookup, then a real local
  network connection to the router. Run from Claude Code, all steps passed and the router connected, so
  that session is not under the denial of the user's terminal. To be run in the user's terminal.

**Errors of the proxy are told now.** Before, a failure in the proxy was swallowed or counted as "refused".
- A failed connect to the API, an answer that broke off, and any unexpected exception in a request are
  counted with the class, the errno and the text, and printed at exit on their own line:
  `the proxy passed N requests to the Claude API and failed: no answer from api.anthropic.com, OSError: [Errno 65] No route to host (1)`.
  The refused requests keep their own line, with `refused` in place of `failed`.
- The container gets the same text in the 502 answer, so Claude Code shows it during the run.
- A proxy that cannot start stops ccage with `the proxy did not start, ...`.
- A connection the container closed itself (a cancelled request) is counted and not printed.
- Tested: a case in `try1-proxy.py` with an upstream where nothing listens gives
  `ConnectionRefusedError: [Errno 61] Connection refused` in the answer and in the count.
  Not tested: the line at the exit of a real run.

## Known gaps of the closed network
- The body check is a list of what is refused. A new server tool of the API that connects out would pass.
- `web_search` passes: a query reaches a search engine.
- Containers of one project can talk to each other on `docker0`: the VM does not filter bridged traffic
  (`br_netfilter` is not loaded).
- The probe of a sibling's lock in `net()` takes that lock for an instant. A ccage with that `--name`
  starting in the same instant would stop with "already runs".
- A rogue library can spend on the account through the proxy for as long as the run lasts.
- `CCAGE_DOCKER_ARGS` with `--network host` goes around the rules.
- `README.md` was rewritten on 2026-12-29 for `ccage.py` (258 lines to about 120). The files of the old
  launcher it described are still in the repository: `ccage`, `ccage-check.sh`, `ccage-enter.sh`, `CCAGE_AGENT.md`.
- "What `ccage.py` does now" in `../20261228-redesign/completed.md` got one corrected sentence about the
  credentials and a pointer here, nothing more.
