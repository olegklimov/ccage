## Priorities

Concentrate on description length.

README is read by humans.

Sizing down is more important than details.

No chatgpt-speak in this project ("X is not what breaks").

Have some theory of mind. Assume very approximate initial knowledge of the reader (of source files and README). You need to introduce
concepts and high level reasoning much more than whatever garbage happened when you tried X or Y.

Complexity is infinite in every direction, avoid it, rely on other software to delegate complexity, reduce code size of this project.

Projects like this NEED to be opinionated, directional, small, verifiable.


## Operating Devlogs

One directory per task, `devlog/YYYYMMDD-topic/`, potential files inside:

```
<model-name>.md     # what that model thinks after review on that topic
fixes-plan.md       # under 5kb design document to address some of the problems, does not have to be all, top-2 or even top-1 might be more practical if code is about to change a lot
fixes-report.md     # the only file details belong to, what did you try, what worked, what failed?
mac-test-thing1.sh  # traces how a test happened
```

The plan is your human interaction: keep the size of PLAN.md under 10kb or preferably smaller to keep it human readable.
It's a design document, don't add specifics into the PLAN. Specifics are especially important to avoid when the behavior should change, you think you
know how it should work by looking at the current code, but you don't. Let user review and edit the plan.

On a completed task, write a small report, your main goal there is to compress the context of completing the task into a
couple of paragraphs with names and file references, so next time you can only read that smaller report to understand what happened.

At the bottom of the plan there should be markdown todo checkboxes, after task completion add "-- DONE" or "-- FAILED" with a few words comment:

   - [x] Something to do one -- FAILED database is down
   - [x] Something to do two -- DONE had to bend the instructions that way to complete it


## Running Commands on Mac

- The user reviews every command. One short command with one purpose, no chains of `&&` and `;`.
  If you want to test something with longer code, save it into devlog as a file first.
- Files are changed with the edit tools, not with `sed` or python run in the shell.
- More relaxed running things in containers.


## Messages to the User

Exercise more theory of mind. This project's user (reader) runs ccage for the first time and has not read the source.
Write full plain sentences for that person, don't get hunged up on stupid details, be honest, state what is happening.

- No internal vocabulary, even from README, use words the user already has: the container, his project, the VM, a host, the name of a file.
- Say what a thing is for and what it protects from, start zero reader knowledge, summarize what's happening.
- Hint what the user can do about it: "you can add legit hosts to the file".
- Be honest, say what ccage does, the exact command printed might be helpful before you run that same command.
- A quoted file, command or prompt is printed whole, without indent, in green. A list of what went wrong is in red.


## Naming things

Short local names within a function. Names visible from outside are globally searchable: a proper name or a common prefix (`etl_add`, `etl_status`), not `add`.
