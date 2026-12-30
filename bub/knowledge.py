"""What people use the programs on this Mac for: 23,000 examples from the tldr pages (tldr-pages contributors, CC BY 4.0), the Mac's own manuals and Bub's guide.
Finds the few that fit a request, by words and by meaning. Only programs that are installed here are offered."""
import array, collections, hashlib, json, math, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, 'knowledge.json'); VEC = os.environ.get('TH_KNOW', os.path.join(HERE, '.knowledge.vec')); BUILT = {'alias', 'export', 'cd', 'history', 'source', 'for', 'while', 'jobs', 'type', 'set', 'unset', 'ulimit', 'umask', 'time', 'kill', 'echo', 'printf', 'test', 'read', 'wait'}
STOP = set('the a an to of in on for and or is are how do i my me mac os macos it that this can be with from please show list get print display give want need just only all using use via command terminal file files specific given name'.split()); K = None
def words(t): return [w[:-1] if len(w) > 4 and w.endswith('s') and not w.endswith('ss') else w for w in re.findall(r'[a-z0-9]{2,}', re.sub(r'([a-z])([A-Z])', r'\1 \2', t).lower()) if w not in STOP]
def load():
    global K
    if K is None:
        try: d = json.load(open(FILE))
        except (OSError, ValueError): d = dict(about={}, ex=[])
        have = {}; ex = [e for e in d['ex'] if have.setdefault(e['t'], bool(e['t'] in BUILT or shutil.which(e['t'])))]
        for e in ex: e['doc'] = f"{e['w']} ({e['t']}: {d['about'].get(e['t'], '')[:70]})"
        D = [collections.Counter(words(e['w']) * 2 + words(e['t'] + ' ' + e['c']) + words(d['about'].get(e['t'], '')[:90])) for e in ex]; n = collections.Counter(w for x in D for w in x); K = dict(ex=ex, D=D, I={w: math.log(1 + len(D) / c) for w, c in n.items()}, A=sum(sum(x.values()) for x in D) / max(1, len(D)), about=d['about'], V=None)
    return K
def vectors(embed, talk=None):
    """The meaning of every example as numbers, kept in a small file, one entry per example. Only examples that are new here are worked out, so another program or another terminal never means starting over."""
    k = load()
    if k['V']: return k['V']
    N = 256; size = 16 + 4 * N; have = {}; keys = [hashlib.md5(e['doc'].encode()).digest() for e in k['ex']]
    try:
        with open(VEC, 'rb') as f:
            if f.read(8) == b'bubvec2\n':
                b = f.read(); have = {b[i:i + 16]: b[i + 16:i + size] for i in range(0, len(b) - size + 1, size)}
    except OSError: pass
    need = list({h: e['doc'] for h, e in zip(keys, k['ex']) if h not in have}.items())
    if need:
        if embed is None: return None
        if len(need) > 200 and not talk: print(f'Getting to know the programs on this Mac, only this once: about {max(10, len(need) // 80)} seconds...', file=sys.stderr, flush=True)
        for i in range(0, len(need), 128):
            for (h, _), v in zip(need[i:i + 128], embed(['search_document: ' + d for _, d in need[i:i + 128]])): s = math.sqrt(sum(x * x for x in v[:N])) or 1; have[h] = array.array('f', [x / s for x in v[:N]]).tobytes()  # the first 256 numbers carry almost all of the meaning
            if talk: talk(min(i + 128, len(need)), len(need))
        part = f'{VEC}.{os.getpid()}'
        with open(part, 'wb') as f: f.write(b'bubvec2\n'); f.writelines(h + v for h, v in have.items())
        os.replace(part, VEC)
    a = array.array('f'); a.frombytes(b''.join(have[h] for h in keys)); k['V'] = a; return a
def find(q, embed=None, n=6, per=2, w=.03):
    """The best examples: (score, example), at most `per` for one program."""
    k = load(); Q = collections.Counter(words(q)); S = [0.] * len(k['ex'])
    for i, d in enumerate(k['D']):
        L = sum(d.values()); S[i] = w * sum(k['I'][x] * d[x] * 2.2 / (d[x] + 1.2 * (.3 + .7 * L / k['A'])) for x in Q if x in d)
    V = vectors(embed) if embed else None
    if V:
        import operator; v = embed(['search_query: ' + q])[0][:256]; s = math.sqrt(sum(x * x for x in v)) or 1; v = [x / s for x in v]
        for i in range(len(S)): S[i] += sum(map(operator.mul, v, V[i * 256:(i + 1) * 256]))
    out = []; c = collections.Counter()
    for i in sorted(range(len(S)), key=lambda i: -S[i]):
        t = k['ex'][i]['t'].lower()
        if c[t] >= per: continue
        c[t] += 1; out.append((S[i], k['ex'][i]))
        if len(out) >= n: break
    return out
