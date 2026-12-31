"""--live: a thread next to the running container. Every second it takes a batch from the container the way
the exit does, lets the files of Dockerfile.ccage.accept arrive after a clean review, and copies the Mac's edits
of tracked files into the container. A file that is not on that list, or that a tool on the Mac runs by itself,
waits for the exit.

A flagged batch opens a dialog on the Mac and turns --live off: the container goes on, and its changes wait
for the question at exit.
"""
import io, os, subprocess, tarfile, time

from ccage_base import ASK_ABOVE, Refused, S, count, say, show, stamp
from ccage_vm_ops import VM_PUT, vm, vm_listing
from ccage_pull import pull_arrive, pull_batch
from ccage_review import review_judge


def _dialog(flags):
    """Tells about a flagged batch. True when the user wants the container killed."""
    text = '🚨 Flagged changes from the container "%s":\n\n%s\n\nNothing of this was copied into your project, and ' \
        'nothing more will be until the container exits.\nGo on: the container keeps working.\nKill: ' \
        'the container stops now.' % (S.cname, '\n'.join('%s: %s' % kv for kv in flags.items()))
    script = 'on run argv\ndisplay dialog (item 1 of argv) with title "ccage" buttons {"Kill", "Go on"} ' \
        'default button "Kill" with icon caution\nend run'
    p = subprocess.run(['osascript', '-e', script, show(text, nl=True)[:1500]], capture_output=True, text=True)
    return 'returned:Kill' in p.stdout


def _off(why):
    S.live, S.ask = False, True
    say('--live is off, both directions: %s. The container goes on, its changes wait for the exit' % why)


def _batch(items):
    """The files of Dockerfile.ccage.accept arrive after the review. The rest of the batch waits for the exit."""
    go = [it for it in items if it.auto and it.kind != 'other']
    if not go:
        return
    r = review_judge(go, live=True)
    if r.big:
        return _off('a diff above %dk' % (ASK_ABOVE // 1000))
    if r.flags:
        S.flags.update(r.flags)
        if _dialog(r.flags):
            subprocess.run(S.docker + ['kill', 'ccage-' + S.cname], capture_output=True)
        return _off('🚨 flagged: %s' % show(' '.join(r.flags)))
    for p, why in r.held.items():
        if p not in S.held:
            say('%s waits for the exit, %s' % (show(p), show(why)))
    S.held.update(r.held)
    go = [it for it in go if it.path not in r.held]
    n = len(go) - len(pull_arrive(go))
    if n:
        say('%s copied from the container into your project' % count(n))


def _sync_in():
    """Mac to container: tracked files whose mtime changed, written through the merged view."""
    out, n = io.BytesIO(), 0
    with tarfile.open(fileobj=out, mode='w') as tar:
        for p in S.tracked:
            now, f = stamp(p), os.path.join(S.root, p)
            if now is None or now == S.snap.get(p) or p in S.told or os.path.islink(f) or not os.path.isfile(f):
                continue
            info = tar.gettarinfo(f, arcname=p)
            info.uid, info.gid, info.uname, info.gname = 0, 0, '', ''
            with open(f, 'rb') as h:
                tar.addfile(info, h)
            S.snap[p], n = now, n + 1
    if n:
        vm(VM_PUT, data=out.getvalue())


def live_loop():
    """The thread. It ends when S.done is set or --live went off."""
    while S.live and not S.done.wait(1):
        try:
            upper = vm_listing()
            if any(S.seen.get(p) != sig for p, sig in upper.items()) or any(p.encode() not in upper for p in S.got):
                time.sleep(0.3)     # a write can finish, a flood of events becomes one batch
                items, mine, _ = pull_batch()
                for it in mine:
                    if it.path not in S.told:
                        S.told.add(it.path)
                        say('You and the container both changed %s, your project keeps your version until the exit' % show(it.path))
                if items:
                    _batch(items)
            if S.live:
                _sync_in()
        except Refused as e:
            if str(e) != S.last:
                S.last = str(e)
                say('Changes from the container were not copied this time: %s. The next try carries them again' % e)
        except Exception as e:
            _off('%s: %s' % (type(e).__name__, e))
