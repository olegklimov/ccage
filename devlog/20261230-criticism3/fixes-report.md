# Fixes report for criticism3/fable5-2.md

P1 to P6 refer to the proposal in fable5-2.md. There was no fixes-plan this round. The code is in commits
`df76ed3` and `1b99176`, the measurement of the VM's network in `8ff6073`, the README in several commits
and in the working tree.

What was run for this report: `criticism3/try1-checked.py`, 14 cases, every one comes out as written.

What was not run: `ccage` itself, `review_examples.py`. The rest of this report is read from the diffs.


## Done in code

P1. The review is on by default
    - `S.review` is true when `ANTHROPIC_API_KEY` is there and `--no-review` is not.
    - `finish()` calls `choose()` in every case but `--accept`. Nothing arrives without an answer.
    - `ccage --live`: each batch arrives after a clean review.

P2. `--no-review`
    - No model call. One line at start says so, and says why: the flag, or no `ANTHROPIC_API_KEY`.
    - `--live --no-review` has its own line: what the container writes arrives in the project unread.

P3. `--review-and-accept` is now `--accept`
    - It exists. It lets a clean review answer, so it dies without the review: no key, or `--no-review`.

P4. The subscription token
    - The second option of the proposal: no model call, and the question at exit, so a person is the reader.
    - `--live` with the token alone dies and names `--live --no-review`.

P5. The cost
    - Nothing to do. One call per exit, one per batch in `--live`, diffs above 200k are asked about.


## Where the code differs from the proposal

- P2 said "text arrives unread, as today's default". The code is stricter: with `--no-review` the question
  at exit stays. Text arrives unread only with `--live --no-review`.
- P2 said `--review` dies with a message. `df76ed3` did that, also for `--review-and-accept` and
  `--accept-on-positive-review`. `1b99176` took the three messages out. An old flag is no longer known and
  is not stopped by ccage. Not checked what the user sees then.


## Done beyond the proposal

The proxy, from the list of what is refused to a list of what passes (`ccage_proxy.py`):
    - Tool types pass by prefix: `web_search_`, `bash_`, `text_editor_`, `computer_`, `memory_`,
      `code_execution_`, `tool_search_tool_`. A tool without a type is the client's own. The rest is
      refused, `web_fetch` and `mcp_toolset` with it, and a type that does not exist yet.
    - A `source` of an image or a document passes as `base64`, `text` or `content`. By URL or by file id
      it is refused, at any depth: in a tool result, in a content document, in `system`.
    - The input of a tool call is not looked into. A `source` that is a string is a label and passes.
    - `try1-checked.py` has these as 14 cases, offline.

The network of the VM, measured (`devlog/20261229-no-network/colima-network.md`):
    - This is "The attack people expect", points 2 to 4. Root in the VM connects to the internet, to
      `127.0.0.1` of the Mac, to the router of the LAN and to the VMs of other projects.
    - The rules of the closed network are set at a closed launch and do not survive a VM restart.
    - Four options, not one tried.


## Done in docs

README.md
    - P6, the table: the rows are default, `--accept`, `--live`, `--network`, `--no-review`. It got a fourth
      column, "Malware with knowledge of you".
    - P6, the paragraph above the table: the catch is there. The cage does not stop what the malware's
      model prepared at home, an exploit for the VM's kernel or a change written to pass the review.
    - P6, the flags: `--no-review` and `--accept` are in "Usage", `--network` in "What CCage does".
    - Point 3 of "The attack people expect": one flaw in the VM's kernel is enough for the project to
      leave. Said in "What CCage does", in "Better than plain Docker" and under the table.
    - The proxy line in "Limitations" names what is refused now, and that content block types are not on
      a list.
    - New section "Better than a VS Code dev container". Written from memory, the sentence about
      Microsoft's docs is not checked.


## Known gaps

- The table has no row for `--live --no-review`. It was in, and it is the worst mode. The `--no-review`
  row says "files can run on arrival", which is true for the live one only.
- "The review is weaker than it looks", points 1 to 3: nothing changed. The model and the prompt are
  public, it is one call over one diff. The README says so in the last column and no longer calls the
  review a wall.
- `code_execution_` is on the list of the proxy. Not checked what that sandbox can reach.


## Not done

- Web search as a channel in both directions. Not measured, it still passes.
- The four options of `devlog/20261229-no-network/colima-network.md`: `--port-forwarder none`, the VM's network closed on the
  Mac, gVisor.
- `review_examples.py` after the change of the default.


## Found after

The image build. Third party code runs there as root, with the network, before the cage exists. See
`devlog/20261230-criticism4/the-big-docker-build-problem.md`.
