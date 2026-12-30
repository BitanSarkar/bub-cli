"""The paragraphs of a manual that fit the request, instead of its first lines. Our own code, after the idea of DocPrompting (Zhou et al., 2023): first the manual, then the pieces of it that share the most telling words with the request."""
import collections, json, math, os, re, shutil, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__)); STOP = set('the a an to of in on for and or is are be it its this that with from as by at if not no can will may which when then than use used using file files option options specified given default name command print display output set same see also only all any each into more one two'.split()); CACHE = {}
def words(t): return [re.sub(r'(ing|ed|es|s)$', '', w) if len(w) > 4 else w for w in re.findall(r'[a-z0-9]{2,}', t.lower()) if w not in STOP]
def real_name(tool, t):
    """Some manuals carry another name than the program (the one of rsync says openrsync, which nobody can start)."""
    m = re.search(r'(?m)^NAME\n\s+([\w.+-]+)', t); n = m[1].rstrip(',') if m else tool
    return re.sub(rf'(?<![\w-]){re.escape(n)}(?![\w-])', tool, t) if n != tool and not shutil.which(n) and shutil.which(tool) and (tool in n or n in tool) else t
def text(tool):
    """The whole manual as this Mac has it. man only prints, the tool never runs."""
    if tool not in CACHE:
        r = subprocess.run(['man', tool], capture_output=True, text=True, errors='replace', env=dict(os.environ, MANPAGER='cat', PAGER='cat', MANWIDTH='110')).stdout; CACHE[tool] = real_name(tool, re.sub(r'.\x08', '', r))
    return CACHE[tool]
def pieces(t):
    """One piece per option or paragraph, with its heading."""
    out = []; head = ''; cur = []
    def close():
        if cur: z = ' '.join(' '.join(cur).split()); len(z) > 12 and out.append((head, z)); cur.clear()
    for l in t.split('\n'):
        if re.match(r'^[A-Z][A-Z -]{2,}$', l.strip()) and not l.startswith(' '): close(); head = l.strip(); continue
        if not l.strip(): close(); continue
        if re.match(r'^\s{2,12}-{1,2}\w', l): close()
        cur.append(l.strip())
    close(); return [p for p in out if p[0] not in ('SEE ALSO', 'AUTHORS', 'AUTHOR', 'HISTORY', 'BUGS', 'STANDARDS', 'COPYRIGHT', 'LEGAL')]
def fitting(tool, request, room=1500):
    P = pieces(text(tool))
    if len(P) < 4: return ''
    W = [collections.Counter(words(z)) for _, z in P]; n = collections.Counter(w for c in W for w in c); avg = sum(sum(c.values()) for c in W) / len(W); q = set(words(request))
    def score(c, z): L = sum(c.values()); return sum(math.log(1 + (len(P) - n[w] + .5) / (n[w] + .5)) * c[w] * 2.2 / (c[w] + 1.2 * (.25 + .75 * L / avg)) for w in q if w in c)
    top = sorted(range(len(P)), key=lambda i: -score(W[i], P[i][1])); syn = next((z for h, z in P if h == 'SYNOPSIS'), '')[:260]; out = []; used = len(syn)
    for i in top[:12]:
        z = P[i][1][:320]
        if P[i][0] == 'SYNOPSIS' or score(W[i], z) <= 0 or used + len(z) > room: continue
        out.append((i, z)); used += len(z)
    return '\n'.join([syn] + [z for _, z in sorted(out)]) if out else ''
def options(tool, room=2200, long=95):
    """Every option of a manual in a few words, so a wish in other words than the manual's can still find it."""
    out, used = [], 0
    for h, z in pieces(text(tool)):
        z = ' '.join(z.split())
        if not re.match(r'-{1,2}\w', z) or z[:12] in {o[:12] for o in out}: continue
        z = z[:long].rsplit(' ', 1)[0] if len(z) > long else z
        if used + len(z) > room: break
        out.append(z); used += len(z) + 1
    return '\n'.join(out)
