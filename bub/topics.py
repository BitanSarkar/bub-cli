"""Reads the topic file and works out which guide sections a request can be about."""
import os, re
PATH = os.environ.get('TH_TOPICS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'topics.md'))

def load(path=PATH):
    res, cur = [], None
    try: lines = open(path).read().split('\n')
    except OSError: return []
    for l in lines:
        m = re.match(r'\[(\w+)\]\s*(.*)', l)
        if m: cur = dict(name=m[1], secs=m[2], special=False, repo=False, rx=None, ext=set()); res.append(cur)
        elif not cur or l.startswith('#'): continue
        elif l.startswith('special'): cur['special'] = True; cur['repo'] = 'in-repo' in l
        elif l.startswith('words:'):
            w = [x.replace('\\ ', ' ') for x in re.findall(r'(?:\\ |\S)+', l[6:])]
            cur['rx'] = re.compile(r'(?<![\w-])(' + '|'.join(re.escape(x[:-1]) + r'\w*' if x.endswith('*') and len(x) > 1 else r'\w+' if x == '*' else re.escape(x) for x in w) + r')(?![\w-])')
        elif l.startswith('ext:'): cur['ext'] = set(l[4:].split())
    return res

def pick(text, repo, topics):
    """{topic name: number of hits} for the topics this request may use."""
    t = text.lower(); exts = set(re.findall(r'\.([a-z0-9]{1,5})\b', t)); out = {}
    for p in topics:
        n = len({m[0] for m in p['rx'].finditer(t)}) if p['rx'] else 0
        n += 2 * len(exts & p['ext'])
        if n or not p['special'] or (p['repo'] and repo): out[p['name']] = n
    if any(v for k, v in out.items() if k != 'mine'):  # something matched, so drop topics nothing points to
        out = {k: v for k, v in out.items() if v or k == 'mine' or any(q['name'] == k and q['repo'] and repo for q in topics)}
    return out

def allowed(sec, chosen, topics):
    for p in topics:
        if sec and any(sec == s or sec.startswith(s) for s in re.split(r',\s+(?=[A-Z])', p['secs'])) or sec and sec in p['secs']: return p['name'] in chosen
    return True
