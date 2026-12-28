# CCage review: is it as good as advertised?

Verdict: the mechanisms the README describes are all in the code and do what it says, but three claims are
overstated and the .git cover may have a real hole.

Nothing below was run, it is all from reading the six files.


## Claimed defences

VM shares only the project, checked every launch
    Holds (ccage:123-136). It asks the guest what is mounted, not the Lima config what is exposed, and
    matches by mount path only.

No caps, no-new-privileges, not root, seccomp
    Holds for the default flags (ccage:159-168). DOCKER_ARGS comes after them, so an approved conf can
    override --user, and I believe no-new-privileges too.

ccage.conf does nothing until allowed
    Holds. The snapshot is taken before the diff, the copy is what gets sourced, and I found no race.

Dangerous DOCKER_ARGS "does not launch"
    Overstated, see vector 7.

.git cannot be read or written from inside
    Only for entries spelled exactly .git, present at launch, at most 4 levels deep. See vectors 1-3.

No ssh agent in the VM
    Holds at VM start. VM_ARGS comes after --ssh-agent=false (ccage:119-120), so VM_ARGS=(--ssh-agent)
    wins, and only ccage check would notice.

ccage check probes the real container
    Holds for the flags. It runs with the image's own sh, id and awk, and the agent writes the Dockerfile.

Launcher refuses to run from inside the project
    Holds.


## Other attack vectors, most serious first

### 1. .GIT on a case-insensitive volume (unverified)

Default APFS resolves .GIT to .git, but the Linux guest treats them as two names, and the cover sits on
only one.

- After gitout: the /dev/null bind covers one name of a regular file. I expect `cat .GIT` to read the
  pointer and a write to redirect it to a fake repository inside the project. That is host code execution
  at your next `git status`, from the container, which CCAGE.md says needs the VM.
- Directory mode: it depends on whether virtiofs gives .GIT the same inode as .git, which I cannot tell
  from here.
- Detection: ccage check would not see it, because `find -name .git` is case-sensitive.

### 2. A planted nested repository fires from the project root

The agent creates sub/.git with core.fsmonitor in its config. Your `git add -A` stages it as a gitlink, and
the next `git status` runs git inside it with that config.

- CCAGE.md only warns against running git in the subdirectory.
- The next launch hides the planted repository from the agent, and check prints ok for it.
- A bare-repository layout, a .GIT spelling, or depth 5 is never found (ccage:155).

### 3. Hooks that live in the worktree

With husky, pre-commit or lefthook, `git commit` on the Mac runs files the agent can write.

node_modules/.bin and .venv are gitignored, so your review with `git diff` never shows them, and editors'
language servers execute them too.

### 4. Mac loopback, LAN and VPN

CCAGE.md lists loopback first under "Open", but the README's "Not covered" line omits it.

It reaches debug ports, local databases with trust auth, and tunnels such as `kubectl proxy` or `ssh -L`.

### 5. The Dockerfile is outside allow

A change prints a build command with no diff. The build runs as root with default capabilities and without
no-new-privileges, which is the softest path into the VM.

In directory mode `COPY . .` also bakes .git into the image, where the agent can read it.

### 6. Approved conf pointing back into the project

ENV_FILES=(.env) gets sourced on the Mac at every launch (ccage:106) with no review, and nothing checks
that the path is outside $DIR.

Sourcing also happens in the launcher's own shell:

- an env file with a variable named KEY replaces the API key (ccage:105-107)
- an env file that sets PATH changes which docker runs

### 7. The DOCKER_ARGS check is a lint, not a wall (ccage:96)

These all pass:

    --privileged=true
    -v /:/vm
    -v /var/run:/x
    --user 0
    --security-opt no-new-privileges=false
    --uts=host
    --cgroupns=host

The conf is bash, so it could also just define a docker() function. Only the person reading the diff stands
in the way.

### 8. The terminal

After `exec docker run -it`, everything on screen is the agent's. It can print a fake "[ccage] ... Run:"
line, or write the clipboard on terminals that allow it.

### 9. Instructions that outlive the session

CLAUDE.md, .claude/ and the project's copy of CCAGE_AGENT.md are writable. They steer the next caged
session and any un-caged agent or editor you run there.

### 10. Isolation is per directory name, not per path

Two projects with the same basename share a profile, image tag and volumes once the first VM is stopped
(ccage:67,77).


## README against the repo

- "Tested, not assumed": CCAGE.md's "Not run" section says the launcher was never run against Colima, macOS
  or bash 3.2. No tests are committed.
- API key: setup never says ANTHROPIC_API_KEY is required, even for ccage check (ccage:112). There is no
  subscription login path.
- Not mentioned:
    - Sessions do not persist.
    - ccage-enter.sh hardcodes your model and settings for every user.
    - Each VM keeps 12 GB after exit.
    - A directory name with uppercase letters gives an invalid image tag.
- Your uncommitted edit removes "With CCage it has one project." That is the right call for directory mode,
  where an escape into the VM also reaches a writable .git.


## What to test first

This settles vector 1. Run it in a caged project, once before and once after gitout:

    ccage bash -c 'cat .GIT .GIT/HEAD 2>&1; ls -A .GIT 2>&1 | head -3'

If any real content prints, the cover is bypassed.


## Fixes I would make

- Audit after the session: drop the exec on ccage:181. When docker exits, scan case-insensitively for new
  git directories and verify the .git pointer and hooks. This catches vectors 1 and 2.
- Refuse case-insensitive volumes, or at least probe .GIT in check.
- Refuse ENV_FILES inside $DIR and read env files in a subshell.
- Put BAKED_FILES under allow.
- Replace the denylist with an allowlist (-p, named volumes, -e, --add-host).
- Verify host-side with docker inspect instead of the image's tools.
- Block host-gateway in the VM and make it a FAIL unless the conf opts in.
