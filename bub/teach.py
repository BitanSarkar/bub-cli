"""What the person taught Bub. One plain text file, my-answers.md, one line each:  what you say => what Bub takes
What stands on the right decides how it is used, nothing else has to be said:
  a whole command   show my disk => df -h                         taken when exactly this is said, without thinking
  one program       list files => eza                             preferred whenever these words are in the sentence
  anything else     music server => the running process tunesd    Bub knows it whenever these words are in the sentence
  forbidden         docker => forbidden                           Bub never uses it, whatever is asked"""
import os, re, shutil, subprocess
import learn, writer
FILE = os.path.dirname(os.path.abspath(__file__)) + '/my-answers.md'
HEAD = ['# What you taught Bub. One line each:  what you say => what Bub takes', '#   show my disk => df -h', '#   list files => eza', '#   music server => the running process tunesd', '#   docker => forbidden', '# Change or delete lines as you like. Lines with # are only notes.']
KEY = lambda q: re.sub(r'\s+', ' ', re.sub(r'[?!.,\s]+$', '', q.strip())).casefold()
bare = lambda t: t.strip()[1:-1].strip() if len(t.strip()) > 1 and t.strip()[0] == t.strip()[-1] and t.strip()[0] in '"\'' and t.strip()[1:-1].count(t.strip()[0]) == 0 else t.strip()
def lines():
    try: return open(FILE, encoding='utf-8').read().rstrip('\n').split('\n')
    except OSError: return list(HEAD)
def rows(): return [(a.strip(), b.strip()) for l in lines() if ' => ' in l and not l.lstrip().startswith('#') for a, b in [l.split(' => ', 1)] if a.strip() and b.strip()]
def write(L):
    with os.fdopen(os.open(FILE + '.tmp', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8') as f: f.write('\n'.join(L) + '\n')
    os.replace(FILE + '.tmp', FILE)
def keep(q, take):
    """Remembers it. A new line for the same words replaces the old one; nothing to take forgets it."""
    L = [l for l in lines() if l.lstrip().startswith('#') or ' => ' not in l or KEY(l.split(' => ', 1)[0]) != KEY(q)]; write(L + ([f"{' '.join(q.split())} => {take}"] if take else []))
there = lambda p: bool(p) and (p in writer.BUILTIN or bool(shutil.which(p)) or p in learn.SHELL or p in learn.aliases())
def kind(take):
    if take.strip().casefold() == STOP: return STOP
    t = take.strip(); w = (re.findall(r'^(?:sudo\s+)?(?:\w+=\S*\s+)*([\w./~+-]+)', t) or [''])[0]
    if re.fullmatch(r'[\w.+-]+', t) and there(t): return 'tool'
    if not there(w) and not w.startswith('./') and not (w.startswith(('./', '~/', '/')) and os.access(os.path.expanduser(w), os.X_OK) and os.path.isfile(os.path.expanduser(w))): return 'name'
    try: return 'command' if not subprocess.run(['/bin/zsh', '-fnc', t], capture_output=True, timeout=5).returncode else 'name'
    except (OSError, subprocess.TimeoutExpired): return 'name'
def own(q):
    """The command for exactly this sentence, or ''."""
    t = next((b for a, b in rows() if KEY(a) == KEY(q)), ''); return t if t and kind(t) not in ('name', STOP) else ''
def fits(q):
    """What was taught and belongs into this sentence: ([(name, meaning)], tool or '')."""
    k = f' {KEY(q)} '; names, tool = [], ''; stem = lambda t: {re.sub(r'(?<=\w{3})(ing|ed|es|s)$', '', w) for w in re.findall(r'[\w.-]+', t.casefold())} - {'the', 'a', 'an', 'my', 'all', 'me', 'in', 'of', 'to', 'for'}
    for a, b in sorted(rows(), key=lambda z: -len(z[0])):
        z = kind(b)
        if z == 'name' and re.search(rf'(?<![\w.-]){re.escape(KEY(a))}(?![\w-])', k): names.append((a, b))
        if z == 'tool' and not tool and stem(a) and stem(a) <= stem(q): tool = b
    return names, tool if tool and tool.casefold() not in KEY(q).split() else ''
def split(text):
    """What can be meant by "learn X use Y": [(X, Y)], the likeliest first. "=>" or "=" with spaces is never unclear."""
    if m := re.match(r'(.+?)\s+=>?\s+(.+)$', text): return [(bare(m[1]), bare(m[2]))]
    P = [(bare(text[:m.start()]), bare(text[m.end():])) for m in re.finditer(r'(?i)\s+use\s+', text)]; P = [(a, b) for a, b in P if a and b]; good = [p for p in P if kind(p[1]) != 'name']
    return good or P
def said(a, b):
    """One sentence about what this line does from now on."""
    z = kind(b); return f'When you say exactly "{a}", I take: {b}' if z == 'command' else f'For "{a}" I prefer: {b}' if z == 'tool' else f'When you say "{a}", you mean: {b}' + ('' if len(b.split()) > 1 or '/' in b or os.path.exists(b) else f'   ({b} is no program on this Mac, so I take it as a name)')

# ---- forbidden things: "docker => forbidden", "~/Documents/Taxes => forbidden"
STOP = 'forbidden'
def stops(): return [a for a, b in rows() if b.casefold() == STOP]
def tokens(cmd, cwd):
    """Every word of a command as the place it means, following cd on the way."""
    import shlex
    try: W = shlex.split(re.sub(r'([;&|()<>]+)', r' \1 ', cmd), posix=True)
    except ValueError: W = cmd.split()
    here = os.path.abspath(cwd); out = []
    for k, w in enumerate(W):
        w = re.sub(r'^--?[\w-]+=', '', w); p = os.path.normpath(os.path.join(here, os.path.expanduser(w.replace('$HOME', '~').rstrip('*').rstrip('/') or w)))
        out.append(p)
        if k and W[k - 1] == 'cd': here = p
    return out + [here]
def forbidden(cmd, cwd='.', looks=False):
    """What in this command the person has forbidden, or ''. A name counts wherever it stands as a word, a place for itself and everything in it; a folder above it only when something is changed."""
    P = None
    for x in stops():
        if '/' in x:
            P = tokens(cmd, cwd) if P is None else P; f = os.path.normpath(os.path.expanduser(x)); F = {f, os.path.realpath(f)}
            for k, p in enumerate(P):
                wide = not looks and k < len(P) - 1 and (re.search(r'\b(rm|rmdir|srm|trash|chmod|chown|chflags|find|rsync|zip|tar)\b', cmd) or re.search(r'\bmv\b', cmd) and k < len(P) - 2)  # a folder above it is deleted, moved or changed
                for q in {p, os.path.realpath(p)}:
                    if any(q == z or q.startswith(z + '/') or wide and z.startswith(q.rstrip('/') + '/') for z in F): return x
        elif re.search(rf'(?<![\w.]){re.escape(x)}(?:\.app)?(?!\w)', cmd.replace('\\ ', ' '), re.I): return x
    return ''
def places(x):
    """Where a named file or folder is: here, as a path, or in the index."""
    import names
    p = os.path.expanduser(x)
    if os.path.exists(p) and ('/' in x or not shutil.which(x)): return [os.path.abspath(p)]
    return [q for q in names.look(x)[:6]] if not there(x) else []
