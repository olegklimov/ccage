"""The review: one model call from the Mac reads the diff of a batch and flags files. The prompt is prompt_review.txt."""
import json, os, re, secrets, shutil, subprocess, tempfile, urllib.request

from ccage_base import ASK_ABOVE, NO_REVIEW_ABOVE, S, count, prompt, say

MODEL = 'claude-sonnet-5-6'
PROMPT = prompt('prompt_review.txt').strip()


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


def review_model(text):
    """One model call from the Mac. Returns the text of the answer, or what went wrong."""
    body = {'model': MODEL, 'max_tokens': 8000, 'output_config': {'effort': 'medium'},
            'messages': [{'role': 'user', 'content': text}]}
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
    """One model call. Returns path -> reason, empty for a clean OK. Anything else than a clean OK is flagged."""
    text = review_model(PROMPT.format(tag='diff-' + secrets.token_hex(8), diff=diff))
    lines = text.splitlines() or ['an empty answer']
    if lines[0] == 'OK':
        return {}
    found = {}
    for line in lines[1:]:
        for it in items:
            m = re.match(r'\W*(?:new/|old/)?%s\W*:\s*(.+)' % re.escape(it.path), line)
            if m:
                found[it.path] = 'review: ' + m[1][:300]
    # a verdict that names no file of the batch is about all of them
    return found or {it.path: 'review: ' + ' '.join(lines[:2])[:300] for it in items}


def review_judge(items, live, diff=None):
    """Returns (path -> reason, whether the diff is above 50k). At exit the diff is the quarantine's, and the
    review says when it starts and what it found."""
    flags = {it.path: 'not text, not an image' for it in items if it.kind == 'other'}
    texts = [it for it in items if it.kind in ('text', 'deleted')]
    if not S.review or not texts:
        return flags, False
    if diff is None:
        tmp = tempfile.mkdtemp(dir=S.state)
        try:
            diff = review_stage(texts, tmp)
        finally:
            shutil.rmtree(tmp)
    big = len(diff) > ASK_ABOVE
    if live and (flags or big):     # this batch waits for the exit, the review runs there
        return flags, big
    if len(diff) > NO_REVIEW_ABOVE:
        say('No AI review: the diff is %dk, the limit is %dk' % (len(diff) // 1000, NO_REVIEW_ABOVE // 1000))
        return flags, big
    if not live:
        say('reviewing %s (%dk of diff) with %s...' % (count(len(texts), 'text file'), len(diff) // 1000 + 1, MODEL))
    found = _review(texts, diff)
    flags.update(found)
    if not live:
        say('review: %s' % ('🚨 %d flagged' % len(found) if found else 'clean'))
    return flags, big
