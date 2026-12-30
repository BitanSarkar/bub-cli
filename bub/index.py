"""Bub's index of this Mac: folder and file names, installed tools and versions.
Names only, never file contents, and it stays on this Mac. Runs once and stops."""
import fcntl, json, os, subprocess, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); INFO = os.environ.get('TH_INDEX', os.path.join(HERE, '.index.json')); HOURS = 3

def last():
    try: return json.load(open(INFO))
    except (OSError, ValueError): return {}
def ago(t):
    m = int((time.time() - t) / 60)
    return 'just now' if m < 1 else f'{m} minute{"s" * (m != 1)} ago' if m < 60 else f'{m // 60} hour{"s" * (m // 60 != 1)} ago' if m < 2880 else f'{m // 1440} days ago'

def run(talk=False):
    say = (lambda *a: print(*a, flush=True)) if talk else (lambda *a: None)
    lock = open(INFO + '.lock', 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: say('Already updating.'); return 0
    os.nice(10); t = time.time(); import manual, names, versions
    rows = names.build(); part = f'{names.STORE}.{os.getpid()}'
    with open(part, 'w') as f: json.dump(rows, f)
    os.chmod(part, 0o600); os.replace(part, names.STORE)
    folders = sum(d for _, d in rows); say(f'  {folders:,} folders and {len(rows) - folders:,} files (names only)')
    try: subprocess.run([sys.executable, os.path.join(HERE, 'scan.py')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.TimeoutExpired): pass
    try: tools = sum(' | ' in l and not l.startswith('app:') for l in open(manual.LIST)); apps = sum(l.startswith('app:') for l in open(manual.LIST))
    except OSError: tools = apps = 0
    say(f'  {tools:,} commands and {apps:,} apps')
    have = {k: v for k in ('java', 'maven', 'gradle', 'node') if (v := versions.installed(k))}
    if have: say('  versions: ' + '; '.join(f'{k} {", ".join(v)}' for k, v in have.items()))
    d = dict(made=time.time(), seconds=round(time.time() - t, 1), folders=folders, files=len(rows) - folders, tools=tools, apps=apps)
    with open(INFO + '.tmp', 'w') as f: json.dump(d, f)
    os.replace(INFO + '.tmp', INFO); say(f'  done in {d["seconds"]} seconds'); return 0

def background():
    subprocess.Popen([sys.executable, os.path.abspath(__file__)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
def show(word=''):
    """What the index knows: numbers and examples, or everything that is called like this word."""
    import names, manual, versions
    d = last(); I = names.index(); w = names.norm(word); D, X = ('\033[2m', '\033[0m') if sys.stdout.isatty() else ('', '')
    paths = sorted({(p, bool(f)) for k, L in I.items() if w in k for p, f in L if os.path.exists(p)}, key=lambda z: (not z[1], z[0].count('/'), z[0].lower())); T = {n: v for n, v in manual.tools().items() if word.lower() in n.lower() or word and word.lower() in v[1].lower()}
    try: A = sorted({l[4:].split(' | ')[0].strip() for l in open(manual.LIST) if l.startswith('app:') and word.lower() in l.lower()}, key=str.lower)
    except OSError: A = []
    rows = [('folders', [names.short(p) for p, f in paths if f]), ('files', [names.short(p) for p, f in paths if not f]), ('apps', A), ('tools', [f'{n}{D}  {v[1]}{X}' if v[1] else n for n, v in sorted(T.items(), key=lambda z: (not z[0].lower().startswith(word.lower()), z[0]))])]
    if not word:
        print(f"Index of {ago(d['made'])}. Names only, and only on this Mac.\n" if d else 'There is no index yet. Make one with: bub-cli index update\n')
        for n, L in rows: print(f'{n:8} {len(L):6,}   {D}for example{X} ' + ', '.join(x.split('\033')[0].split('  ')[0] for x in L[:3]) if L else f'{n:8}      0')
        print('versions          ' + '; '.join(f"{t} {', '.join(V)}" for t in ('java', 'node', 'maven', 'gradle') if (V := versions.installed(t)))); print('\nSearch it:  bub-cli index NAME      Look again:  bub-cli index update'); return 0
    for n, L in rows:
        if L: print(f'{n} ({len(L)})'); print('\n'.join('  ' + x for x in L[:15]) + (f'\n  {D}and {len(L) - 15} more{X}' if len(L) > 15 else ''))
    if not any(L for _, L in rows): print(f'Nothing is called like "{word}". Is it new? Then:  bub-cli index update'); return 1
    return 0
if __name__ == '__main__':
    if '--show' in sys.argv: sys.exit(show(' '.join(sys.argv[sys.argv.index('--show') + 1:]).strip()))
    sys.exit(run('--talk' in sys.argv))
