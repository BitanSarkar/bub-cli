"""An index of your own folder and file names, so a request can use them however they are typed.
Only names are stored, in one file on this Mac. File contents are never read."""
import json, os, re, time
STORE = os.environ.get('TH_NAMES', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.names.json'))
CLOUD = 'Library/Mobile Documents/com~apple~CloudDocs'
SKIP = {'node_modules', '.git', 'Library', '__pycache__', 'venv', '.venv', 'site-packages', 'Pods', 'build', 'dist', 'target', 'Applications', 'Caches', 'DerivedData'}
BUNDLE = ('.app', '.xcodeproj', '.photoslibrary', '.bundle', '.framework', '.pages', '.numbers', '.key', '.band')
ORD = 'a an the my this that all any some each every new old other folder folders file files directory it them and or in on to from of for with'.split()

def norm(s): return ' '.join(re.findall(r'[a-z0-9]+', s.lower()))

def build(limit=60000, seconds=12):
    home = os.path.expanduser('~'); out = []; t = time.time()
    queue = [(home, 0, 3), (f'{home}/{CLOUD}', 0, 4)]
    while queue and len(out) < limit and time.time() - t < seconds:  # nearest folders first
        d, n, most = queue.pop(0)
        try: items = list(os.scandir(d))
        except OSError: continue
        for e in items:
            if e.name.startswith('.') or e.name in SKIP: continue
            try: is_dir = e.is_dir() if not e.is_symlink() or n == 0 else False
            except OSError: continue
            out.append((e.path, is_dir))
            if is_dir and n + 1 < most and not e.name.endswith(BUNDLE): queue.append((e.path, n + 1, most))
    return out

PICKED = {}  # answers to "which one?"
_mem = None
def index(fresh=5):
    global _mem
    if _mem is not None: return _mem
    try:
        if time.time() - os.path.getmtime(STORE) < fresh: rows = json.load(open(STORE))
        else: raise OSError
    except (OSError, ValueError):
        rows = build()
        try:
            with open(STORE + '.tmp', 'w') as f: json.dump(rows, f)
            os.chmod(STORE + '.tmp', 0o600); os.replace(STORE + '.tmp', STORE)
        except OSError: pass
    _mem = {}
    for p, is_dir in rows:
        b = os.path.basename(p); keys = {norm(b)}
        if not is_dir and '.' in b: keys.add(norm(b.rsplit('.', 1)[0]))
        for k in keys:
            if k: _mem.setdefault(k, []).append((p, is_dir))
    return _mem

def look(name, want_dir=None):
    """Existing paths with this name, the nearest to the top first, then the newest."""
    k = norm(name)
    if k in PICKED: return [PICKED[k]]
    got = [p for p, d in index().get(k, []) if want_dir is None or d == want_dir]
    got = [p for p in got if os.path.exists(p)]
    if '.' in name.strip('.') and want_dir is not True:  # an extension was typed, so it must match
        ext = name.rsplit('.', 1)[1].lower(); same = [p for p in got if p.lower().endswith('.' + ext)]
        got = same or [p for p in got if os.path.isdir(p)]
    top = [os.path.expanduser('~/' + d) for d in ('', 'Desktop', 'Documents', 'Downloads', CLOUD)]
    return sorted(got, key=lambda p: (p.count('/') - (CLOUD.count('/') + 1 if CLOUD in p else 0), -os.path.getmtime(p)))

def like(name):
    """Folders whose name holds all these words, such as "weekly contest" for Weekly Contest 529: best match first, then the highest number, then the newest."""
    want = norm(name).split(); out = []
    if not want or all(w in ORD for w in want): return []
    for k, rows in index().items():
        have = k.split()
        if all(any(h == w or len(w) > 3 and h.startswith(w) for h in have) for w in want) or ''.join(want) == ''.join(have): out += [(have[:len(want)] != want, p) for p, d in rows if d and os.path.isdir(p)]
    num = lambda p: [int(x) for x in re.findall(r'\d+', os.path.basename(p))] or [0]
    return [p for _, p in sorted(dict.fromkeys(out), key=lambda x: (x[0], [-n for n in num(x[1])], -os.path.getmtime(x[1])))]

def short(p):
    h = os.path.expanduser('~'); return '~' + p[len(h):] if p.startswith(h + '/') else p

def phrase(words, want_dir=None):
    """The longest run of words, from the start, that is one of your names: (words used, paths)."""
    for n in range(min(len(words), 18), 0, -1):
        w = ' '.join(words[:n]).strip(' ,;:?!"\'')
        if n == 1 and (norm(w) in ORD or len(norm(w)) < 3): continue
        got = look(w, want_dir)
        if got: return n, w, got
    return 0, '', []

def full(v, step, want_dir=None):
    """If the request holds a longer name of yours that includes v, return that whole name."""
    words = step.split(); best = v
    for i in range(len(words)):
        n, w, got = phrase(words[i:], want_dir)
        if n > 1 and norm(v) in norm(w) and len(w) > len(best): best = w
    return best
