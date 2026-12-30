"""When the guide has nothing, find the installed tool a request is about and read the useful part of its manual."""
import json, os, re, subprocess, sys
LIST = os.environ.get('TH_TOOLS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'installed-tools.md'))
VEC = os.environ.get('TH_TOOLVEC', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.tools.json'))
ASK = """You write ONE zsh command line for macOS using the tool whose manual is shown.
Use only options that appear in the manual text. Output only the command, no markdown, no explanation.
If the tool cannot do what is asked, output only: NONE"""
# tool names that are also everyday words, so seeing the word does not mean the tool
EVERYDAY = set('a at as open find show make time who file files split cut sort more less last say date host join look leave test yes install write kill watch what where which move copy head tail top jot script screen login users talk mail cancel start stop link print list new last script expand column paste look apply patch batch command read type wait true false groups id w up nice view edit compress security profiles sample size strings log words echo clear reset history sleep sum hash dig ping note notes finger banner units factor colors network power memory system info update upgrade replace convert compare merge import export run go service services session stat'.split())

def tools():
    try:
        made = os.path.getmtime(LIST)
        dirs = [d for d in os.environ.get('PATH', '').split(':') if os.path.isdir(d)] + [d for d in ('/opt/homebrew/opt', '/Applications') if os.path.isdir(d)]
        stale = any(os.path.getmtime(d) > made for d in dirs)
    except OSError: stale = True
    if stale and not os.environ.get('TH_NOSCAN'):  # something was installed or removed since the list was made
        try: subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scan.py')], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, start_new_session=True)
        except (OSError, subprocess.TimeoutExpired): pass
    res = {}
    try:
        for l in open(LIST):
            p = l.rstrip('\n').split(' | ')
            if len(p) > 1 and not p[0].startswith('app:'): res[p[0]] = (p[1], p[2] if len(p) > 2 else '')
    except OSError: pass
    return res

def page(tool, step):
    """The start of the manual plus the option paragraphs that share words with the request."""
    try: t = subprocess.run(['/usr/bin/man', '-P', 'cat', tool], capture_output=True, text=True, errors='replace', timeout=15, env=dict(os.environ, MANWIDTH='110', MANPAGER='cat')).stdout
    except (OSError, subprocess.TimeoutExpired): return None
    t = re.sub(r'.\x08', '', t)
    if len(t) < 200: return None
    want = {w[:5] for w in re.findall(r'[a-z]{4,}', step.lower())}
    paras = re.split(r'\n\s*\n', t); start = t[:900]
    best = sorted(((sum(p.lower().count(w) > 0 for w in want), -i, p) for i, p in enumerate(paras) if re.search(r'^\s+-', p, re.M) or 'EXAMPLE' in p), reverse=True)
    more = ''
    for score, _, p in best:
        if not score or len(more) > 3200: break
        more += '\n' + p[:700]
    return dict(tool=tool, text=start + '\n...\n' + more, full=t)

def lookup(step, embed, only_named=False):
    ts = tools(); low = step.lower()
    named = [w for w in re.findall(r'[a-z][\w.+-]+', low) if w in ts and w not in EVERYDAY]
    for n in named:
        p = page(n, step)
        if p: return p
    if named or only_named: return None
    names = [n for n, (_, d) in ts.items() if len(d) > 12]
    texts = [f'search_document: {n}: {ts[n][1]}' for n in names]
    try: old = json.load(open(VEC))
    except (OSError, ValueError): old = {}
    new = [x for x in texts if x not in old]
    for i in range(0, len(new), 100):
        for a, v in zip(new[i:i+100], embed(new[i:i+100])): old[a] = [round(x, 4) for x in v]
    if new: json.dump({x: old[x] for x in texts}, open(VEC, 'w'))
    q = embed(['search_query: ' + step])[0]
    s = sorted(((sum(a*b for a, b in zip(q, old[x])), n) for x, n in zip(texts, names)), reverse=True)[:3]
    return page(s[0][1], step) if s and s[0][0] >= .68 else None

def valid(cmd, p):
    """The command must use that tool, and every option must be in its manual."""
    if cmd.strip().upper().startswith('NONE') or '\n' in cmd or not re.search(r'(^|[\s|(])' + re.escape(p['tool']) + r'(\s|$)', cmd): return False
    seg = next(x for x in re.split(r'\|\|?|&&|;', cmd) if re.search(r'(^|\s)' + re.escape(p['tool']) + r'(\s|$)', x))
    for o in re.findall(r'(?<=\s)(--?[A-Za-z][\w-]*)', re.sub(r"'[^']*'|\"[^\"]*\"", '', seg)):
        if o in p['full']: continue
        if o.startswith('--') or not all(re.search(r'(?<![\w-])-\w*' + re.escape(c), p['full']) for c in o[1:]): return False
    return True
