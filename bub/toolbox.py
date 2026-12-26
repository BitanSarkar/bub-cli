"""Shows the model the tools that fit a request and are really installed on this Mac (list: tools.txt)."""
import os, re, shutil
import manual
HERE = os.path.dirname(os.path.abspath(__file__)); MOST = 2
SHELL = dict(nvm='~/.nvm/nvm.sh', sdk='~/.sdkman/bin/sdkman-init.sh', conda='~/miniconda3/bin/conda')  # these are shell functions, not files
def installed(t): return bool(shutil.which(t)) or t in SHELL and os.path.exists(os.path.expanduser(SHELL[t]))
def load():
    out = []
    for l in open(os.path.join(HERE, 'tools.txt')):
        p = [x.strip() for x in l.rstrip('\n').split(' | ', 1)]
        if l.startswith('#') or len(p) < 2: continue
        rx, _, use = p[1].partition(' | '); out.append((p[0], rx.strip(), use.strip()))
    return out
def pick(request):
    low = request.lower(); got = []
    for t, rx, use in load():
        try: named = re.search(rf'\b{re.escape(t)}\b', low) and t not in manual.EVERYDAY; hit = named or re.search(rx, low)
        except re.error: continue
        if hit and installed(t): got.append((not named, len(got), t, use))
    return [(t, use) for _, _, t, use in sorted(got)[:MOST]]
def line(request):
    try: got = pick(request)
    except Exception: return ''
    return 'Installed tools that can do this: ' + ' '.join(f'{t} (examples: {u}).' for t, u in got) if got else ''
