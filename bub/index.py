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
if __name__ == '__main__': sys.exit(run('--talk' in sys.argv))
