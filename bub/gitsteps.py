"""Several git steps in one sentence, worked out without the model. Only when every part of the sentence is understood; otherwise the model gets the whole request."""
import os, re, shlex, subprocess
B = r'(?P<{}>[A-Za-z0-9][\w./#-]*)'
SWITCH = re.compile(r'(?:go ?(?:back )?to|goto|switch (?:back )?to|check ?out|move to|change to|be on|jump to)(?: to)?(?: the| my)?(?: branch)?(?: called| named)? ' + B.format('b') + r'(?P<w> branch)?')
PULL = re.compile(r'(?:git )?(?:(?:take|get|do|make|grab|fetch|pull)(?: (?:a|the|in|down|all|git))*(?: (?:latest|newest|recent|new))?(?: (?:pull|changes|code|version|updates?|commits|state|stuff))?|pull it|update it)(?: from(?: the)? (?:' + B.format('b') + r')(?: branch)?)?')
NEW = re.compile(r'(?:create|make|start|open|cut|add)(?: me)?(?: an?| the)?(?: new)?(?: git)?(?: (?P<n1>[A-Za-z0-9][\w./#-]*))? branch(?: called| named| with (?:the )?name)?(?: (?!from\b|off\b|based\b|out\b)' + B.format('n2') + r')?(?: (?:from|off|off of|based on|out of)(?: the)?(?: latest)? ' + B.format('b') + r'(?: branch)?)?(?: and (?:switch|go) to it)?')
LINE = re.compile(r'(?:add|append|put|write|insert)(?: (?:1|one|a|an|the|this|another))?(?: (?:new|single|extra))?(?: (?:line|text|sentence|words?))?(?: (?:saying|that says|with|with the text))?(?: (?P<q1>\x00\d+\x00))? (?:to|in|into|at the end of|to the end of)(?: the| my)?(?: file)? (?P<f>[\w./-]+)(?: file)?(?:(?: saying| that says| with| with the text|:)? (?P<q2>\x00\d+\x00))?')
COMMIT = re.compile(r'(?:git )?commit(?: (?:it|this|that|them|the changes?|my changes?|changes|(?P<all>everything|all|all changes)))?(?P<m> (?:with|using)(?: an?| the)?(?: \w+)?(?: commit)? message(?: (?P<q>\x00\d+\x00))?| (?P<q0>\x00\d+\x00))?')
PUSH = re.compile(r'(?:git )?push(?: (?:it|this|that|them|the (?:new )?branch|the changes?|my changes?|everything|changes))?(?: (?:to|on)(?: the)? (?:origin|remote|github|server))?(?: (?:with|using)(?: an?| the)?(?: \w+)?(?: commit)? message(?: (?P<q>\x00\d+\x00))?)?')
MERGE = re.compile(r'(?:git )?merge(?: the)? ' + B.format('b') + r'(?: branch)?(?: into (?:it|this|this branch|my branch|the current branch|the new branch))?')
def git(at, *a):
    try: p = subprocess.run(['git', '-C', at, *a], capture_output=True, text=True, timeout=5); return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired): return None
def servers(at): return (git(at, 'remote') or '').split()
def folder(text, locate):
    """"go to X folder in Y": (the folder, the rest of the sentence)."""
    m = re.match(r'(?i)\s*(?:please |hey |can you |could you )*(?:go ?(?:in)?to|cd(?: in)?(?: to)?|open|jump to|navigate to|in|inside)\s+(?:the |my )?(?:folder |directory |repo |project )?(?P<x>[\w.+-]+)(?P<f> (?:folder|directory|dir|repo|project))?(?: (?:in|inside|under|of)(?: the| my)? (?P<y>[\w.+-]+)(?: folder| directory)?)?\s*(?:,\s*(?:and |then )*|\s(?:and then|and|then)\s)', text)
    if not m: return None, text
    full = lambda p: os.path.abspath(os.path.expanduser(p)) if p else None; at = None
    if m['y']:
        base = full(locate(m['y'], True, True)) or (os.getcwd() if os.path.basename(os.getcwd()).lower() == m['y'].lower() else None)
        if not base: return None, text
        at = next((os.path.join(base, d) for d in sorted(os.listdir(base)) if d.lower() == m['x'].lower() and os.path.isdir(os.path.join(base, d))), None)
    elif os.path.basename(os.getcwd()).lower() == m['x'].lower(): at = os.getcwd()
    else: at = full(locate(m['x'], True, True))
    return (at, text[m.end():]) if at and os.path.isdir(at) else (None, text)
def plan(request, locate):
    """None when this is not a clear list of git steps, else dict(at, cmds) or dict(question)."""
    if not re.search(r'(?i)\b(?:branch|commit|push|pull|merge|checkout)\b', request): return None
    Q = []; keep = lambda m: Q.append(m[1] or m[2] or m[3]) or f'\0{len(Q) - 1}\0'
    text = re.sub(r'"([^"\n]+)"|\u201c([^\u201d\n]+)\u201d|(?<!\w)\'([^\'\n]+)\'(?!\w)', keep, request.strip()); text = re.sub(r'\s+', ' ', text).rstrip(' .?!')
    at, rest = folder(text, locate); at = at or os.getcwd(); top = git(at, 'rev-parse', '--show-toplevel')
    if not top: return None
    rest = re.sub(r'(?i)^(?:please |hey |can you |could you |now )+', '', rest)
    parts = [p for x in re.split(r'(?i)\s*[,;]\s*|\s+(?:and then|and also|then|and|after that)\s+', rest) if (p := re.sub(r'(?i)^(?:and |then |also |please |finally |after that )+', '', x).strip())]
    names = lambda *r: {x.split('/', 1)[1] if r[0] != 'refs/heads' and '/' in x else x for x in (git(at, 'for-each-ref', '--format=%(refname:short)', *r) or '').split()}
    here, there = names('refs/heads'), names('refs/remotes'); now = git(at, 'branch', '--show-current'); on = None; new = None; edits = []; C = []; asked = [Q[int(m[1])] for m in re.finditer(r'message (?:\x00(\d+)\x00)', text)]
    ask = []  # a question is only asked when every other part is clear
    S = servers(at); srv = 'origin' if 'origin' in S or not S else S[0]; left = []
    real = lambda b: next((x for x in here | there if x.lower() == b.lower()), None)
    for p in parts:
        full = lambda r: re.fullmatch(r.pattern, p, re.I)
        if (m := full(NEW)) and (m['n1'] or m['n2']):
            n = m['n2'] or m['n1']
            if n.lower() in ('new', 'git', 'it', 'from'): return None
            if real(n): ask.append(f'There is already a branch called {n}. Should I switch to it, or use another name?')
            b = m['b'] and real(m['b'])
            if m['b'] and not b: ask.append(f'There is no branch called {m["b"]} here. Which one should the new branch start from?')
            C.append(f'git switch -c {shlex.quote(n)}' + (f' {shlex.quote(b)}' if b and b != on else '')); on = new = n
        elif (m := full(SWITCH)) and (m['w'] or real(m['b']) or ' branch' in p):
            b = real(m['b'])
            if not b: ask.append(f'There is no branch called {m["b"]} here. Which one do you mean?'); continue
            C.append(f'git switch {shlex.quote(b)}'); on = b
        elif (m := full(PULL)) and re.search(r'(?i)pull|latest|newest|update|fetch', p):
            if not S: left.append('pull'); continue  # looked up, not guessed: without a server every pull fails
            b = m['b'] and m['b'].lower() not in ('origin', 'remote', 'github', 'server', 'git') and real(m['b']); cur = on or now
            if b in (None, '', False, cur) and cur in there and not git(at, 'rev-parse', '--abbrev-ref', cur + '@{u}'): b = cur; cur = ''  # git does not know yet where this branch belongs
            C.append(f'git pull {srv} {shlex.quote(b)}' if b and b != cur else 'git pull')
        elif (m := full(LINE)) and (m['q1'] or m['q2']):
            f = m['f']; d = os.path.join(at, os.path.dirname(f))
            if not os.path.isdir(d): return None
            f = next((os.path.join(os.path.dirname(f), x) for x in os.listdir(d) if x.lower() == os.path.basename(f).lower()), f); path = os.path.join(at, f); end = b'\n'
            if os.path.isfile(path) and os.path.getsize(path):
                with open(path, 'rb') as h: h.seek(-1, 2); end = h.read(1)
            C.append(f"printf '{'' if end == chr(10).encode() else chr(92) + 'n'}%s\\n' {shlex.quote(Q[int((m['q1'] or m['q2']).strip(chr(0)))])} >> {shlex.quote(f)}"); edits.append(f)
        elif (m := full(COMMIT)):
            q = m['q'] or m['q0']; msg = Q[int(q.strip('\0'))] if q else asked[0] if asked else f"Add a line to {', '.join(dict.fromkeys(edits))}" if edits else None
            if not msg: ask.append('What should the commit message say?'); continue
            C.append('git add ' + (' '.join(shlex.quote(x) for x in dict.fromkeys(edits)) if edits and not m['all'] else '-A')); C.append(f'git commit -m {shlex.quote(msg)}')
        elif full(PUSH):
            if not S: left.append('push'); continue
            b = new or on or now; C.append(f'git push -u {srv} {shlex.quote(b)}' if b and b not in there else 'git push')
        elif (m := full(MERGE)) and real(m['b']): C.append(f'git merge {shlex.quote(real(m["b"]))}')
        else: return None
    if ask: return dict(question=ask[0])
    if left:
        why = f"{os.path.basename(at)} has no server yet (git remote is empty)"; what = ' and '.join(dict.fromkeys(left))
        return dict(at=at, cmds=C, note=f'{why}, so I leave out: {what}') if C else dict(at=at, cmds=[], bad=f'{why}, so there is nothing to {what}. To add one: git remote add origin ADDRESS')
    return dict(at=at, cmds=C) if len(C) > 1 else None
def trouble(was, wrong, after=()):
    """Failures of git with one known cause that can be looked up: (commands, why), or None. "after" are the steps that were still to come."""
    after = list(after)
    if m := re.search(r"'([^'\n]+)' is already (?:used by worktree|checked out) at '([^'\n]+)'", wrong):
        if os.path.isdir(m[2]): return [f'git worktree remove {shlex.quote(m[2])}', was] + after, f'{m[1]} is open in a second folder, {m[2]}. This deletes that folder; git refuses when unsaved changes are in it'
        return ['git worktree prune', was] + after, f'{m[1]} was open in a second folder that is gone. Only the note about it is removed, nothing gets lost'
    needs = re.compile(r'git (?:pull|push|fetch)\b')
    if needs.match(was) and git('.', 'rev-parse', '--git-dir') and not servers('.'):
        return [c for c in after if not needs.match(c)], 'this folder has no server yet (git remote is empty), so there is nothing to pull or push. To add one: git remote add origin ADDRESS'
