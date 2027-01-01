# Plan

After the first real use. The agent in the container and the user on the Mac both need one simple answer to
"where did my file go". `CCAGE_AGENT.md` is the text of that answer for the agent, this plan makes the code
agree with it.


## Three outcomes, one rule each

Every changed file ends in one of three places, decided by its name and type alone, before any model call:

1. **Not copied, nobody cares.** What git ignores: build output, `node_modules`, caches. Any name, any format.
   Stays in the VM. Works this way today.
2. **Forced quarantine.** The file waits outside the project for the user, whatever `Dockerfile.ccage.accept`
   says and whatever the review thinks. See the list below.
3. **Accepted after a clean auto review.** File types of `Dockerfile.ccage.accept`.

The list at exit should show these as three different things. Today a `.zip` gets a red ❌ with "not text, not
an image", the same mark as an attack. A forced quarantine is not an accusation: it gets its own mark and a
reason in plain words ("a Dockerfile", "a dot-file", "a binary file").


## Forced quarantine (or branch, or delete, but not accept)

Now Dockerfile* and dot-files are ignored, agent in container can't change it.

Want forced quarantine instead.

Binary files need to trigger forced quarantine.

Read CCAGE_AGENT.md how it should work.


## Images

Today an image arrives without a review and without being on any list, on the word of its extension and first
bytes. New:

- An image is accepted only when its pattern is in `Dockerfile.ccage.accept`, like any other file type.
  Otherwise it is a binary file: forced quarantine.
- If it is in Dockerfile.ccage.accept , run Sonnet again to look at what's in the image. Maybe secret
  instructions LOL? If Sonnet does not see it as image at all, then don't trust it.
- A generated `Dockerfile.ccage.accept` always has `*.jpg`, `*.jpeg`, `*.png`, and a commented `#*.webp` with one
  line why: a newer format, its decoder had a buffer overflow in 2023 (CVE-2023-4863), uncomment if user wants it.
- Images stripped of the executable bit
- If --no-review then just follow Dockerfile.ccage.accept , motivation is simple: if's there a safe format it's jpeg, internet was a dangerous place for decades.
- Too big or too many. Images >10 too many Sonnet calls, >10M any image it's something ridiculous => go to quarantine or delete.


## One rule for the whole run

`--live` sends safe files until an unsafe file is found, then it stops. Everything the run changed goes to the
quarantine, the safe files included, sent or not. Without `--live` the same at exit: one unsafe file and the
whole run waits in the quarantine.


## Questions for the user

1. `CCAGE_AGENT.md` says the network has "common installation domains" and that published ports work. The code
   has only the hosts of `Dockerfile.ccage.hosts`, and a port is published only when the user passes `-p`. Change
   the text, or should ccage have a built-in list?
   My default: change the text and point the agent at `Dockerfile.ccage.hosts`, it can read that file.

   ANSWER: "common installation domains" is what generated Dockerfile.ccage.hosts ususally contains, don't overthink

2. `Dockerfile*` covers `Dockerfile.ccage.hosts` and `Dockerfile.ccage.accept`. The container can then propose
   a new host or a new file type, and your `cp` from the quarantine makes it real. ccage shows
   `Dockerfile.ccage` again before a rebuild, but a change of the two lists alone is shown nowhere again, the
   start prints only how many lines they have. Quarantine for all three with a reason that says what the file
   opens (my default), or keep the two lists never copied?

   ANSWER: wtf you can tell this about anything, any change in any file, just as dangerous, no reason to concentrate on one file or the other

3. `CLAUDE.md` and `AGENTS.md` wait for you today whatever the list says, and `CCAGE_AGENT.md` does not tell
   the agent. Keep it and add the line (my default: they steer the next agent on the Mac, the one that reads
   the quarantine included), or let `*.md` on the list take them?

   ANSWER: a normal `.md` file, `*.md` on the list takes them

4. I read "unsafe" as any file that cannot arrive by itself. Then one edit of `package.json` ends `--live` for
   the session. Today such a file waits for the exit and the rest keeps arriving. Is that the intent?

   ANSWER: yes, `--live` stops, and a Mac popup (yes it's weird for a console program) says "oops file X forces quarantine, don't worry continue
   your session, at exit you'll decide"


## From here to there

Already as wanted: what git ignores stays in the VM, `--no-review` follows the list, and at exit one file
that cannot arrive holds the whole run, with what `--live` copied earlier included in the quarantine.

What changes, in the order of work:

1. **One decision per file, made where it is fetched from the VM.** A file is either on the list or has a
   reason in plain words why it waits. Today that is spread over three places: the yes/no of the list, "not
   text, not an image" made inside the review, and the names that are never copied. The reasons, first match
   wins: a dot-file, a Dockerfile, a binary file, an image too big, excluded by a `!`
   line, not in `Dockerfile.ccage.accept`. `Dockerfile.ccage` and its two lists leave "never copied" for
   "a Dockerfile".
2. **Three marks in the list at exit.** ✅ the review read it and found nothing. ❌ the review calls it an
   attack, nothing else gives this mark. ✋ it waits for you, with the reason from step 1. "A tool runs this
   file by itself" moves from ❌ to ✋. The review still reads every text file, the waiting ones too: its line
   helps you choose between quarantine, branch and delete, and it can turn ✋ into ❌, never into ✅. The hint
   to edit `Dockerfile.ccage.accept` names only files the list could take.
3. **Images become a file type on the list.** One model call per listed image, answered like the text review:
   a line about what the picture shows, and a reason when it carries text that instructs a reader. A failed
   call is ❌, that covers a file the API cannot decode. More than 10 images to look at in one go: no calls,
   ✋. The executable bit is dropped at fetch, so project, quarantine and branch agree (the branch keeps it
   today). ccage itself adds the image lines to a generated list.
4. **`--live` stops at the first file that cannot arrive**, ✋ or ❌. A ✋ by name costs no model call. The
   dialog stays for ❌, a ✋ gets a Mac popup: the terminal is the container's.
5. **Texts.** `CCAGE_AGENT.md` also gets: the `.gitignore` on the Mac decides what is ignored, an edit of it in
   the container waits like any dot-file. README and `ccage help`.


## Decided, say if not

- A fourth place stays: what ccage cannot carry is not copied and gets a line at exit, as today. That is a
  `.git` inside the path (a git command started in the quarantine would run what its config names), a
  symlink, a name that is not UTF-8, a file above 20M.
- The image limit is 7.5M on disk: the API takes 10M per image, counted in base64. It holds with
  `--no-review` too, the limit of 10 images only when the review runs.
- An image that is not on the list says "not in Dockerfile.ccage.accept", so the hint covers it. A `.zip` says
  "a binary file", no line of the list can take it.
- A limit of the look, for the README: the model sees the first frame of an animation, and a big picture
  scaled down.
- What git ignores is not shown at exit: the VM keeps `node_modules` of every earlier run.


## Todo

- [x] one decision per file with its reason, `Dockerfile.ccage*` go to the quarantine -- DONE checked offline
- [x] the list at exit with ✅ ❌ ✋, the hint only where the list helps -- DONE checked offline
- [x] images: on the list only, the look, both limits, no executable bit -- DONE no real model call yet
- [x] generated `Dockerfile.ccage.accept` with the image lines -- DONE the generating call was not run
- [x] `--live` stops at the first file that cannot arrive -- DONE the popup is a one-button dialog, not seen on screen yet
- [x] `CCAGE_AGENT.md`, README, `ccage help` -- DONE the prompt for the agent on the Mac is unchanged (answer 2)
- [x] `mac-test-offline.py` here, then a real run: a zip, a Dockerfile, a dot-file, images on and off the
      list, a picture with instructions written in it, 11 images, `--live` -- FAILED offline part passes, the real run was not done
- [x] `after-trying-to-use-it-report.md` -- DONE


