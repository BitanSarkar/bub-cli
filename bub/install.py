"""Finds the real Homebrew package for "install X", checks if you already have it, and builds the command.
Package names always come from Homebrew's own list on this Mac, never from the model alone."""
import difflib, glob, json, os, re, shlex, shutil, subprocess

ASK = re.compile(r'^(?:please |can you |could you |i want to |i need to |help me )*(?:install|reinstall|set ?up|get me)\s+(.+)$', re.I)
OTHER = re.compile(r'\b(npm|pip|node packages?|python packages?|packages|requirements|dependencies|modules?|updates?|venv|virtual|gems?|crates?|terraform|extensions?|plugins?|hook|ssh|git|repo|repository|project|folder|server)\b', re.I)
CHOOSE = """The user wants to install software on a Mac. Pick the package they mean from the list.
Answer with only its number, or 0 if none of them is what they mean. Prefer the well known, official product with the closest name."""
NAME = """Give the exact Homebrew name for the software the user wants on macOS, such as ripgrep, google-chrome or visual-studio-code. Answer with only that name."""

def wanted(step):
    """The things to install, or None when the step is not about installing a program."""
    m = ASK.match(step.strip().rstrip('?.! '))
    if not m: return None
    t = re.sub(r'(?i)\s+(?:with|using|via|from|through)\s+(?:home)?brew\b|\s+(?:on|to|for)\s+(?:my |this |the )?(?:mac|macbook|laptop|computer|machine)\b|\s+for me\b|\s+please\b', '', m[1])
    items = [re.sub(r'(?i)^(?:the |a |an |latest |newest |version of )+|\s+(?:app|application|browser|cli|command|tool)$', '', x.strip()) for x in re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*', t) if x.strip()]
    if not items or any(OTHER.search(x) and x.lower() not in ('git', 'terraform') for x in items) or any(len(x.split()) > 4 or '/' in x for x in items): return None
    return items

def database():
    try: base = subprocess.run(['brew', '--cache'], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired): raise RuntimeError('Homebrew is not installed. See https://brew.sh')
    for p in glob.glob(base + '/api/internal/packages.*.payload'):
        try: return json.loads(open(p).read().split('\n', 1)[1])
        except (ValueError, IndexError, OSError): pass
    raise RuntimeError("Homebrew's package list is missing. Run: brew update")

norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())

def candidates(want, db):
    """Real packages that could be meant, best first, as (score, kind, name)."""
    w = norm(want); words = set(re.findall(r'[a-z0-9]+', want.lower())); res = {}
    def add(score, kind, name):
        if res.get((kind, name), 0) < score: res[kind, name] = score
    alias = db.get('formula_aliases', {})
    for a, n in alias.items():
        if norm(a) == w and n in db['formulae']: add(100, 'formula', n)
    for n, f in db['formulae'].items():
        k = norm(n)
        if k == w: add(100, 'formula', n)
        elif w in (norm(x) for x in f.get('executables') or []): add(90, 'formula', n)
        elif words <= set(re.findall(r'[a-z0-9]+', n)): add(60, 'formula', n)
    for n, c in db['casks'].items():
        names = [norm(x) for x in c.get('names') or []]
        if norm(n) == w or w in names: add(100, 'cask', n)
        elif words <= set(re.findall(r'[a-z0-9]+', ' '.join([n] + (c.get('names') or [])).lower())): add(70 if '@' not in n else 50, 'cask', n)
    return sorted(((s, k, n) for (k, n), s in res.items()), key=lambda x: (-x[0], len(x[2])))

def rec(db, kind, name): return db['formulae' if kind == 'formula' else 'casks'][name]

def choose(want, db, chat):
    """(kind, name, sure, others)"""
    c = candidates(want, db); exact = [x for x in c if x[0] == 100]
    old = lambda k, n: any(rec(db, k, n).get(x) for x in ('deprecate_args', 'disable_args'))
    if [x for x in c if not old(*x[1:])]: c = [x for x in c if x[0] == 100 or not old(*x[1:])]
    app = bool(re.search(r'(?i)\b(app|desktop)\b', want))
    if len(exact) == 1 and exact[0][1] == 'formula' and not [x for x in c if x[1] == 'cask' and x[0] >= 70]: return 'formula', exact[0][2], True, []
    if len(exact) == 1 and exact[0][1] == 'cask': return 'cask', exact[0][2], True, []
    # let the model suggest a name from what it knows, but only keep it if Homebrew really has it
    said = norm(chat(NAME, want, n=20)); known = [(95, k, n) for k, d in (('formula', db['formulae']), ('cask', db['casks'])) for n in d if norm(n) == said]
    pool = list(dict.fromkeys((k, n) for _, k, n in c[:10] + known))
    if not pool:
        return None, None, False, difflib.get_close_matches(want.lower().replace(' ', '-'), list(db['formulae']) + list(db['casks']), 3, .75)
    if len(pool) == 1: i = 1
    else:
        lines = '\n'.join(f"{i}. {n} ({'command line tool' if k == 'formula' else 'app'}): {', '.join(rec(db, k, n).get('names') or [])} {rec(db, k, n).get('desc') or ''}" for i, (k, n) in enumerate(pool, 1))
        m = re.search(r'\d+', chat(CHOOSE, f'They asked for: {want}\n\n{lines}', n=8)); i = int(m[0]) if m else 0
        if not 1 <= i <= len(pool): return None, None, False, [n for _, n in pool[:3]]
    k, n = pool[i-1]
    return k, n, len(exact) == 1 and (k, n) == exact[0][1:], [x for x in pool if x != (k, n) and not old(*x)][:3]

def apps(r):
    return [os.path.basename(x) for a in r.get('raw_artifacts') or [] if a and a[0] == ':app' for x in (a[1] if len(a) > 1 else []) if isinstance(x, str)]

def already(kind, name, r):
    """Where it already is, or None."""
    pre = '/opt/homebrew' if os.path.isdir('/opt/homebrew') else '/usr/local'
    if kind == 'cask':
        for a in apps(r):
            for d in ('/Applications', os.path.expanduser('~/Applications')):
                if os.path.exists(f'{d}/{a}'): return f'{d}/{a}'
        return f'{pre}/Caskroom/{name}' if os.path.isdir(f'{pre}/Caskroom/{name}') else None
    if os.path.isdir(f'{pre}/opt/{name}'): return f'{pre}/opt/{name}'
    base = name.split('@')[0]
    exe = [x for x in r.get('executables') or [] if x == base] or (r.get('executables') or [])[:1]
    return next((p for p in map(shutil.which, exe) if p and not p.startswith(('/usr/bin/', '/bin/', '/usr/sbin/'))), None)

def check(kind, name, r):
    """A command that proves the install worked."""
    if kind == 'cask' and apps(r): return f'ls -d {shlex.quote("/Applications/" + apps(r)[0])}'
    exe = r.get('executables') or []; base = name.split('@')[0]
    if kind == 'formula' and exe and not r.get('keg_only_args'): return f'command -v {shlex.quote(base if base in exe else exe[0])}'
    return f'brew list --versions {"--cask " if kind == "cask" else ""}{shlex.quote(name)}'

def find(items, chat):
    db = database(); res = []
    for w in items:
        kind, name, sure, others = choose(w, db, chat)
        if not name: res.append(dict(want=w, name=None, others=others)); continue
        r = rec(db, kind, name); warn = []
        for k, t in (('disable_args', 'Homebrew has disabled this package'), ('deprecate_args', 'Homebrew plans to drop this package')):
            if r.get(k): warn.append(t); break
        if any(a and a[0] in (':pkg', ':installer') for a in r.get('raw_artifacts') or []): warn.append('its installer may ask for your Mac password')
        res.append(dict(want=w, name=name, kind=kind, sure=sure, others=[n for _, n in others], full=(r.get('names') or [name])[0], desc=r.get('desc') or '', home=r.get('homepage') or '',
                        version=str(r.get('stable_version') or r.get('version') or '').split(',')[0], have=already(kind, name, r), warn=warn,
                        cmd=f'brew install {"--cask " if kind == "cask" else ""}{shlex.quote(name)}', check=check(kind, name, r)))
    return res

HINTS = [(r'already installed', 'It is already installed. To update it: brew upgrade {n}', 'brew upgrade {n}'),
         (r'already (?:an App at|exists)|there is already', 'A copy of the app is already in Applications that Homebrew did not install. This lets Homebrew manage that copy:', 'brew install --cask --adopt {n}'),
         (r'Could not resolve host|Failed to connect|Connection (?:timed out|refused)|Network is unreachable', 'Homebrew could not reach the internet. Check your connection, then try again.', None),
         (r'SHA-?256 mismatch|checksum', 'The download did not match what Homebrew expected, so it was not installed. This refreshes the package list first:', 'brew update && {c}'),
         (r'No available (?:formula|cask)|No formulae or casks found', 'Homebrew no longer has that name. This refreshes the package list:', 'brew update'),
         (r'Permission denied|not writable', 'Homebrew cannot write to one of its folders. This checks what is wrong and changes nothing:', 'brew doctor'),
         (r'No space left', 'Your disk is full. This shows how much space is free:', 'df -h /System/Volumes/Data'),
         (r'(?:brew link|link step did not complete|Could not symlink)', 'It was installed, but another copy is in the way. This shows which files, and changes nothing:', 'brew link --overwrite --dry-run {n}'),
         (r'already running|has already locked', 'Another brew command is still running. Wait for it to finish, then try again.', None),
         (r'xcode-select|Command Line Tools', 'Apple\'s command line tools are missing or out of date:', 'xcode-select --install'),
         (r'sudo: a (?:password|terminal) is required', 'The installer needs your Mac password. Run it yourself so you can type it:', '{c}')]

def diagnose(text, cmd):
    """(explanation, suggested command or None) from brew's own error text."""
    name = cmd.split()[-1]
    for rx, say, fix in HINTS:
        if re.search(rx, text, re.I): return say.format(n=name, c=cmd), fix.format(n=name, c=cmd) if fix else None
    err = [l for l in text.split('\n') if l.startswith('Error')]
    return (err[-1] if err else 'Homebrew stopped without a clear reason. The messages above are all it said.'), None
