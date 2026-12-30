"""Real Mac settings that people have written down. Bub looks a name up here instead of inventing one: macOS accepts any made-up name without a word and does nothing."""
import collections, json, math, os, re
S = None; STOP = set('the a an to of in on for and or is are how do i my mac os x macos osx with from when not use using it that this can be set make terminal command line via default defaults write change please want'.split())
def words(t): return [w[:-1] if len(w) > 4 and w.endswith('s') else w for w in re.findall(r'[a-z]{2,}', re.sub(r'([a-z])([A-Z])', r'\1 \2', t).lower()) if w not in STOP]
def load():
    global S, D, I, A
    if S is None:
        try: S = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mac-settings.json')))
        except (OSError, ValueError): S = []
        D = [collections.Counter(words(' '.join(x['says']) + f" {x['key']} {x['key']} {x['domain'].split('.')[-1]}")) for x in S]; n = collections.Counter(w for d in D for w in d); I = {w: math.log(1 + len(D) / c) for w, c in n.items()}; A = sum(sum(d.values()) for d in D) / max(1, len(D))
    return S
def find(q, n=10):
    load(); Q = set(words(q)); R = []
    for i, d in enumerate(D):
        L = sum(d.values()); v = sum(I[w] * d[w] * 2.2 / (d[w] + 1.2 * (.3 + .7 * L / A)) for w in Q if w in d)
        if v > 0: R.append((-v, i))
    return [S[i] for _, i in sorted(R)[:n]]
def card(q): return 'Real settings that people use:\n' + '\n'.join(f"  defaults write {x['domain']} {x['key']} {x['value']}   {x['says'][0][:90]}" for x in find(q))
def invented(cmd):
    """The name of a setting that nobody seems to know, or ''."""
    names = {x['key'].lower() for x in load()}
    return next((k for k in re.findall(r"\bdefaults\s+(?:-currentHost\s+)?write\s+(?:\"[^\"]+\"|\S+)\s+[\"']?([\w.:-]+)", cmd) if names and k.lower() not in names), '')
