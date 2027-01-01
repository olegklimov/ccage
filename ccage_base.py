"""What every ccage module uses: the state of one run, the limits, how ccage talks to the terminal.

The modules, each imports only from the ones above it:
  ccage_base      this file
  ccage_vm_ops    what runs in the VM: the shell scripts, the wall, the start of the VM
  ccage_pull      one batch of changes from the container, and writing it into the project
  ccage_review    the model call that reads a batch
  ccage_live      --live
  ccage_image     Dockerfile.ccage, its hosts, the build
  ccage_cli       the command: the choice at exit, the quarantine, main()
ccage_proxy stands alone.
"""
import fcntl, os, subprocess, sys, threading, types

HOME = os.path.expanduser('~/Library/ccage')
MAX_PATH, MAX_FILE, MAX_FILES, MAX_TOTAL, PULL_TIMEOUT = 1024, 20 << 20, 5000, 200 << 20, 120
ASK_ABOVE, NO_REVIEW_ABOVE = 50_000, 200_000
# An image the review looks at: the API takes 10M per image counted in base64, and one model call per image
MAX_IMAGE, MAX_IMAGES = 7_500_000, 10
S = types.SimpleNamespace(
    live=False, review=False, noreview=False, network=False, cname='main',
    accept=([], []),    # Dockerfile.ccage.accept: the patterns that arrive without a question, and the ! ones
    held={},        # path -> why the review of --live made the file wait: a tool runs it by itself, too many images
    snap={},        # path -> (mtime, size) of the Mac's file when both sides last agreed on it
    tracked=[],     # what git tracked at start, the files --live copies into the container
    seen={},        # upper layer entry -> (type, size, ctime) that was already handled
    prune=set(),    # ignored directories of the upper layer, find does not walk them again
    got=set(),      # files that arrived in --live, watched for disappearing from the upper layer
    flags={},       # path -> reason, flagged in --live and not allowed
    bad={},         # path -> why it is never taken
    log={},         # path -> (first, last) change of it that arrived, for the list at exit
    origin='Existing',  # 'Written' when this run wrote Dockerfile.ccage, the word before its name when shown
    dnslog=0,      # the size of the DNS log in the VM when this run set the wall, refused names are after it
    told=set(), ask=False, prompted=False, arrived=0, last='', done=threading.Event())


class Refused(Exception):
    pass


def show(s, nl=False):
    """What the container named or a model said, safe to print."""
    return ''.join(c if c.isprintable() or (nl and c == '\n') else '?' for c in str(s))


def green(s, color=32):
    """A text ccage quotes as a whole: a file, a prompt for an agent."""
    return '\033[%dm%s\033[m' % (color, s) if sys.stderr.isatty() and not os.environ.get('NO_COLOR') else s


def red(s):
    return green(s, 31)


def count(n, what='file'):
    return '%d %s%s' % (n, what, '' if n == 1 else 's')


def say(msg):
    # \r: the terminal is raw while the container owns it
    sys.stderr.write('ccage: %s\r\n' % msg)
    sys.stderr.flush()


def die(msg):
    say(msg)
    sys.exit(1)


def git(*args, data=None, env=None, ok=(0,)):
    p = subprocess.run(['git', '-c', 'user.name=ccage', '-c', 'user.email=ccage@localhost'] + list(args),
                       cwd=S.root, input=data, env=env, capture_output=True)
    if p.returncode not in ok:
        raise Refused('git %s: %s' % (args[0], p.stderr.decode(errors='replace').strip()))
    return p.stdout


def stamp(path):
    try:
        st = os.lstat(os.path.join(S.root, path))
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def lock(name):
    f = open(os.path.join(S.state, name), 'w')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return None
    return f


def prompt(name):
    """The text of a prompt_*.txt, they lie next to this file."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding='utf-8') as f:
        return f.read()
