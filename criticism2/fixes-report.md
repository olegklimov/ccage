# Fixes report for criticism2/fable5-2.md

Nothing is implemented yet. This round was a design discussion, the plan is in fixes-plan.md.


## State of the code today

- The exit audit from criticism1 warns about a new `.git` (any spelling, any depth) and a changed root `.git`.
- No trap: a killed launcher prints nothing.
- Nothing is stored between sessions: the next start prints nothing.
- No check of `core.hooksPath`, no check of ignored paths, no `ccage audit`.


## Done in code

Nothing.


## Done in docs

Nothing.


## Not done

Everything in fixes-plan.md: F1 to F6, D1 to D6, and the two open decisions. The order is at the end of the
plan.
