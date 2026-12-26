"""Splits one request into its clauses: what to do, where, which ones, what to leave out, and how to show it."""
KEYS = ['action', 'where', 'only', 'except', 'order', 'limit', 'show', 'also']
SCHEMA = dict(type='object', properties={k: dict(type='string') for k in KEYS}, required=KEYS)
PROMPT = """Split one request for a Mac terminal into its clauses. Copy the words of the request. Use an empty string for a clause that is not there. Never invent anything.
- action: the plain main request without the details below
- where: the folder or app it is about
- only: a condition the things must meet (type, size, date, name, more than, containing)
- except: things to leave out or keep safe (but not, without, except, skip, keep)
- order: which come first (newest, biggest, by cost lowest first, alphabetical, reverse)
- limit: how many (3, just the first, one)
- show: how the answer must look (only names, in MB, with dates, with line numbers, without saving)
- also: a second thing to do with the result (call it X, save as X, and then ...)
Example: list my downloads newest first but only pdfs over 2mb and just show the names
{"action":"list files","where":"my downloads","only":"pdfs over 2mb","except":"","order":"newest first","limit":"","show":"just the names","also":""}
Example: delete all logs in work except error.log
{"action":"delete all logs","where":"work","only":"logs","except":"error.log","order":"","limit":"","show":"","also":""}
Example: copy a.txt to the desktop and call it b.txt
{"action":"copy a.txt to the desktop","where":"","only":"","except":"","order":"","limit":"","show":"","also":"call it b.txt"}"""

import re
KIND = dict(pdf=['pdf'], video=['mp4', 'mov', 'mkv', 'avi', 'm4v', 'webm'], image=['jpg', 'jpeg', 'png', 'heic', 'gif', 'webp'], song=['mp3', 'm4a', 'wav', 'flac', 'aac'], zip=['zip'], csv=['csv'], json=['json'], log=['log'], txt=['txt'], mp3=['mp3'], mp4=['mp4'], png=['png'], jpg=['jpg', 'jpeg'], dmg=['dmg'], md=['md'])
KIND.update(photo=KIND['image'], picture=KIND['image'], movie=KIND['video'], music=KIND['song'])
FREE = set('a an the my me i it its is are that then than and but just only please with without from by on for of in to as so be do does show skip except not no first times time size sizes files file ones one them they this those these which what all any also dont ignore ignoring leave out keep who whose there'.split())
words = lambda s: set(re.findall(r'[a-z0-9][\w.-]*', s.lower().replace("'", '')))

def split(step, chat):
    """The clauses of one request, checked so that nothing was invented and nothing was lost."""
    try: r = chat(PROMPT, 'Request: ' + step, SCHEMA, n=200)
    except (ValueError, KeyError): return None
    have = words(step); out = {}
    for k in KEYS:
        v = (r.get(k) or '').strip()
        if v and not (words(v) - have - FREE - {'list', 'find', 'files'}): out[k] = v  # an invented clause is dropped
    if not out.get('action'): return None
    used = set().union(*(words(v) for v in out.values()))
    out['lost'] = ' '.join(w for w in re.findall(r'[\w.-]+', step) if w.lower() not in used and w.lower() not in FREE)
    a = out['action'].lower()
    for k in ('only', 'where', 'order', 'limit'):
        if k in out and k != 'where' and words(out[k]) <= words(a): del out[k]
    return out

def core(c):
    """The part to look up in the guide: the action with its order, amount and place."""
    s = c['action']
    if c.get('lost'): s += ' ' + c['lost']
    if c.get('where') and not words(c['where']) - FREE <= words(s): s += ' in ' + re.sub(r'^(in|inside|from|on|of)\s+', '', c['where'])
    if c.get('order'): s += ' ' + c['order']
    if c.get('limit') and re.search(r'\d', c['limit']): s += ', ' + c['limit']
    return s

def kinds(v):
    e = [x for k, xs in KIND.items() if re.search(rf'\b{k}s?\b(?!\.)', v.lower()) for x in xs]
    return list(dict.fromkeys(e))

def test(exts, no=False):
    t = f"-iname '*.{exts[0]}'" if len(exts) == 1 else r'\( ' + ' -o '.join(f"-iname '*.{x}'" for x in exts) + r' \)'
    return ('-not ' if no else '') + t

def put(cmd, cond):
    """Add a condition to a find, right after its fixed part."""
    m = re.match(r'find \S+(?: -maxdepth \d+| -mindepth \d+| -type f)*', cmd)
    return cmd[:m.end()] + ' ' + cond + cmd[m.end():] if m else None

def apply(cmd, key, v):
    """Handle one clause in plain code. Returns the new command, or None when it takes the model."""
    low = v.lower(); ls = re.fullmatch(r'ls( -\w+)?', cmd)
    if key in ('only', 'except'):
        no = key == 'except'; e = kinds(v); f = re.findall(r'[\w-]+\.[a-z]\w{0,4}\b', v)
        plain = not words(re.sub(r'\b(' + '|'.join(KIND) + r')s?\b', '', low)) - FREE
        if no and f and cmd.startswith('find') and not words(low) - FREE - {x.lower() for x in f}:
            for x in f: cmd = put(cmd, f"-not -name '{x}'")
            return cmd
        if no and re.search(r'\bhidden\b', low) and cmd.startswith('find'): return put(cmd, "-not -name '.*'")
        if no and 'screenshot' in low and cmd.startswith('find'): return put(cmd, "-not -iname 'Screenshot*'")
        if no and 'screenshot' in low and ls: return "find . -maxdepth 1 -not -name '.*' -not -name . -not -iname 'Screenshot*' | sed 's#.*/##' | sort"
        if e and plain and cmd.startswith('find'): return cmd if not no and all(f"*.{x}'" in cmd for x in e) else put(cmd, test(e, no))
        if e and plain and ls: return "find . -maxdepth 1 -type f " + test(e, no) + (" -exec ls" + (ls[1] or ' -1') + ' {} +')
        if no and re.search(r'\bheader\b', low): return cmd if re.search(r'NR>1|NR==1|tail -n \+2', cmd) else cmd + ' | tail -n +2'
        m = re.search(r'older than (\d+) days?.*(?:younger|newer) than (\d+) days?', low)
        if m and cmd.startswith('find'): return put(re.sub(r' -mtime \+?-?\d+', '', cmd), f'-mtime +{m[1]} -mtime -{m[2]}')
    if key == 'show':
        if re.search(r'\bheader\b', low): return apply(cmd, 'except', v)
        if re.search(r'\bnames?\b', low) and not re.search(r'message', low):
            if re.search(r'^(find|ls)\b', cmd): return cmd if re.fullmatch(r'ls( -[t1r]+)?( \| head -n \d+)?', cmd) else re.sub(r'^ls -l(\w*)$', r'ls -1\1', cmd) if ls else cmd + " | sed 's#.*/##'"
            if cmd.startswith('git status'): return "git status --porcelain | cut -c4-"
            if cmd.startswith('git diff'): return cmd.replace('git diff', 'git diff --name-only', 1)
            if cmd.startswith('lsof'): return cmd.split(' | ')[0] + " | awk 'NR>1 {print $1}' | sort -u"
            if cmd.startswith('ps -Aceo'): return re.sub(r'ps -Aceo \S+', 'ps -Aceo comm', cmd) + ' | tail -n +2' if ' -m' in cmd or ' -r' in cmd else None
        if re.search(r'\bdates?\b', low) and cmd.startswith('git log'): return cmd.replace('--oneline', "--date=short --format='%h %ad %s'")
        if re.search(r'\bdates?\b', low) and cmd == 'ls': return 'ls -l'
        if re.search(r'\bmessages?\b', low) and re.match(r'git (log|show)', cmd): n = re.search(r'-n (\d+)', cmd); return f"git log -n {n[1] if n else 1} --format=%s"
        if re.search(r'\bline numbers?\b', low):
            if cmd.startswith('cat '): return cmd.replace('cat ', 'cat -n ', 1)
            if cmd.startswith('grep') and re.match(r'grep -\w*n', cmd): return cmd
    if key == 'also':
        m = re.search(r'(?:call|name|save|rename)\s+(?:it|them|the copy)?\s*(?:as\s+)?(?:on \S+ \S+ as\s+)?([\w-]+\.[a-z]\w{0,4})$', low) and re.search(r'([\w-]+\.\w{1,5})$', v)
        if m:
            if re.match(r'(cp|mv) -n .*/$', cmd): return cmd + m[1]
            if cmd.startswith('ditto'): return re.sub(r'/[^/ ]+\.zip$', '/' + m[1], cmd)
            if cmd.startswith('curl -fLO '): return cmd.replace('curl -fLO ', f'curl -fL -o {m[1]} ', 1)
    if key == 'limit':
        m = re.search(r'\d+', v)
        if m and cmd.startswith('ping'): return re.sub(r'-c \d+', f'-c {m[0]}', cmd)
        if m and re.search(r'head -n \d+|-n \d+', cmd): return re.sub(r'(head -n|-n) \d+', rf'\1 {m[0]}', cmd, count=1)
        if m and re.search(r'\| sort|^ls', cmd): return cmd + f' | head -n {m[0]}'
    return None
