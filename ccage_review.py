"""The review: one model call from the Mac reads the diff of a batch. Per file it says whether the change looks
like an attack, whether a tool runs the file by itself, and what changed. The prompt is prompt_review_diff.txt.
An image of Dockerfile.ccage.accept gets a model call of its own, which looks at the picture: prompt_review_image.txt."""
import base64, json, os, secrets, shutil, subprocess, tempfile, types, urllib.request

from ccage_base import ASK_ABOVE, MAX_IMAGES, NO_REVIEW_ABOVE, S, count, prompt, say

MODEL = 'claude-sonnet-5-6'
PROMPT = prompt('prompt_review_diff.txt').strip()
LOOK = prompt('prompt_review_image.txt').strip()
LOOK_SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['summary', 'attack'],
               'properties': {'summary': {'type': 'string'}, 'attack': {'type': 'string'}}}
SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['files'], 'properties': {'files': {
    'type': 'array', 'items': {'type': 'object', 'additionalProperties': False,
                               'required': ['path', 'summary', 'attack', 'runs'],
                               'properties': {k: {'type': 'string'} for k in ('path', 'summary', 'attack', 'runs')}}}}}


def review_stage(items, where):
    """Writes old/ and new/ under where, nothing executable. Returns the diff of the text files, made by git."""
    diff = []
    for it in items:
        pair = []
        for side, data in (('old', it.old), ('new', it.data)):
            if data is None:
                pair.append('/dev/null')
                continue
            f = os.path.join(where, side, it.path)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, 'wb') as h:
                h.write(data)
            pair.append(side + '/' + it.path)
        if it.kind in ('text', 'deleted'):
            p = subprocess.run(['git', 'diff', '--no-index', '--no-ext-diff', '--no-textconv', '--no-color', '--'] + pair,
                               cwd=where, capture_output=True)
            diff.append(p.stdout.decode(errors='replace'))
            if it.exe and not it.oldexe:
                diff.append('# new/%s gets the executable bit\n' % it.path)
    return ''.join(diff)


def review_model(text, schema=None):
    """One model call from the Mac. text: a string, or a list of content blocks. Returns the text of the
    answer, or what went wrong. With a schema the answer is JSON of that shape."""
    body = {'model': MODEL, 'max_tokens': 8000, 'output_config': {'effort': 'medium'},
            'messages': [{'role': 'user', 'content': text}]}
    if schema:
        body['output_config']['format'] = {'type': 'json_schema', 'schema': schema}
    head = {'content-type': 'application/json', 'anthropic-version': '2026-10-21',
            'x-api-key': os.environ['ANTHROPIC_API_KEY']}
    try:
        req = urllib.request.Request('https://api.anthropic.com/v1/messages', json.dumps(body).encode(), head)
        with urllib.request.urlopen(req, timeout=300) as r:
            ans = json.load(r)
        if ans.get('stop_reason') != 'end_turn':
            return 'the model call stopped with %s' % ans.get('stop_reason')
        return ''.join(b.get('text', '') for b in ans['content'] if b.get('type') == 'text').strip()
    except Exception as e:
        return 'the model call failed: %s' % e


def _review(items, diff):
    """One model call. Returns three path -> text: flagged with the reason, run by a tool by itself with the
    tool, and a line about every change. An answer of another shape, or without a file, is a flag."""
    text = review_model(PROMPT.format(tag='diff-' + secrets.token_hex(8), diff=diff), SCHEMA)
    paths, flags, held, notes = {it.path for it in items}, {}, {}, {}
    try:
        for row in json.loads(text)['files']:
            p = row['path']
            if p not in paths and p[:4] in ('new/', 'old/'):
                p = p[4:]
            if p not in paths:
                continue
            notes[p] = row['summary'].strip()[:100]
            if row['attack'].strip():
                flags[p] = 'review: ' + row['attack'].strip()[:300]
            elif row['runs'].strip():
                held[p] = 'runs by itself: ' + row['runs'].strip()[:300]
    except (ValueError, KeyError, TypeError, AttributeError):
        return {p: 'review: ' + (text[:300] or 'an empty answer') for p in paths}, {}, {}
    flags.update({p: 'review: the answer does not have this file' for p in paths if p not in notes})
    return flags, held, notes


def _look(it):
    """One model call looks at one image. Returns (what it shows, why it is not an ordinary picture). A call
    that fails is a reason too: that is also a file the API could not read as an image."""
    kind = {'.png': 'image/png', '.webp': 'image/webp'}.get(os.path.splitext(it.path)[1].lower(), 'image/jpeg')
    text = review_model([{'type': 'image', 'source': {'type': 'base64', 'media_type': kind,
                                                      'data': base64.b64encode(it.data).decode()}},
                         {'type': 'text', 'text': LOOK}], LOOK_SCHEMA)
    try:
        row = json.loads(text)
        return row['summary'].strip()[:100], row['attack'].strip()[:300]
    except (ValueError, KeyError, TypeError, AttributeError):
        return '', text[:300] or 'an empty answer'


def review_judge(items, live, diff=None):
    """Returns flags and held (path -> reason), notes (path -> what changed) and big: the diff is above 50k.
    A flag is an attack. Held is a file that waits for the user without an accusation: a tool on the Mac
    runs it by itself, or there are too many images to look at. Text files are all read, the images only
    when Dockerfile.ccage.accept has them. At exit the diff is the quarantine's, and the review says when
    it starts."""
    r = types.SimpleNamespace(flags={}, held={}, notes={}, big=False)
    if not S.review:
        return r
    texts = [it for it in items if it.kind in ('text', 'deleted')]
    if texts:
        if diff is None:
            tmp = tempfile.mkdtemp(dir=S.state)
            try:
                diff = review_stage(texts, tmp)
            finally:
                shutil.rmtree(tmp)
        r.big = len(diff) > ASK_ABOVE
        if live and r.big:     # this batch waits for the exit, the review runs there
            return r
        if len(diff) > NO_REVIEW_ABOVE:
            say('No AI review: the diff is %dk, the limit is %dk' % (len(diff) // 1000, NO_REVIEW_ABOVE // 1000))
        else:
            if not live:
                say('Reviewing %s (%dk of diff) with %s...' % (count(len(texts), 'text file'), len(diff) // 1000 + 1, MODEL))
            r.flags, r.held, r.notes = _review(texts, diff)
    pics = [it for it in items if it.kind == 'image' and not it.why]
    if len(pics) > MAX_IMAGES:
        r.held.update({it.path: 'more than %d images at once, the review did not look at them' % MAX_IMAGES for it in pics})
    elif pics:
        if not live:
            say('Looking at %s with %s...' % (count(len(pics), 'image'), MODEL))
        for it in pics:
            r.notes[it.path], attack = _look(it)
            if attack:
                r.flags[it.path] = 'review: ' + attack
    return r
