"""One batch of changes: what is taken from the upper layer of the container, and how it is written into the project.

pull_batch() lists the upper layer, refuses the paths that are never taken, and fetches the rest. An item of
a batch has path, data (None for a deletion), exe, the Mac's old and oldexe, kind: text, image, other or deleted,
and why: the reason in plain words why the file waits for the user in the quarantine, empty when
Dockerfile.ccage.accept lets it into the project after a clean review.
pull_arrive() is the only place that writes into the project.
"""
import fnmatch, functools, os, re, tempfile, types, unicodedata

from ccage_base import MAX_FILE, MAX_FILES, MAX_IMAGE, MAX_PATH, MAX_TOTAL, Refused, S, git, say, show, stamp
from ccage_vm_ops import VM_GET, vm, vm_listing, vm_parse

IMAGES = {'.jpg': b'\xff\xd8\xff', '.jpeg': b'\xff\xd8\xff', '.png': b'\x89PNG\r\n\x1a\n', '.webp': b'RIFF'}
ACCEPT_HEAD = '# glob syntax, everything here accepted after auto review, everything !marked like this forces quarantine'
ACCEPT_IMAGES = '''*.jpg
*.jpeg
*.png
# a newer format, its decoder had a buffer overflow in 2023 (CVE-2023-4863), uncomment if you want it
#*.webp'''
OFF_LIST = 'not in Dockerfile.ccage.accept'     # the one reason that an edit of the list can change


def pull_accept():
    """Reads Dockerfile.ccage.accept into S.accept. Returns False when the project has no such file."""
    try:
        with open(os.path.join(S.root, 'Dockerfile.ccage.accept'), encoding='utf-8') as f:
            pats = [s.strip() for s in f.read().splitlines() if s.strip() and not s.startswith('#')]
    except FileNotFoundError:
        return False
    except (OSError, UnicodeDecodeError) as e:
        raise Refused('Dockerfile.ccage.accept: %s' % e)
    bad = [s for s in pats if '/' in s or not s.lstrip('! ')]
    if bad or len(pats) > 200:
        raise Refused('Dockerfile.ccage.accept: a line is a pattern for a file name like *.py or !setup.py, without a /, 200 at most. It has: %s'
                      % show(' '.join(bad[:5])))
    S.accept = ([s for s in pats if s[0] != '!'], [s[1:].strip() for s in pats if s[0] == '!'])
    return True


def pull_why(path, kind, size=0):
    """Why a change of this file waits for the user, by its name and type alone. Empty: Dockerfile.ccage.accept
    lets it into the project after a clean review. The first three are forced, whatever the list says:
    a name that starts with a dot anywhere in the path (editor and tool configuration), Dockerfile*
    (the three files of ccage included), and a file that is neither text nor an image."""
    parts = path.split('/')
    name = _fold(parts[-1])
    hit = lambda pats: any(fnmatch.fnmatchcase(name, _fold(x)) for x in pats)
    if any(x.startswith('.') for x in parts):
        return 'a dot-file'
    if name.startswith('dockerfile'):
        return 'a Dockerfile'
    if kind == 'other':
        return 'a binary file'
    if hit(S.accept[1]):
        return 'excluded by a ! line of Dockerfile.ccage.accept'
    if not hit(S.accept[0]):
        return OFF_LIST
    if kind == 'image' and size > MAX_IMAGE:
        return 'an image above %.1fM' % (MAX_IMAGE / 1e6)
    return ''


def _dotgit(part):
    return re.sub(r'[^\x21-\x7e]', '', part).lower().rstrip('.') in ('.git', 'git~1')


@functools.lru_cache(None)
def pull_linked(d):
    """A symlink of the Mac on the way to d: a write there would leave the project."""
    return d != S.root and (os.path.islink(d) or pull_linked(os.path.dirname(d)))


def _ignored(paths):
    if not paths:
        return set()
    out = git('check-ignore', '-z', '--stdin', data='\0'.join(paths).encode() + b'\0', ok=(0, 1))
    return set(out.decode().split('\0'))


def _fold(path):
    """The Mac's file system takes two spellings of a name for one file."""
    return unicodedata.normalize('NFD', path).casefold()


def _kind_of(path, data):
    if data is None:
        return 'deleted'
    magic = IMAGES.get(os.path.splitext(path)[1].lower())
    if magic and data.startswith(magic) and (magic != b'RIFF' or data[8:12] == b'WEBP'):
        return 'image'
    try:
        data.decode()
    except UnicodeDecodeError:
        return 'other'
    return 'other' if b'\0' in data else 'text'


def pull_batch():
    """One batch: (changes that can arrive, changes the Mac has its own version of, upper layer entries done)."""
    upper = vm_listing()
    fresh = {p: sig for p, sig in upper.items() if S.seen.get(p) != sig}
    pull_linked.cache_clear()
    names, bad = {}, {}
    for raw, sig in fresh.items():
        try:
            p = raw.decode()
        except UnicodeDecodeError:
            bad[repr(raw)] = 'a name that is not UTF-8'
            continue
        if len(raw) > MAX_PATH or any(_dotgit(x) or x in ('', '.', '..') for x in p.split('/')):
            bad[p] = 'a .git in the path, or a path too long'
        elif pull_linked(os.path.dirname(os.path.join(S.root, p))):
            bad[p] = 'a symlink of the Mac on the way'
        else:
            names[p] = sig
    ign = _ignored([p + '/' * (sig[0] == 'd') for p, sig in names.items()])
    want, marks, white = set(), set(), set()
    for p, (t, size, _) in names.items():
        if p in ign or p + '/' in ign:
            if t == 'd':
                S.prune.add(p)
        elif t == 'f' and size <= MAX_FILE:
            want.add(p)
        elif t in 'cd':     # a whiteout, or a directory that can hide what was below it
            marks.add(p)
            white.update([p] * (t == 'c'))
        else:
            bad[p] = 'a file above %dM' % (MAX_FILE >> 20) if t == 'f' else 'a symlink or a special file'
    if len(want) > MAX_FILES:
        raise Refused('more than %d changed files' % MAX_FILES)
    gone = {p for p in S.got if p.encode() not in upper}
    under = {q for q in S.snap if any('/'.join(q.split('/')[:i]) in marks for i in range(1, q.count('/') + 2))}
    cands = (under | gone) - want
    items, mine, done = [], [], set(white)
    if want or cands:
        asked = sorted(want | cands)
        out = vm(VM_GET, data=b''.join(p.encode() + b'\0' for p in asked), limit=MAX_TOTAL + len(asked) * 2 * MAX_PATH)
        for t, p, data in vm_parse(out, asked):
            dst = os.path.join(S.root, p)
            if t == 'D' and (p in want or not os.path.lexists(dst)) or t != 'D' and p not in want:
                continue
            done.add(p)
            it = types.SimpleNamespace(path=p, data=None if t == 'D' else data, exe=t == 'X', old=None, oldexe=False)
            if os.path.isfile(dst) and not os.path.islink(dst):
                with open(dst, 'rb') as f:
                    it.old = f.read()
                it.oldexe = os.access(dst, os.X_OK)
            it.kind = _kind_of(p, it.data)
            it.why = pull_why(p, it.kind, len(it.data or b''))
            if it.kind == 'image':      # an image is never executable: in the project, the quarantine, the branch
                it.exe = False
            if it.data is not None and it.data == it.old and (it.exe == it.oldexe or it.kind == 'image'):
                continue
            (mine if stamp(p) != S.snap.get(p) else items).append(it)
    S.seen.update(fresh)
    S.bad.update(bad)
    S.got -= gone
    return items, mine, done


def pull_arrive(items):
    """Writes into the project. Returns the paths that could not be written."""
    failed = []
    for it in items:
        dst, d, tmp = os.path.join(S.root, it.path), S.root, None
        try:
            if it.data is None:
                os.unlink(dst)
            else:
                for part in it.path.split('/')[:-1]:
                    d = os.path.join(d, part)
                    if os.path.islink(d):
                        raise OSError('a symlink on the way')
                    if not os.path.isdir(d):
                        os.mkdir(d)
                fd, tmp = tempfile.mkstemp(dir=d, prefix='.ccage-')
                with os.fdopen(fd, 'wb') as f:
                    f.write(it.data)
                os.chmod(tmp, 0o755 if it.exe else 0o644)
                os.replace(tmp, dst)
                S.got.add(it.path)
            S.arrived += 1
            S.log[it.path] = (S.log.get(it.path, (it,))[0], it)
        except OSError as e:
            failed.append(it.path)
            say('%s did not arrive: %s' % (show(it.path), e))
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)
        S.snap[it.path] = stamp(it.path)
    return failed
