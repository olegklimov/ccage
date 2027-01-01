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


