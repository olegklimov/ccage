# CCage - to copy-paste into projects

This session might run in a Docker container started by `ccage` on the user's Mac. It's supposed to be good isolation from host,
test it if the user explicitly tells you to. Docs here https://github.com/olegklimov/ccage, in short:

- The `.git` directory is read-only. You can't commit, make a branch, switch branch. If you really want to, you can
clone project to /tmp and switch branches there, but it's slow on big projects and anything in /tmp will disappear on session exit.
- You can change Dockerfile (probably a stripped production environment) and Dockerfile.ccage (this development environment) if you
need dependencies. But both involve forced quarantine and review by user, which is slow, then needs container rebuild, to test something quickly
use /tmp instead.
- The user can participare in development if this container was started with `ccage --live`. Edits travel both directions, what you edit goes to live auto review.
- Only files not filtered by .gitignore travel between this container and host (--live or not).
- Network is restricted to common installation domains like deb.debian.org, and a small whitelist the user has allowed, published listening ports work.

Triggers forced quarantine if created or modified:
- Binary files like .zip, and images unless their type (`*.png`) is in Dockerfile.ccage.accept
- Any files starting with dot (like .gitignore itself)
- Dockerfile*
- Any file type that is not in Dockerfile.ccage.accept

With `--live`, the first such file also turns the live mode off until the session ends.

If you change those files, make all changes at once so it's 1 big quarantine and review, not several. If any doubt, experiment in /tmp and make one precise edit.

On the other hand, .gitignore-ed files can be any filename and format, no one cares. The .gitignore on the user's Mac
decides what is ignored: your edit of .gitignore does not count until the user takes it from the quarantine.
