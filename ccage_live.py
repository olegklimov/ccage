"""--live: a thread next to the running container. Every second it takes a batch from the container the way
the exit does, lets it arrive after a clean review, and copies the Mac's edits of tracked files into the container.

A flagged batch opens a dialog on the Mac. Anything that is not a clean arrival turns --live off: the container
goes on, and its changes wait for the question at exit.
"""
import io, os, subprocess, tarfile, time

from ccage_base import ASK_ABOVE, Refused, S, count, say, show, stamp
from ccage_vm_ops import VM_PUT, vm, vm_listing
from ccage_pull import pull_arrive, pull_batch
from ccage_review import review_judge


def _dialog(flags):
    text = '🚨 Flagged changes from the container "%s":\n\n%s\n\nAllow: they arrive on the Mac.\nKill: ' \
        'the container stops, you choose in the terminal.' % (S.cname, '\n'.join('%s: %s' % kv for kv in flags.items()))
    script = 'on run argv\ndisplay dialog (item 1 of argv) with title "ccage" buttons {"Kill", "Allow"} ' \
        'default button "Kill" with icon caution\nend run'
    p = subprocess.run(['osascript', '-e', script, show(text, nl=True)[:1500]], capture_output=True, text=True)
    return 'Allow' if 'returned:Allow' in p.stdout else 'Kill' if 'returned:Kill' in p.stdout else None


def _off(why):
    S.live, S.ask = False, True
    say('--live is off, both directions: %s. The container goes on, its changes wait for the exit' % why)


def _batch(items):
    flags, big = review_judge(items, live=True)
    other = [it.path for it in items if it.kind == 'other']
    if other or big:
        return _off('🚨 %s is not text, not an image' % show(other[0]) if other else 'a diff above %dk' % (ASK_ABOVE // 1000))
    if flags:
        answer = _dialog(flags)
        if answer != 'Allow':
            S.flags.update(flags)
            if answer == 'Kill':
                subprocess.run(S.docker + ['kill', 'ccage-' + S.cname], capture_output=True)
            return _off('🚨 flagged: %s' % show(' '.join(flags)))
    n = len(items) - len(pull_arrive(items))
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
