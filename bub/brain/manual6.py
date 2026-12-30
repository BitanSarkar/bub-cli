"""The right piece of the right manual (30 December 2026). Until now: git got the manual of git instead of git-grep, docker and aws got none, and the examples section was hardly ever shown.
For every program of a draft: the help of its exact subcommand, the examples that fit, the options that fit, all options in short. Nothing here is a list of tools: man is asked first, then the program's own --help, in a sandbox that can neither write nor use the network."""
import collections, functools, math, os, re, shlex, shutil, signal, subprocess, sys, threading
import fitting
CAGE = '(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper"))(deny appleevent-send)(deny signal (target others))'
ENV = dict(os.environ, MANPAGER='cat', PAGER='cat', AWS_PAGER='cat', GIT_PAGER='cat', MANWIDTH='110', TERM='dumb', NO_COLOR='1', COLUMNS='110', HOMEBREW_NO_AUTO_UPDATE='1')
clean = lambda t: re.sub(r'\x1b\[[0-9;]*[A-Za-z]|.\x08', '', t)
@functools.lru_cache(600)
def page(name):
    r = subprocess.run(['man', name], capture_output=True, text=True, errors='replace', env=ENV).stdout; return fitting.real_name(name, clean(r)) if len(r) > 200 else ''
MOST = 400_000  # characters. 30 December 2026: "yes -h" never ends; collecting all of it filled the memory and the owner's Mac crashed
def short_run(cmd, seconds=5):
    """What a program prints, at most MOST characters and a few seconds. Whatever wants more is stopped."""
    try: p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV, stdin=subprocess.DEVNULL, cwd='/', start_new_session=True)
    except OSError: return ''
    def stop():
        try: os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError): pass
    k = threading.Timer(seconds, stop); k.start(); out = b''
    try:
        while len(out) < MOST and (b := p.stdout.read(min(65536, MOST - len(out)))): out += b
    finally: k.cancel(); stop(); p.stdout.close(); p.wait()
    return '' if len(out) >= MOST and len(set(out[:20000].split(b'\n'))) < 5 else out.decode(errors='replace')  # the same line over and over is no help text
SYSTEM = ('/bin/', '/usr/bin/', '/sbin/', '/usr/sbin/', '/usr/libexec/', '/System/', '/Library/Apple/')
def startable(name):
    """The path of a program that may be started for its help, or ''. What belongs to macOS is never started, only its manual is read: some tools ignore --help and simply act (put the display to sleep, eject a disk). A script in the person's own folders is not started either, nobody knows what it does."""
    p = shutil.which(name)
    if not p or name in ('rm', 'dd', 'shutdown', 'reboot', 'halt', 'sudo', 'eval', 'exec', 'source'): return ''
    q = os.path.realpath(p)
    if any(z.startswith(SYSTEM) for z in (p, q)): return ''
    if q.startswith(os.path.expanduser('~') + '/') or p.startswith(os.path.expanduser('~') + '/'):
        try:
            with open(q, 'rb') as f:
                if f.read(2) == b'#!': return ''
        except OSError: return ''
    return p
def may_start(words, flag):
    """With subcommands only when the level above lists that word in its own help, so nothing is started with a word it does not know."""
    p = startable(words[0])
    if not p or len(words) == 1: return p
    return p if re.search(rf'(?<![\w-]){re.escape(words[-1])}(?![\w-])', helped(tuple(words[:-1]), flag)) else ''
@functools.lru_cache(600)
def helped(words, flag):
    """The program's own help, in the cage. Which programs may be started at all: may_start()."""
    p = may_start(words, flag)
    if not p: return ''
    t = short_run(['/usr/bin/sandbox-exec', '-p', CAGE, p, *words[1:], flag])
    t = clean(t); t = re.sub(r'(?m)^(\s*)\{ (-[^}]*?) \}', r'\1\2', t); return t if len(t) > 150 and not re.search(r'(?i)^\W*(\w+: )?(\[?error\]?\b|unknown|invalid|unrecogni[sz]ed)', t.strip()[:80]) and not re.search(r'arguments? (are|is) required', t[:300]) and not re.search(r'\[ERROR\]|(?i:unknown (option|command|flag))', t[:700]) else ''
def parts(cmd):
    """The programs of a command with the plain words behind them: ('docker', 'image', 'prune')."""
    out = []
    for s in re.split(r'\|\|?|&&|;|\n|\$\(|\)|`', re.sub(r"'[^']*'|\"[^\"]*\"", ' Q ', cmd)):
        w = s.split()
        while w and (re.match(r'^\w+=', w[0]) or w[0] in ('sudo', 'time', 'nohup', 'env', 'command', 'do', 'then', 'xargs', '(')): w = w[1:]
        if not w: continue
        t = os.path.basename(w[0].lstrip('(')); sub = []; k = 1
        while k < len(w):
            x = w[k]
            if x in ('-C', '--region', '--profile', '-n', '--namespace', '--context') and not sub: k += 2; continue
            if x.startswith('-') and not sub: k += 1; continue
            if not re.fullmatch(r'[a-z][a-z0-9-]+', x) or len(sub) == 2: break
            sub.append(x); k += 1
        if re.fullmatch(r'[\w.+-]+', t): out.append((t, *sub))
    return list(dict.fromkeys(out))
@functools.lru_cache(600)
def manual_of(w):
    """(name, text) of the deepest help there is for these words."""
    for n in range(len(w), 0, -1):
        if n > 1 and (t := page('-'.join(w[:n]))): return ' '.join(w[:n]), t
        if n > 1 and page(w[0]) == '' or n > 1 and re.search(r'(?i)subcommands?|\bCOMMANDS\b|<command>', page(w[0])[:6000] + page(w[0])[-3000:]):
            for f in ('--help', 'help'):
                t = helped(tuple(w[:n]), f)
                if t and (n == 1 or not (g := helped(tuple(w[:n - 1]), f)) or t != g) and not re.search(r'(?i)unknown (sub)?command|is not a .{0,20}command|no such command|invalid choice', t[:600]): return ' '.join(w[:n]), t + ('\n' + page(w[0]) if len(t) < 900 else '')
    t = page(w[0])
    if len(t) < 2500: t += '\n' + (helped((w[0],), '-h') or helped((w[0],), '--help'))
    return w[0], t
def score(P, q):
    W = [collections.Counter(fitting.words(z)) for z in P]; n = collections.Counter(w for c in W for w in c); avg = sum(sum(c.values()) for c in W) / max(1, len(W)) or 1; Q = set(fitting.words(q))
    return [sum(math.log(1 + (len(P) - n[w] + .5) / (n[w] + .5)) * c[w] * 2.2 / (c[w] + 1.2 * (.25 + .75 * sum(c.values()) / avg)) for w in Q if w in c) for c in W]
def examples(name, t, q, room=700):
    """The examples of the manual: the sentence and the command line under it."""
    m = re.search(r'(?ms)^\s{0,3}(?:EXAMPLES?|Examples?)\b:?[^\n]*\n(.*?)(?=^[A-Z][A-Z -]{3,}$|\Z)', t)
    if not m: return ''
    B = []; cur = []
    for l in m[1].split('\n'):
        if not l.strip():
            if cur and re.search(rf'(?m)^\s*(?:[$%#>]\s*)?{re.escape(name.split()[0])}\b', '\n'.join(cur)): B.append(cur); cur = []
            continue
        cur.append(l.strip())
    if cur: B.append(cur)
    p = re.compile(rf'(?:[$%#>]\s*)?(?:sudo )?{re.escape(name.split()[0])}\b\s'); B = [' / '.join(b[max(0, max(i for i, l in enumerate(b) if p.match(l)) - 3):])[:330] for b in B if any(p.match(l) for l in b)]
    if not B: return ''
    s = score(B, q); out = []; used = 0
    for i in sorted(range(len(B)), key=lambda i: (-s[i], i)):
        if used + len(B[i]) > room: continue
        out.append(i); used += len(B[i])
    return '\n'.join(B[i] for i in sorted(out))
def manual(cmds, q, room=1500, most=3):
    """The text for the section MANUAL for all programs of these drafts."""
    W = []; [W.append(w) for c in cmds if c and not c.startswith('ASK') for w in parts(c) if w not in W and w[0] not in ('cd', 'echo', 'head', 'tail', 'wc', 'grep', 'sort', 'Q') or 0]; W = W or [w for c in cmds if c and not c.startswith('ASK') for w in parts(c)[:1]]; out = []; names = set()
    for w in W:
        n, t = manual_of(w)
        if not t.strip() or n in names or len(names) >= most: continue
        names.add(n); len(fitting.CACHE) > 300 and fitting.CACHE.clear(); fitting.CACHE['\0' + n] = t; f = fitting.fitting('\0' + n, q, room - 300); syn = ' '.join(t[max(0, t.find('SYNOPSIS')):].split())[:300]; e = examples(n, t, q); o = fitting.options('\0' + n, 900); out.append(f'Help of {n}, which is installed:\n{f or syn}' + (f'\nExamples from its manual:\n{e}' if e else '') + (f'\nAll its options in short:\n{o}' if o else ''))
    return '\n'.join(out)
