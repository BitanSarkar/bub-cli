"""Learns a tool from its own help text at the moment it is needed: pick the tool, read --help, write the command, check the options.
Help is read inside the look sandbox (no writing outside a scratch folder, no internet), and kept so each tool is read once."""
import knowledge, settings
import json, os, re, shlex, shutil, subprocess, tempfile, time
import engine, manual, scope, toolbox
HERE = os.path.dirname(os.path.abspath(__file__)); STORE = os.environ.get('TH_HELP', os.path.join(HERE, '.help.json'))
SHELL = {'nvm': '~/.nvm/nvm.sh', 'sdk': '~/.sdkman/bin/sdkman-init.sh'}
PLUMBING = re.compile(r'^(git|coreutils|gettext|bash|openssl\S*|python\S*|zsh-\S*|nss|xz|gnupg|glib)$')
_db = None
def db():
    global _db
    if _db is None:
        try: _db = json.load(open(STORE))
        except (OSError, ValueError): _db = {}
    return _db
def keep():
    try:
        with open(STORE + f'.{os.getpid()}.tmp', 'w') as f: json.dump(db(), f)
        os.replace(STORE + f'.{os.getpid()}.tmp', STORE)
    except OSError: pass

MOST = 400_000
def limited(cmd, cwd, env, seconds):
    """What a program prints, at most a few seconds and 400,000 characters. One that never stops printing filled the memory of a Mac on 30 December 2026."""
    import resource, signal, threading
    with tempfile.TemporaryFile() as e:
        try: p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=e, stdin=subprocess.DEVNULL, env=env, start_new_session=True, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (8_000_000, 8_000_000)))
        except OSError: return '', ''
        def end():
            try: os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError): pass
        k = threading.Timer(seconds, end); k.start(); b = b''
        try:
            while len(b) < MOST and (x := p.stdout.read(min(65536, MOST - len(b)))): b += x
        finally: late = not k.is_alive(); k.cancel(); end(); p.stdout.close(); p.wait()
        if late or len(b) >= MOST: return '', ''  # as before: too slow or endless is no help text
        e.seek(0); return b.decode(errors='replace'), e.read(MOST).decode(errors='replace')
def run(args, seconds=6):
    """Prints a tool's help without letting it change anything."""
    with tempfile.TemporaryDirectory(prefix='bub-help-') as d:
        d = os.path.realpath(d); prof = scope.profile() + f'(allow file-write* (subpath "{d}"))'
        if args[0] in SHELL: args = ['/bin/zsh', '-fc', f'source {SHELL[args[0]]} >/dev/null 2>&1; {shlex.join(args)}']
        env = dict(os.environ, TMPDIR=d, PAGER='cat', MANPAGER='cat', AWS_PAGER='', GH_PAGER='cat', NO_COLOR='1', TERM='dumb', COLUMNS='110', MANWIDTH='110')
        out, err = limited(['/usr/bin/sandbox-exec', '-p', prof] + args, d, env, seconds)
    t = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]|.\x08', '', (out if len(out) > 60 else out + err)); return re.sub(r'\n{3,}', '\n\n', t).strip()
def graphical(tool):
    p = os.path.realpath(shutil.which(tool) or ''); return '.app/Contents/MacOS' in p
def looks_like_help(t): return len(t) > 60 and bool(re.search(r'(?im)\busage\b|^\s*-{1,2}[a-z]|\b(commands|options|flags|synopsis)\b', t))
def text(tool, sub=''):
    """The help of a tool, or of one of its commands."""
    k = f'{tool} {sub}'.strip(); at = shutil.which(tool); stamp = os.path.getmtime(at) if at else 0
    got = db().get(k)
    if got and got[0] == stamp: return got[1]
    t = page('-'.join([tool, *sub.split()])) if at and tool in mac() else ''  # part of macOS: its manual is read, the program itself is never started
    if not t and tool not in mac() and (at or tool in SHELL) and not graphical(tool):
        s = sub.split()
        for a in ([tool, *s, '--help'], [tool, 'help', *s] if s or tool in SHELL else [tool, '-h'], [tool, *s, 'help']):
            if tool == 'git' and s and a[-1] == '--help': a = [tool, *s, '-h']
            t = run(a)
            if looks_like_help(t): break
        else:
            t = run(['/usr/bin/man', '-P', 'cat', '-'.join([tool, *s])]) if at else ''
            if len(t) < 200: t = ''
    db()[k] = (stamp, t[:60000]); keep(); return t

def page(name):
    t = run(['/usr/bin/man', '-P', 'cat', name], 10)
    if len(t) < 200: return ''
    m = None if name in mac() else re.search(r'(?im)^\s+(-h|--help|-help)\b(?=[^\n]*\n?[^\n]*help)', t) if len(t) < 1800 else None  # a stub that only points to its own help
    if m:
        more = run([name, m[1]])
        if looks_like_help(more) and len(more) > len(t): return more
    return t
_mac = None
def mac():
    """The documented tools that come with macOS: {name: what it does}. Old script versions of other languages are left out."""
    global _mac
    if _mac is None:
        _mac = {}
        for n, (src, d) in manual.tools().items():
            if src != 'mac' or len(d) < 8 or re.search(r'\d\.\d+$|\.(d|pl|sh|py)$|^(perl|python|ruby|tcl|wish|zsh|bash|ksh|csh|tcsh|sh|dash)\b', n): continue
            p = shutil.which(n) or ''
            if not p.startswith(('/usr/bin/', '/bin/', '/usr/sbin/', '/sbin/')): continue
            try: head = open(p, 'rb').read(80)
            except OSError: head = b''
            if head[:2] == b'#!' and re.search(rb'perl|ruby|dtrace|ksh|tclsh', head): continue
            _mac[n] = d
        if shutil.which('git'): _mac['git'] = 'version control: commits, branches, history'
    return _mac

STOP = set('the and for from with this that file files show tool tools into onto only just all any are was will what which when where how who use using make does not has have here there them then than its your mine our one two new get set run see list print give want need can you please'.split())
def words(t): return {w[:5] for w in re.findall(r'[a-z0-9]{3,}', t.lower()) if w not in STOP}
def manual_card(t, request, most):
    """From a manual page: what it is, the whole usage part, and the options and examples about this request."""
    sec = {}; name = ''
    for l in t.split('\n'):
        if re.match(r'[A-Z][A-Z ,/&-]{2,}$', l.rstrip()): name = l.strip()
        elif l.strip(): sec.setdefault(name, []).append(l)
    want = words(request); usage = '\n'.join(sec.get('SYNOPSIS', []))[:700]; out = '\n'.join(sec.get('NAME', [])[:2]) + '\nUsage:\n' + usage; room = most - len(out) - 40
    items = []  # an option or subcommand with the lines that explain it
    for s, ls in sec.items():
        if s in ('', 'NAME', 'SYNOPSIS', 'SEE ALSO', 'HISTORY', 'AUTHORS', 'AUTHOR', 'BUGS', 'STANDARDS', 'COLOPHON', 'COPYRIGHT', 'GIT'): continue
        base = min((len(l) - len(l.lstrip()) for l in ls), default=0); cur = None
        for l in ls:
            deep = len(l) - len(l.lstrip()); starts = re.match(r'\s*(-|\$|%|[a-z][\w-]+(?: [\[<-]|\s{2,}|$))', l) and deep <= base + 8
            if starts or cur is None or 'EXAMPLE' in s and deep == base: cur = [s, len(items), []]; items.append(cur)
            cur[2].append(l)
    def score(x):
        s, i, ls = x; head = ls[0]; body = ' '.join(ls); return 2 * len(want & words(body[:600])) + 2 * len(want & words(head)) + (1.5 if 'EXAMPLE' in s else 0) + (.5 if re.match(r'\s*-', head) else 0) - i / 1000
    take = []
    for x in sorted(items, key=lambda x: -score(x)):
        ls = [l[:150] for l in x[2][:4 if 'EXAMPLE' in x[0] else 3]]; n = sum(len(l) + 1 for l in ls)
        if n > room: continue
        room -= n; take.append((x[1], ls))
        if room < 120: break
    return out + '\nOptions and examples:\n' + '\n'.join('\n'.join(ls) for _, ls in sorted(take))
def card(tool, request, sub='', most=2600):
    """The part of the help that matters for this request, short enough for a small model."""
    t = text(tool, sub)
    if len(t) <= most: return t
    if re.search(r'(?m)^SYNOPSIS', t): return manual_card(t, request, most)
    want = words(request); lines = t.split('\n'); score = {}
    for i, l in enumerate(lines):
        s = 2 * len(want & words(l))
        if re.match(r'(?i)\s*usage|synopsis', l): s += 6
        if re.match(r'\s{0,8}(-|[a-z][\w-]+\s{2,})', l): s += .5  # an option or a command
        score[i] = s - i / 1000
    take = set(); n = 0
    u = next((i for i, l in enumerate(lines) if re.match(r'(?i)\s*usage\b', l)), None)
    if u is not None:  # how the parts fit together matters more than any single option
        for j in range(u, min(u + 8, len(lines))):
            if j > u + 1 and not lines[j].strip() or n + len(lines[j]) > 600: break
            take.add(j); n += len(lines[j]) + 1
    for i in sorted(score, key=lambda i: -score[i]):
        near = [j for j in (i, i + 1) if j < len(lines) and j not in take and (j == i or lines[j].startswith('      ') and not re.match(r'\s*-', lines[j]))]
        if n + sum(len(lines[j]) for j in near) > most: break
        take |= set(near); n += sum(len(lines[j]) + 1 for j in near)
    return '\n'.join(lines[j][:160] for j in sorted(take) if lines[j].strip())

_kit = None
def kit():
    """The tools someone added to this Mac, with a description from their own help when nothing else has one."""
    global _kit
    if _kit is not None: return _kit
    out = {}; fresh = False; every = manual.tools(); general = {s[5:]: d for n, (s, d) in every.items() if s.startswith('brew ') and n == s[5:].split('@')[0]}
    for n, (src, desc) in every.items():
        if src in ('mac', 'app') or re.search(r'\.(bat|cmd|sh|py|pl)$|^lib|[A-Z]{3}|_test$|-config$|^docker-credential', n): continue
        if src.startswith('brew ') and (PLUMBING.match(src[5:]) or not toolbox_asked(src[5:])): continue
        if len(desc) < 8:
            k = 'about ' + n; at = shutil.which(n); stamp = os.path.getmtime(at) if at else 0; got = db().get(k)
            if not got or got[0] != stamp:
                t = text(n); first = next((l.strip(' :#=') for l in t.split('\n') if len(l.split()) > 2 and not re.match(r'(?i)\s*(usage|options|commands|error|-)', l)), '') if looks_like_help(t) else ''
                got = db()[k] = (stamp, re.sub(rf'^{re.escape(n)}\s*[-:]+\s*', '', first)[:110]); fresh = True
            desc = got[1]
        if src.startswith('brew ') and n != src[5:].split('@')[0] and desc == general.get(src[5:]): continue  # a helper program nobody described
        out[n] = re.sub(r'\s+', ' ', desc)[:110]
    if fresh: keep()
    _kit = out; return out
_asked = {}
def toolbox_asked(pkg):
    if pkg not in _asked:
        r = None
        for pre in ('/opt/homebrew', '/usr/local'):
            try: r = json.load(open(f'{pre}/opt/{pkg}/INSTALL_RECEIPT.json')); break
            except (OSError, ValueError): pass
        _asked[pkg] = bool(r and r.get('installed_on_request'))
    return _asked[pkg]

def vectors(embed, texts, name):
    p = STORE + '.' + name
    try: old = json.load(open(p))
    except (OSError, ValueError): old = {}
    new = [x for x in texts if x not in old]
    for i in range(0, len(new), 100):
        for a, v in zip(new[i:i+100], embed(new[i:i+100])): old[a] = [round(x, 4) for x in v]
    if new:
        try: json.dump({x: old[x] for x in texts}, open(p, 'w'))
        except OSError: pass
    return old
def nearest(request, items, embed, name, most, least=0.0):
    """Names from {name: description} closest in meaning, plus the ones named outright."""
    if not items: return []
    tx = {n: f'search_document: {n}: {d}' for n, d in items.items()}; vec = vectors(embed, list(tx.values()), name); q = embed(['search_query: ' + request])[0]
    low = set(re.findall(r'[a-z][\w.+-]*\w', request.lower())); want = words(request); s = []
    for n, d in items.items():
        v = sum(a * b for a, b in zip(q, vec[tx[n]])) + .03 * min(3, len(want & words(n.replace('-', ' ') + ' ' + d)))
        if n in low and n not in manual.EVERYDAY: v += 1
        if v >= least: s.append((v, n))
    return [n for _, n in sorted(s, reverse=True)[:most]]

def family(n, src):
    if src.startswith('brew '): return src[5:]
    if n.startswith(('cargo', 'rust', 'clippy', 'rls')): return 'cargo'
    if '/java/' in src: return 'java'
    return n
_fam = None
def families():
    """{package: its programs, the main one first}"""
    global _fam
    if _fam is None:
        _fam = {}; src = {n: s for n, (s, _) in manual.tools().items()}
        for n in kit():
            if n not in PLAIN: _fam.setdefault(family(n, src.get(n, '')), []).append(n)
        for g, ns in _fam.items():
            main = next((n for n in ns if n == g.split('@')[0]), min(ns, key=len)); ns.sort(key=lambda n: (n != main, len(n), n))
    return _fam
PLAIN = set('rm ls cp mv cat find grep sed awk git python3 python node_modules'.split())
def menu():
    """Every added tool in one short list. It is always the same text, so the model reads it only once."""
    k = kit(); rows = []
    for g, ns in sorted(families().items()): rows.append(f"{', '.join(ns[:9])}: {(k[ns[0]] or next((k[n] for n in ns if k[n]), ''))[:70]}")
    return '\n'.join(rows)[:9000]
def choose(request, embed=None):
    """The added tool made for this request, or None."""
    k = kit()
    if not k: return None
    low = set(re.findall(r'[a-z][\w.+-]*\w', request.lower())); named = [n for n in k if n in low and n not in manual.EVERYDAY and n not in PLAIN]
    if len(named) == 1: return named[0]
    a = engine.chat(f"""Programs installed on this Mac, besides the normal macOS commands:
{menu()}

The person writes a request. Answer with the ONE program name from the list that is made for it, even if the request does not name it. Answer standard when it is only about plain files, folders, text, processes, disk, git or Mac settings, or when nothing in the list is about that subject.""", f'Request: {request}\nProgram:', None, 10)
    a = a.strip().split('\n')[0].strip('`. ').split(':')[0].split(',')[0]; return a if a in k and a not in PLAIN else None
def about(n): return kit().get(n) or mac().get(n) or ''
def known(n): return n in kit() or n in mac()
def candidates(request, embed=None, most=3):
    """Programs that could do this, best first: the model names them, from the added tools it is shown and from what it knows about macOS. Only ones that exist here count."""
    k = kit(); low = set(re.findall(r'[a-z][\w.+-]*\w', request.lower())); named = [n for n in k if n in low and n not in manual.EVERYDAY and n not in PLAIN]
    if len(named) == 1: return named
    a = engine.chat(f"""You know every program that comes with macOS. These were added to this Mac:
{menu()}

The person writes a request. Name the {most} programs that could do it, best first: the one made for exactly this comes first, whether it was added or comes with macOS. When the request asks for something built in, only name programs that come with macOS. Answer with {most} program names separated by commas, without options, nothing else.""", f'Request: {request}\nPrograms:', None, 24)
    out = []
    for x in re.split(r'[,\n]', a):
        w = (x.strip(' `.*-0123456789)').split() or [''])[0].split(':')[0]
        if w == 'sudo' and len(x.split()) > 1: w = x.split()[1]
        if w and w not in out and (known(w) or shutil.which(w)): out.append(w)
    return (named + [x for x in out if x not in named])[:most]
def quick_candidates(request, embed, most=3):
    """The same, without reading the whole list of added tools: only the ones closest in meaning are shown, so the question stays short."""
    k = kit(); low = set(re.findall(r'[a-z][\w.+-]*\w', request.lower())); named = [n for n in k if n in low and n not in manual.EVERYDAY and n not in PLAIN]
    if len(named) == 1: return named
    mains = {ns[0]: k[ns[0]] for ns in families().values() if k.get(ns[0])}
    try: near = nearest(request, mains, embed, 'kit', 8) if mains else []
    except OSError: near = []
    a = engine.chat(f"""Name the {most} command line programs that could do what the person asks, best first. Think of the programs macOS itself has for it. When the request asks for something built in, only name programs that come with macOS. Answer with {most} program names separated by commas, without options, nothing else.""",
                    ('Also installed here: ' + '; '.join(f'{n} ({k[n][:45]})' for n in near) + '\n' if near else '') + f'Request: {request}\nPrograms:', None, 20)
    out = []
    for x in re.split(r'[,\n]', a):
        w = (x.strip(' `.*-0123456789)').split() or [''])[0].split(':')[0]
        if w == 'sudo' and len(x.split()) > 1: w = x.split()[1]
        if w and w not in out and (known(w) or shutil.which(w)): out.append(w)
    return (named + [x for x in out if x not in named])[:most]
NAMING = 'Do not write the command yet. Name the one command line program that does this best. Think of the programs macOS itself has for it. When it asks for something built in, only name a program that comes with macOS. Answer with its name only.'
def shared_candidates(request, ctx, embed, most=3):
    """The same question, but it starts with exactly the text the command writer reads, so the model keeps that part in memory and reads it only once."""
    import writer
    k = kit(); low = set(re.findall(r'[a-z][\w.+-]*\w', request.lower())); named = [n for n in k if n in low and n not in manual.EVERYDAY and n not in PLAIN]
    if len(named) == 1: return named
    mains = {ns[0]: k[ns[0]] for ns in families().values() if k.get(ns[0])}
    try: near = nearest(request, mains, embed, 'kit', 8) if mains else []
    except OSError: near = []
    a = writer.ask(ctx, request + '\n\n' + ('Also installed here: ' + '; '.join(f'{n} ({k[n][:45]})' for n in near) + '\n' if near else '') + NAMING); out = []
    for x in re.split(r'[,\n]', a)[:6]:
        w = (x.strip(' `.*-0123456789)').split() or [''])[0].split(':')[0]
        if w == 'sudo' and len(x.split()) > 1: w = x.split()[1]
        if w and w not in out and (known(w) or shutil.which(w)): out.append(w)
    return (named + [x for x in out if x not in named])[:most]
_own = None
def own_examples():
    """Tools that no example collection knows, such as your own: every line of their help that explains a command becomes an example."""
    global _own
    if _own is None:
        have = {e['t'] for e in knowledge.load()['ex']}; _own = []
        for n, d in kit().items():
            if n in have or len(_own) > 1500: continue
            _own.append(dict(t=n, w=d, c=n)); sec = ''
            for l in text(n).split('\n'):
                m = re.match(r'\s{2,}([a-z][\w-]+)((?: [<\[A-Z][^ ]*)*)\s{2,}(\S.{5,})', l)
                if m and m[1] != n: _own.append(dict(t=n, w=m[3][:110], c=f'{n} {m[1]}{m[2]}'))
    return _own
_ownvec = {}
def hints(request, embed, n=6):
    """The examples that fit best: from the collection, and from the help of tools only you have."""
    try: best = knowledge.find(request, embed, n)
    except OSError: best = knowledge.find(request, None, n)
    own = own_examples()
    if own:
        try:
            import operator; key = 'own' + str(len(own)); X = ['search_document: ' + f"{e['w']} ({e['t']}: {kit().get(e['t'], '')[:70]})" for e in own]; V = vectors(embed, X, 'own'); q = embed(['search_query: ' + request])[0]; low = set(re.findall(r'[a-z][\w.+-]*', request.lower()))
            R = sorted(((sum(map(operator.mul, q, v)) + (.3 if e['t'] in low else 0) + .055 * len(words(request) & words(e['w'] + ' ' + e['c'])), i) for i, (e, v) in enumerate(zip(own, (V[x] for x in X)))), reverse=True)[:3]
            best = sorted(best + [(s, own[i]) for s, i in R], key=lambda x: -x[0])[:n]
        except (OSError, KeyError, TypeError): pass
    return best
def hint_lines(best): return 'Examples of programs on this Mac, use one only when it does exactly this: ' + '; '.join(f"{e['w'][:80]} => {e['c'][:110]}" for _, e in best) if best else ''
def others(names, tool):
    t = '; '.join(f'{n} ({about(n)[:60]})' for n in names if n != tool and about(n)); return f'\nOther programs that may fit better: {t}' if t else ''
def lesson(tool, request, sub=''):
    """What the model reads before it writes: the tool's help, and its sister programs when a package has several."""
    if tool == 'defaults' and settings.find(request): return f'Help of defaults, which is installed:\n{settings.card(request)}'
    ns = next((ns for ns in families().values() if tool in ns), [tool]); k = kit(); sis = [n for n in ns if n != tool and k.get(n)]
    t = f'Help of {tool} {sub}'.rstrip() + f', which is installed:\n{card(tool, request, sub)}'
    if sis and not sub:
        want = words(request); sis.sort(key=lambda n: -len(want & words(n + ' ' + k[n]))); t += '\nFrom the same package: ' + '; '.join(f'{n} ({k[n][:60]})' for n in sis[:8])
    return t

def subcommand(cmd, tool):
    """"gh pr merge 12" is about "pr merge": the longest run of plain words after the tool that has its own help."""
    m = re.search(rf'(?:^|[|;&(]\s*){re.escape(tool)}((?:\s+[a-z][a-z0-9-]*)+)', cmd)
    if not m: return ''
    w = m[1].split()[:2]
    for n in (2, 1):
        s = ' '.join(w[:n])
        if len(w) >= n and re.search(rf'(?m)^\s*(?:{re.escape(tool)}\s+)?{re.escape(w[n-1])}\b', text(tool, ' '.join(w[:n-1]))): 
            t = text(tool, s)
            if looks_like_help(t) and t != text(tool): return s
    return ''
def wrong_options(cmd, tool, sub):
    """Options in the command that its help does not know."""
    full = text(tool) + '\n' + (text(tool, sub) if sub else '')
    if len(full) < 80: return []
    seg = next((x for x in re.split(r'\|\|?|&&|;', re.sub(r"'[^']*'|\"[^\"]*\"", "''", cmd)) if re.match(rf'\s*\(?\s*{re.escape(tool)}(\s|$)', x)), '')
    return [o for o in re.findall(r'(?<=\s)(--[a-z][\w-]*|-[A-Za-z](?=\s|$))', seg) if not re.search(re.escape(o) + r'(?![\w-])', full)]

def plain(c): return re.sub(r'\W+', ' ', re.sub(r"['\"]", '', c)).strip()
_git = None
def git_unknown(cmd):
    """Git lists its own commands, including the ones you added. Anything else was made up."""
    global _git
    subs = [m[1] for m in re.finditer(r"(?:^|[|&;(]\s*|\$\(\s*)git\s+(?:(?:-C|-c)\s+(?:'[^']*'|\"[^\"]*\"|\S+)\s+|--no-pager\s+)*([a-z][\w-]*)", cmd)]
    if not subs: return ''
    if _git is None:
        try: _git = set(subprocess.run(['git', '--list-cmds=main,others,alias,nohelpers'], capture_output=True, text=True, timeout=4).stdout.split())
        except (OSError, subprocess.TimeoutExpired): _git = set()
    if len(_git) < 50: return ''
    bad = next((x for x in subs if x not in _git and x not in ('help', 'version')), '')
    return f'git has no command "{bad}"' if bad else ''
def missing_place(cmd):
    """find, ls and du in a folder that is not there would only say 0 or nothing, because the error gets lost on the way."""
    if re.search(r'\b(?:mkdir|git clone|unzip|tar|ditto|cp|mv|curl|wget)\b', cmd): return ''
    base = os.getcwd(); m = re.match(r"\(?\s*cd\s+('[^']*'|\"[^\"]*\"|(?:\\.|~/'[^']*'|[^\s;&|'\"])+)\s*&&\s*", cmd); rest = cmd
    if m:
        if '$' in m[1]: return ''
        base = os.path.join(base, os.path.expanduser(m[1].replace("'", '').replace('"', '').replace('\\', ''))); rest = cmd[m.end():]
        if not os.path.isdir(base): return f'there is no folder {m[1]} here'
    first = re.split(r'\s*(?:\||&&|;|\)|>)', rest, maxsplit=1)[0]
    try: w = shlex.split(first)
    except ValueError: return ''
    if not w or w[0] not in ('find', 'du', 'ls'): return ''
    if w[0] == 'find':
        w = [x for x in w[1:]]
        while w and re.fullmatch(r'-[xHLPEsd]+', w[0]): w = w[1:]
        places = []
        for x in w:
            if x[:1] in '-(!' or x == '\\(': break
            places.append(x)
    else: places = [x for x in w[1:] if not x.startswith('-')]
    if '-I' in w or '-d' in w and w and first.startswith('du'): return ''
    for x in places:
        if re.search(r'[$*?\\[{`]', x) or x.startswith('~') and not x.startswith('~/') and x != '~': continue
        if os.path.lexists(os.path.join(base, os.path.expanduser(x))): continue
        same = os.path.basename(base.rstrip('/')).lower() == x.strip('/').lower()
        return f'there is no "{x}" here' + (', because you are already in it: use . for this folder' if same else '')
    return ''
def broken(cmd):
    """What is wrong with the command itself, found without the model: zsh cannot read it, or a program does not have such an option."""
    if not cmd or cmd.startswith('ASK'): return ''
    try:
        r = subprocess.run(['/bin/zsh', '-fnc', cmd], capture_output=True, text=True, timeout=3)
        if r.returncode: return 'zsh cannot read it: ' + re.sub(r'^zsh:\d+: ', '', r.stderr.strip().split('\n')[0])[:90]
    except (OSError, subprocess.TimeoutExpired): pass
    gone = missing_place(cmd)
    if gone: return gone
    import writer
    if re.search(r'\baws\s', cmd):
        import aws; w = aws.wrong(cmd)
        if w: return w
    w = git_unknown(cmd)
    if w: return w
    for t in dict.fromkeys(writer.programs(cmd)):
        if not known(t) or t in SKIP_OPTIONS: continue
        try: w = wrong_options(cmd, t, subcommand(cmd, t))
        except Exception: continue
        if w: return f'{t} has no option {w[0]}'
    return ''
SKIP_OPTIONS = {'xargs', 'curl', 'rm', 'jobs', 'read', 'fc', 'command', 'cpio', 'mdls', 'sudo', 'env', 'time', 'type', 'kill', 'history', 'git', 'find', 'awk', 'sed', 'perl', 'python3', 'ruby', 'node', 'java', 'osascript', 'ffmpeg', 'ffprobe', 'magick', 'docker', 'kubectl', 'aws', 'gh', 'openssl', 'npm', 'cargo', 'brew', 'xcodebuild', 'swift', 'go'}  # their help is split over many pages or their options are a language of their own
def choose_draft(drafts, ask, static, problem):
    """Two of three win. Without a majority: the first draft that nothing speaks against, the one with the help first."""
    c = {}
    for d in drafts: c.setdefault(plain(d), []).append(d)
    top = max(c.values(), key=len)
    if len(top) > 1 and not problem(top[-1], ask, static) and not broken(top[-1]): return top[-1]
    for d in (drafts[1], drafts[2], drafts[0]):
        if not d.startswith('ASK') and not problem(d, ask, static) and not broken(d): return d
    return drafts[1]
SECRET = re.compile(r'(?i)token|secret|passw|api_?key|bearer|credential|://[^/\\s:]+:[^@\\s]+@|[A-Za-z0-9_-]{32,}')
FILES = os.environ.get('TH_RC', '~/.zshrc ~/.zsh_aliases ~/.aliases ~/.bashrc ~/.bash_profile ~/.bash_aliases').split()
def rc():
    for f in FILES:
        try: yield f, open(os.path.expanduser(f), errors='replace').read()
        except OSError: pass
def aliases():
    """Your own shortcuts: the ones this terminal has, plus alias lines in .zshrc and .bashrc. Anything that looks like a password or key is left out."""
    out = {}
    lines = [l for _, t in rc() for l in re.findall(r'(?m)^\s*alias\s+(?:-g\s+)?([\w.:+-]+=.+)$', t)] + os.environ.get('TH_ALIASES', '').split('\n')
    for l in lines:
        n, _, v = l.partition('='); n = n.strip()
        try: v = ' '.join(shlex.split(v, comments=True)[:1]) if v[:1] in '\'"$' else v.strip()
        except ValueError: continue
        if n and v and re.fullmatch(r'[\w.:+-]+', n) and not SECRET.search(n + ' ' + v): out[n] = v
    return out
def functions():
    """Functions written in .zshrc, with the comment above them: {name: what it runs}."""
    out = {}
    for f, t in rc():
        if 'bash' in f: continue  # those do not exist in this shell
        for m in re.finditer(r'(?m)((?:^#[^\n]*\n)*)^(?:function\s+)?([A-Za-z][\w-]*)\s*(?:\(\))?\s*\{([\s\S]*?)(?:^\}|\}\s*$)', t):
            body = re.sub(r'\s+', ' ', m[3]).strip()
            if body and not SECRET.search(body): out[m[2]] = (re.sub(r'\s*#+\s*', ' ', m[1]).strip() + ' ' + body).strip()[:140]
    return out
def expand(cmd, al):
    """Shows and checks what an alias really runs."""
    m = re.match(r'([\w.:+-]+)(?=\s|$)', cmd); seen = set()
    while m and m[1] in al and m[1] not in seen: seen.add(m[1]); cmd = al[m[1]] + cmd[m.end():]; m = re.match(r'([\w.:+-]+)(?=\s|$)', cmd)
    return cmd, bool(seen)
def alias_line(request, embed):
    al, fn = aliases(), functions(); every = {**{n: v[:90] for n, v in al.items()}, **{n: 'function: ' + v for n, v in fn.items()}}
    if not every: return ''
    near = nearest(request, every, embed, 'alias', 6, .56) if len(every) > 8 else list(every)
    return 'Shortcuts from .zshrc and .bashrc, use one when it does exactly this: ' + '; '.join(f'{n} runs {every[n]}' for n in near) if near else ''
