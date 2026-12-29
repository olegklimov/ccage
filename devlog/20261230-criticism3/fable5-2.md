# CCage review 3: the wall that matters is the one text walks through

Written 2026-12-30.

Verdict: the VM and the closed network hold. The cheap attack does not touch them. It writes text into the
project, and in the default mode text arrives on the Mac with no reader. The review has to be on by default,
and the flag has to be the one that takes it away: `--no-review`.

Read from `ccage.py` and the README. Nothing below was run.


## The attack people expect

Code in the container, a break into the VM, the network, a mothership with a strong model, a change crafted
to pass the review.

What is true about it:

1. The escape is the expensive step
    One capability, `no-new-privileges`, the default seccomp filter. The way out is a kernel flaw.

2. No filter has to be removed after it
    The rules reject what comes in from `docker0`. A root process in the VM is not behind them, it has the
    network at once.

3. The leak is done at that point
    The VM has the whole project mounted. One flaw is enough to send the code out, not a sequence of them.
    The README table and the "short of a sequence of zero day attacks" wording should say this.

4. The Mac is one more step away
    A second flaw (the hypervisor, virtiofs), or a service on `127.0.0.1` of the Mac that asks for no
    password. Or a change that arrives and is run, which is the attack below and needs no escape at all.


## The attack that is cheap

No escape, no network, no model at run time:

1. A rogue library runs in the container, in a test run or at import.
2. It adds a few lines to a file the Mac runs: `conftest.py`, a `Makefile`, a script in `package.json`,
   `.vscode/tasks.json`.
3. That is text. In the default mode text arrives at exit and nobody is asked: `finish()` calls `choose()`
   only when something is flagged, the diff is big, `--live` went off, or a review ran. The user sees one
   more line in a diffstat, between the agent's own changes.
4. The user runs the tests on the Mac. The payload is outside the cage, with the network and the home
   directory, and calls its mothership from there.

All three bullets of the README's Dangers section are open again after step 4. The cage delayed them by one
test run.


## By mode

- default: step 3 has no reader. This is the mode a new user runs.
- `--live`: the same, within a second, while the editor has the project open.
- `--review`: one Sonnet call reads the diff, then the user chooses. The only mode with two readers.
- `--review-and-accept`, `--live --review`: the model is the only reader.
- `--network`: the project can be sent out directly, steps 2 to 4 are not needed for a leak.


## The review is weaker than it looks

1. The reviewer is public
    The model name and the prompt are in this repository. An attacker tunes the payload against them at
    home and ships the version that passes. No strong model is needed at run time.

2. One call, one diff
    A payload split over two runs, or hidden in a big honest change, is read once and in a hurry.

3. Text that talks to the reviewer
    The prompt asks to flag it. That is a list of known tricks again.

It still stops the plain case, and the plain case is most of what will be met. So: on by default, and not
called a wall in the README.


## Not tested: web search as a two way channel

The proxy lets the server tool `web_search` pass. The container holds the proxy token, so a library can make
its own API calls. A query goes out to a search engine, and titles and URLs of an attacker's page come back.
That is a narrow channel in both directions without an escape. `plan-no-network.md` left it as an open
question. To measure before deciding.


## Proposal: `--no-review`

The rule from `plan-no-network.md`: the default is closed, and a flag opens it. "A flag that closes the
network would not protect: the run where it is forgotten is the one that leaks." The review is the same case
and has the flag the wrong way round.

P1. The review is on by default
    - `ccage`: at exit the model reads the text, then the user chooses. Today's `--review`.
    - `ccage --live`: each batch arrives after a clean review. Today's `--live --review`.

P2. `--no-review` takes it away
    - Text arrives unread, as today's default. One line at start says so, like `--network` does.
    - `--review` is gone. It dies with a message, the way `--accept-on-positive-review` does now.

P3. `--review-and-accept` needs a new name
    - With the review as the default, the flag only removes the question. `--accept`?
    - To decide: whether it should exist. It makes the model the only reader, see above.

P4. The subscription token
    - The review is an API call and needs `ANTHROPIC_API_KEY`. `CLAUDE_CODE_OAUTH_TOKEN` alone does not work.
    - With P1 such a user cannot start. To decide between:
        - refuse, and name `--no-review` in the message;
        - no model call, but always the question at exit, so that a person is the reader.
    - The second one keeps the rule (nothing arrives unread) without the API key. `--live` would then need
      the key or `--no-review`.

P5. The cost
    - One Sonnet call per exit, one per batch in `--live`. Diffs above 200k are not reviewed today, they
      are asked about. That stays.

P6. README
    - The table in "How strong it actually is?" gets the new rows: default, `--no-review`, `--live`,
      `--live --no-review`, `--network`.
    - The paragraph above the table says the lack of network stops a strong model. Add the catch: what it
      plants arrives, runs on the Mac, and has the network there.
    - Flags are only in `ccage help` since the Flags section was deleted. `--no-review` and `--network`
      should be named in the README next to what they take away.


## What a review cannot fix

- The quarantine and an independent agent on the Mac stay the strong path. That agent has time, tools and
  the whole project, the review has one call.
- A list of files the Mac runs (`conftest.py`, `Makefile`, ...) to always ask about would lose the same way
  the list in criticism2 lost: the agent reads it and picks another place.
