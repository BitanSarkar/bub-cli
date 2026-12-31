#!/usr/bin/env python3
"""Turns a request into a plan of commands, using the guide and a local Ollama model."""
import hashlib, json, os, re, shlex, shutil, subprocess, sys, time, urllib.request
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'brain'))
sys.dont_write_bytecode = True
import aws, agent, clauses, decompose, gitsteps, engine, install, learn, manual, names, preview, scope, topics, twist, versions, writer, settings

GUIDE = os.environ.get('TH_GUIDE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'guide.md'))
MODEL = os.environ.get('TH_MODEL', 'bub-cli')
CACHE = os.environ.get('TH_CACHE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache.json'))
URL = 'http://localhost:11434/api/'
NUM = {'number', 'port', 'lines', 'days', 'minutes', 'limit', 'first', 'last', 'pid'}
EXT = {'ext', 'oldext', 'newext'}
SLOT = re.compile(r'<([a-z]+)>')
RISK = [(r'\brm\b', 'deletes for good'), (r'(?<!-empty )-delete\b', 'deletes files for good'),
        (r'reset\b.*--hard', 'throws away changes'), (r'\bgit\s+clean\b', 'deletes untracked files'),
        (r'\bgit\s+checkout\s+(--|HEAD\b|\S*\.)', 'throws away edits'), (r'\bgit\s+restore\b(?!.*--staged)', 'throws away edits'),
        (r'\bgit\s+branch\b.*(\s-D|--force)', 'may lose unmerged commits'), (r'\bgit\s+push\b.*(\s-f\b|--force|--delete)', 'rewrites or deletes on the remote'),
        (r'\bgit\s+stash\s+(drop|clear)', 'deletes stashed work'), (r'\b(sed|perl)\b.*\s-i', 'edits files directly'),
        (r'\b(dd|mkfs|shred|truncate)\b', 'can destroy data'), (r'\b(killall|pkill|kill)\b', 'stops programs'), (r'\bsudo\b', 'runs as administrator'),
        (r'\bmv\b(?!\s+-\w*n)', 'may overwrite a file'), (r'(?<![>&\d])>(?![>&(])\s*(?!/dev/null)\S', 'replaces the file'),
        (r'\b(terraform|kubectl)\b.*\b(destroy|delete|apply|undo|scale|restart)\b', 'changes live systems'), (r'(?<!worktree )\bprune\b(?!.*-exec)', 'deletes unused data')]

def api(path, body, timeout=45):
    r = urllib.request.Request(URL + path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try: return json.load(urllib.request.urlopen(r, timeout=timeout))
    except TimeoutError: return json.load(urllib.request.urlopen(r, timeout=timeout))  # the server can freeze on a request, so ask once more

def ensure_server():
    try: urllib.request.urlopen(URL + 'version', timeout=2); return
    except OSError: pass
    subprocess.Popen(['ollama', 'serve'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(40):
        time.sleep(.25)
        try: urllib.request.urlopen(URL + 'version', timeout=1); return
        except OSError: pass
    raise RuntimeError('Ollama did not start')

def load():
    out, cur, sec = [], None, ''
    for l in open(GUIDE):
        m = re.match(r'(?!#|==)(.+?) => (.+?)(?: ## (.*))?$', l.rstrip('\n'))
        if l.startswith('== '): sec = l[3:].strip()
        if m: out.append(dict(sec=sec, h=[x.strip() for x in m[1].split('|')], c=m[2].split(' ;; '), n=m[3] or '')); cur = None
        elif l.startswith('### '): cur = dict(sec=sec, h=[x.strip() for x in l[4:].split('|')], c=[], n=''); out.append(cur)
        elif l.startswith('#'): cur = None
        elif cur and re.match(r'`.+`\s*$', l): cur['c'].append(l.strip()[1:-1])
        elif cur and l.startswith('Note:'): cur['n'] = l[5:].strip()
    return [e for e in out if e['c']]

def vectors(entries):
    texts = ['search_document: ' + h for e in entries for h in e['h']]
    try: old = json.load(open(CACHE))
    except (OSError, ValueError): old = {}
    new = sorted(set(texts) - set(old))
    if new:
        for i in range(0, len(new), 100):
            for t, v in zip(new[i:i+100], api('embed', dict(model='nomic-embed-text', input=new[i:i+100]))['embeddings']): old[t] = [round(x, 5) for x in v]
        old = {t: old[t] for t in texts}
        json.dump(old, open(CACHE, 'w'))
    return old

FILE = r'(?<![\w/.@])[\w-]+\.[a-z][a-z0-9]{0,4}\b(?!/)'
GATES = [(r'list everything in a folder including', r'subfolder|recursive|everything|\ball\b|deep|nested'), (r'empty a file but keep it', r'\b(empty|clear|blank|wipe|erase)'), (r'delete a branch on the remote', r'remote|github|gitlab|origin|server|online'), (r'force push', r'force|rebase'), (r'(restart|shut down) the mac', r'\b(mac|macbook|laptop|computer|machine|system|imac|pc)\b'),
         (r'(stop the mac sleeping even|let the mac sleep again)', r'lid|disable|enable|again|allow'), (r'destroy everything terraform', r'terraform')]
CHANGES = re.compile(r'\b(mkdir|mv|cp|rm|touch|ln|chmod|kill|killall|unzip -n|zip|ditto|rsync -a |tar -[cx]|brew (install|uninstall|update|upgrade|cleanup|services st)|npm install|defaults write|osascript|networksetup|sudo|split|terraform (apply|destroy|init)|docker (stop|run|build|compose (up|down)|system prune)|kubectl (apply|scale|rollout (restart|undo)))\b|sed -i|-delete\b|(?<![2>&])>(?![&>]|\s*/dev)\s*\S|>>|\bgit (add|commit|push|pull|switch|stash (push|pop)|reset|merge|rebase|restore|revert|cherry-pick|init|clone|rm|tag -a|branch -[mdD]|remote (add|set-url))\b')
ACTION = r'\b(kill|stop|delete|remove|trash|bin|move|copy|rename|make|create|close|quit|open|install|fix|free|change|replace|set|turn|commit it|push|switch|restart|put|save|add|get rid|download|unzip|zip (?!files?\\b)|clear)\b'
CHECKS = re.compile(r"(?i)^(?:please |hey |can you |could you )*(?:check|test|verify|see|find out|tell me|confirm)\s+(?:if|whether|that|what|which|who|how|for)\b")
TOUCHES = re.compile(r'\bxattr\s+-\w*[dcw]|\blaunchctl\s+(?:bootout|bootstrap|load|unload|disable|enable|remove|kill|stop|kickstart)\b|\b(?:chflags|chown|tccutil|installer|softwareupdate -i)\b')
def doing(text=''):
    """What Bub is busy with, in the line that moves. It is gone before the answer."""
    import screen
    screen.think(); screen.think(text.rstrip('.')) if text else None
def silent(cmd):
    """Only sets something in this terminal and shows nothing, so it can never answer a question."""
    parts = [x.strip() for x in re.split(r'&&|;|\n', cmd) if x.strip()]
    return bool(parts) and bool(re.match(r'(?:export|unset|alias|unalias|source|\.|cd|pushd|popd|setopt|unsetopt|typeset|local|[A-Za-z_]\w*=\S*$)(?:\s+\S|$)', parts[-1])) and not re.fullmatch(r'(?:export|alias|typeset|setopt|unsetopt)(?: -\w+)?|alias [\w.-]+|cd', parts[-1]) and not re.search(r'\|', parts[-1])
WHEN = re.compile(r'(?i)\b(today|yesterday|tomorrow|tonight|now|current(?:ly)?|(?:this|last|next|past|previous) (?:\d+ )?(?:hours?|days?|weeks?|weekend|months?|quarter|years?|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|since|until|so far|january|february|march|april|may|june|july|august|september|october|november|december)\b')
def wants_to_see(t): return is_question(t) or bool(re.match(r'(?i)\s*(?:please |can you |could you )?(?:list|show|count|display|print|see|give me|get)\b', t))
def is_question(t):
    t = t.lower().strip()
    if CHECKS.search(t): return True
    return bool(re.match(r"(what|whats|what's|which|who|where|when|why|how (?!do i|can i|to\b)|is |are |am i|does |do i|did |any|anything|has |have i)", t)) and not re.search(ACTION, re.sub(r'(?:have|did|do) i\s+\w+(?:\s+to \w+)?|i (?:forgot|havent|haven.t) (?:to )?\w+|(?:have|has) been \w+', '', t))
# 1. topic filter: entries of a topic are only considered when the request or the current folder is about it
TOPICS = [('Git', r'\b(git|github|commit\w*|branch\w*|push\w*|pull\w*|merg\w+|stash\w*|repo\w*|remote|rebase|tags?|checkout|origin|staged?|unstage|clone|pr|untracked)\b', '.git'),
          ('Docker', r'\b(docker|containers?|compose|dockerfile)\b', ''),
          ('Kubernetes', r'\b(kubectl|kubernetes|k8s|pods?|clusters?|deployments?|namespaces?|helm|rollout|yaml)\b', ''),
          ('AWS', r'\b(aws|s3|ec2|buckets?|terraform|instances?|infrastructure)\b', ''),
          ('Python', r'\b(python3?|pip3?|venv|virtual|node|npm|nvm|java|maven|mvn|gradle|go|golang|rust|cargo|jdk|tests?|modules?|dependencies|requirements|packages?|project|script)\b', ''),
          ('Local AI', r'\b(ollama|models?|llm|qwen|llama)\b', ''),
          ('Homebrew', r'\b(brew|homebrew|packages?|install\w*|uninstall|formula\w*|casks?|upgrade|update)\b', '')]
def in_repo(dirs=('.',)):
    for d in dirs:
        d = os.path.realpath(os.path.expanduser(d))
        while len(d) > 1:
            if os.path.exists(d + '/.git'): return True
            d = os.path.dirname(d)
    return False
def on_topic(sec, t, repo):
    for name, words, mark in TOPICS:
        if sec.startswith(name): return bool(re.search(words, t)) or (mark == '.git' and repo)
    return True

# 3. commands that touch many files need a request that is about many files
BULK = re.compile(r'find .*(-delete|-exec (rm|mv|cp|sed))|\b(mv|cp|rm|sed -i)\b[^;&|]*\*|for f in .*\b(mv|cp|rm|unzip|sips|sed)\b|while IFS= read .*\b(mv|cp|rm|sed)\b')
MANY = r'\b(all|every|everything|each|any|files|photos|images|pictures|screenshots|videos|songs|pdfs|logs|documents|stuff|things|names|folders|[2-9]|\d\d+|newest|oldest|older|empty|\w+ files|(jpe?g|png|txt|md|csv|js|py|zip|mp3|mp4|heic|dmg)s)\b'
def many(t):
    t = re.sub(r'\b(?:called|named)\s+(?:"[^"]+"|\S+(?: \S+)?(?=\s+(?:in|on|and|to)\b|$)|\S+)', ' ', t)
    t = re.sub(r'\b(?:in|inside|from|on|to|into|under)\s+(?!all\b|every|each|any\b)(?:(?:my|the)\s+)?\w+(?:\s+folder)?(?=$|\s|,)', ' ', t)
    return bool(re.search(MANY, t))
def allowed(e, text, req):
    h, t = e['h'][0], (text + ' ' + req).lower()
    if any(re.search(r'\$<number>|-[fk]<number>', c) for c in e['c']) and not re.search(r'column \d|\d(st|nd|rd|th)|\b(first|second|third|fourth|fifth)\b', t): return False
    limit = re.search(r'\d\s?(kb?|mb?|gb?|megabytes?|gigabytes?)\b', t)  # an amount such as 100 MB
    if limit and h.startswith(('show the largest files here', 'list files by size')): return False
    if not limit and any('<size>' in c for c in e['c']): return False
    if h.startswith('list files by size') and re.search(r'\b(biggest|largest|heaviest|top)\b', t): return False
    if any(re.match(a, h) and not re.search(b, t) for a, b in GATES): return False
    if h.startswith('delete all files of one type') and re.search(FILE, text.lower()): return False
    if any(BULK.search(c) for c in e['c']) and (re.search(FILE, text.lower()) or not many(text.lower())): return False
    return not (is_question(req) and any(CHANGES.search(c) for c in e['c']))

# 2. meaning and exact words together
STOP = set('a an the my me i it is are be to of in on at for and or with from this that please can you do want need show tell give what which how there here file files folder'.split())
def stem(w): return re.sub(r'(?<=\w{3})(ing|ed|es|s)$', '', w)
def words(t): return {stem(w) for w in re.findall(r'[a-z0-9]+', t.lower()) if w not in STOP}
def word_index(entries):
    global IDF
    docs = [words(' '.join(e['h'])) for e in entries]; n = len(docs); df = {}
    for d in docs:
        for w in d: df[w] = df.get(w, 0) + 1
    IDF = {w: __import__('math').log(1 + n / c) for w, c in df.items()}
    for e, d in zip(entries, docs): e['w'] = d
IDF = {}
HERE_DIR = '.'  # follows "go to folder" steps inside a plan
def word_score(e, q):
    total = sum(IDF.get(w, 0) for w in q)
    return sum(IDF[w] for w in q & e['w']) / total if total else 0
WORDS_WEIGHT = float(os.environ.get('TH_WORDS', '.1'))

def search_all(entries, vec, q, k):
    return sorted(((sum(a*b for a, b in zip(q, vec['search_document: ' + e['h'][0]])), i) for i, e in enumerate(entries) if not CHANGES.search(' '.join(e['c']))), reverse=True)[:k]

def search(entries, vec, text, k, req=''):
    if not IDF or 'w' not in entries[0]: word_index(entries)
    t = (text + ' ' + (req or text)).lower(); repo = in_repo([HERE_DIR]); qw = words(text)
    tl = topics.load(); chosen = topics.pick(t, repo, tl); ok_topic = {x: topics.allowed(x, chosen, tl) if tl else on_topic(x, t, repo) for x in {e['sec'] for e in entries}}
    ok_perm = re.search(r'permanent|for good|forever|no way back|skip\w* the trash', (req or text).lower())
    q = api('embed', dict(model='nomic-embed-text', input='search_query: ' + text))['embeddings'][0]
    s = [(WORDS_WEIGHT * word_score(e, qw) + max(sum(a*b for a, b in zip(q, vec['search_document: ' + h])) for h in e['h']), i) for i, e in enumerate(entries) if (ok_perm or not e['h'][0].startswith('permanently')) and ok_topic[e['sec']] and allowed(e, text, req or text)]
    if not s: return search_all(entries, vec, q, k)
    return sorted(s, reverse=True)[:k]

CTX = int(os.environ.get('TH_CTX', '4096'))
def chat(system, user, schema=None, n=300): return engine.chat(system, user, schema, n, CTX)

SPLIT = """Split a request for the macOS terminal into the smallest number of steps, in the order they must run.
Rules:
- A request for one thing is ONE step. Only split when several different things are asked.
- Never add steps that were not asked for. Reasons, complaints and feelings are not steps: "i broke notes.txt, put it back how it was" is one step: "restore file notes.txt to the last commit".
- Copy every name, word, number and piece of text exactly as written. Each step must repeat the names it needs.
- "In folder X" means the first step is: go to folder X. Later steps then use plain names without X.
- Git: discard or stash changes BEFORE switching branch.
- Git: when changes are to be committed or pushed to a new, separate or different branch, add the step "create new branch NAME" BEFORE the step that edits files, even if the branch is only mentioned at the end. Then the last step is just: push the current branch.
- Git: "commit" is one step and "push" is a separate step. A commit step names the file, or says all changes, and includes the message if given.
Example request: in folder shop get rid of my changes, go to develop and set version.txt to 2.1, then commit and push it on a new branch bump-version
Example steps: ["go to folder shop", "remove all local uncommitted changes", "switch to branch develop", "create new branch bump-version", "replace the whole contents of file version.txt with text 2.1", "commit file version.txt", "push the current branch"]
Example request: how many pdf files are in my docs folder that mention tax
Example steps: ["how many pdf files are in my docs folder that mention tax"]"""
PICK = """You match one terminal step to an entry from a guide and fill in its blanks.
Answer with the entry number on the first line, then one line per blank written as blank=value. Nothing else. Example answer:
2
file=notes.txt
word=blue sky
- Choose the entry that does exactly what the step asks, or answer 0 if none does. Do not pick an entry that does something different, does more, or misses part of the step.
- Give every blank of that entry a value, copied exactly from the step or request. No quotes, no angle brackets.
- An ext blank is the bare extension, such as txt. A size blank looks like 100M or 2G. Column numbers count from 1.
- Earlier steps have already run, so the right folder and branch are already open. "merge X into main" is the same as merging X into the current branch.
- If a commit message is not given, still choose the commit entry and write a short message for its blank."""
GUESS = """You turn a request into ONE short zsh command line for macOS, run in the current folder.
macOS has BSD tools: sed -i '' (not sed -i), stat -f (not stat -c), no du -b, no find -printf, no head -n -1, no grep -P.
Never discard user data unless asked. Output only the command, no markdown, no explanation."""

def fill(cmd, vals):
    """Fill blanks with correct quoting for where each one sits in the command."""
    out, i, quote = '', 0, ''
    while i < len(cmd):
        m = SLOT.match(cmd, i)
        if m:
            k, v = m[1], vals[m[1]]
            if quote and k in ('folder', 'otherfolder'): v = os.path.expanduser(v)
            if quote == "'":
                if k in ('old', 'new', 'word') and re.search(r"sed .*'(s/|/)", cmd[:i]):
                    v = re.sub(r'([\\/&])' if k == 'new' else r'([\\/.*\[\]^$])', r'\\\1', v)
                v = v.replace("'", "'\\''")
            elif quote == '"': v = re.sub(r'([\\"$`])', r'\\\1', v)
            elif v == '~' : pass
            elif v.startswith('~/'): v = '~/' + shlex.quote(v[2:])
            elif k not in NUM: v = shlex.quote(v)
            out += v; i = m.end(); continue
        c = cmd[i]
        if c == '\\' and quote != "'": out += cmd[i:i+2]; i += 2; continue
        if c in '\'"': quote = '' if quote == c else (quote or c)
        out += c; i += 1
    return out

PATHS = ('folder', 'newfolder', 'otherfolder', 'file', 'otherfile', 'newfile', 'path', 'old')
VAGUE = set('here there this that it these those them everything all current this_branch file files folder folders branch repo url the my images pictures photos videos movies documents_ screenshots newest latest'.split())
def clean(k, v):
    v = str(v).strip().strip('<>')
    if k not in ('text', 'message', 'word', 'old', 'new', 'json'): v = re.sub(r'(?i)^(?:(?:my|the|this|your|a|an) )+(?=\S)', '', v)
    if k == 'folder' and v.lower() in ('here', 'this', 'current folder'): v = '.'
    if k not in ('text', 'message', 'word', 'new', 'json') and v.lower() in (VAGUE if 'folder' not in k else ('here', 'there', 'this', 'that', 'it', 'everything', 'all', 'current', 'folder')): return None
    if k == 'ext' and v.lower() in ('image', 'img', 'video', 'audio', 'screenshot', 'document', 'file', 'log file'): return None
    if k == 'host' and '.' not in v and v != 'localhost': return None
    if k == 'url' and not re.search(r'[.:/]', v): return None
    if len(v) > 1 and v[0] == v[-1] and v[0] in '\'"`': v = v[1:-1]
    if k in ('folder', 'file', 'branch', 'newfolder', 'path', 'app'): v = re.sub(r'(?i)^(?:the )?(\S+) (folder|directory|file|branch|app)$', r'\1', v)
    if k in EXT: v = v.lstrip('*.')
    if k == 'size':
        m = re.fullmatch(r'(\d+)\s*([kKmMgGtT])[bB]?', v)
        if m: v = m[1] + (m[2].lower() if m[2] in 'kK' else m[2].upper())
    if k in ('folder', 'newfolder', 'otherfolder') and len(v) > 1: v = v.rstrip('/')
    ok = bool(v) and '\n' not in v and '\0' not in v
    if k in NUM: ok = ok and bool(re.fullmatch(r'\d+(\.\d+)?', v))
    if k in EXT: ok = ok and bool(re.fullmatch(r'[A-Za-z0-9]+', v))
    if k == 'size': ok = ok and bool(re.fullmatch(r'\d+[ckMGTP]', v))
    if k not in ('text', 'message', 'word', 'old', 'new', 'number', 'json') and v.startswith('-'): ok = False
    return v if ok else None

WORDS = dict(one=1, first=1, two=2, second=2, three=3, third=3, four=4, fourth=4, five=5, fifth=5, six=6, seven=7, week=7, eight=8, nine=9, ten=10, day=1, today=1)
def grounded(k, v, req):
    r = req.lower()
    if k in NUM: return v in re.findall(r'\d+(?:\.\d+)?', r) or any(re.search(rf'\b{w}\b', r) and str(n) == v for w, n in WORDS.items())
    if k == 'size': return re.sub(r'\D', '', v) in re.findall(r'\d+', r)
    return v.lower() in r

def real_name(v, step):
    """If the step names a longer file that exists here, such as "my file.txt", use that."""
    try: here = [f for f in os.listdir('.') if len(f) > len(v) and f.lower().endswith(v.lower()) and f.lower() in step.lower()]
    except OSError: here = []
    return max(here, key=len) if here and not os.path.exists(v) else v

def safe_out(cmd):
    """Writing to the file being read would empty it, so go through a temporary file."""
    m = re.fullmatch(r"(.*\S)\s+>\s*(\S+|'[^']*')", cmd)
    if m and not m[1].startswith('printf') and re.search(r'(^|[\s<])' + re.escape(m[2]) + r'(\s|$)', m[1]):
        tmp = shlex.quote(m[2].strip("'") + '.tmp'); return f'{m[1]} > {tmp} && mv {tmp} {m[2]}'
    return cmd

def risks(cmd):
    bare = re.sub(r"'[^']*'", "''", cmd) if not re.search(r'\b(sed|perl)\b', cmd) else cmd
    return [w for p, w in RISK if re.search(p, bare)]

def static(cmd):
    if '\n' in cmd or len(cmd) > 250 or cmd.count('|') > 5: return 'too long and complicated'
    if SLOT.search(cmd) or re.search(r'(?i)your[ _-]?name|/path/to|example\.txt', cmd): return 'it contains a placeholder instead of a real value'
    if re.search(r'(^|[;&|]\s*|xargs |exec )(sudo )?rm\b', cmd) and re.search(r'[;&|]|-exec', cmd): return 'it deletes files as part of a longer command'
    if re.search(r'\b(numfmt|tac|sysdiagnose)\b|find .*-printf', cmd): return 'that tool or option does not exist on macOS'
    p = subprocess.run(['/bin/zsh', '-fnc', cmd], capture_output=True, text=True)
    if p.returncode: return p.stderr.strip()[:200]

def guess(step, req, entries, hits, feedback=''):
    ex = '\n'.join(f"- {entries[i]['h'][0]}: {' && '.join(entries[i]['c'])}" for _, i in hits[:4])
    u = f'Request: {step}' + feedback
    cmd = chat(GUESS + '\n\nExamples that work on this Mac:\n' + ex, u, n=120)
    bad = static(cmd)
    if bad: cmd = chat(GUESS + '\n\nExamples that work on this Mac:\n' + ex, u + f'\n\nYou answered: {cmd}\nThat is invalid: {bad}. Write a different command.', n=120); bad = static(cmd)
    if bad or is_question(req) and CHANGES.search(cmd): return None
    m = re.fullmatch(r'rm(?: -\w+)* ((?:[^\s;|&*]|\\ )+|\'[^\']*\'|"[^"]*")', cmd)
    if m and 'Trash' not in cmd and not re.search(r'permanent|for good|forever|no way back|skip', req.lower()): cmd = f'mv -n {m[1]} ~/.Trash/'
    return safe_out(cmd)

COMMON = set('but just only also please size sizes order is are was the a an my this that these it its here there all every each one them last first new current uncommitted local terminal mac macos folder file files branch text message subfolders everything later order size name names main_ lines line which what how many and or not then into from in to of with called named containing header column rows row number highest total human readable commit changes'.split())
def ignored(step, cmds, entry):
    """Names given in the step that the command does not use."""
    joined = ' '.join(cmds).lower(); known = set(re.findall(r'[a-z]+', ' '.join(entry['h']).lower()))
    names = re.findall(r'(?=\b(?:from|into|in|inside|to|called|named|file|folder|branch|under)\s+(?:(?:my|the|all)\s+)*([\w.~/-]*\w))', step.lower())
    files = [f for f in re.findall(r'(?<![\w/.@])[\w-]+\.[a-z][a-z0-9]{0,4}\b(?!/)', step.lower()) if f not in ('e.g',)]
    names += [f for f in files if f not in joined]
    return [n for n in dict.fromkeys(names) if n not in COMMON and n not in known and n not in joined and n.lstrip('.') not in joined]

MACDIRS = {d.lower(): '~/' + d for d in ('Downloads', 'Desktop', 'Documents', 'Pictures', 'Movies', 'Music', 'Library')} | {'applications': '/Applications'}
def locate(name, first=True, anywhere=False):
    """Where a folder the user named really is: in the current folder, else a standard Mac folder, else in home."""
    low = name.lower().rstrip('/')
    try: near = [d for d in os.listdir('.') if d.lower() == low and os.path.isdir(d)]
    except OSError: near = []
    if near and low in MACDIRS and os.path.realpath('.') == os.path.realpath(os.path.expanduser('~')): return MACDIRS[low]
    if near and (first or low not in MACDIRS): return low if low in near else near[0]
    if low in MACDIRS: return MACDIRS[low]
    if first and '/' not in low and low:
        for base in ('~', ICLOUD):  # your home folder, then iCloud Drive
            try: got = [d for d in os.listdir(os.path.expanduser(base)) if d.lower() == low and os.path.isdir(os.path.expanduser(f'{base}/{d}'))]
            except OSError: got = []
            if got: return f'{base}/{got[0]}'
        if anywhere:
            got = names.look(name, True)
            return names.short(got[0]) if got else spotlight(low)
    return None

ICLOUD = '~/Library/Mobile Documents/com~apple~CloudDocs'
FOUND = {}
def spotlight(name):
    """The folder with this name anywhere in your home folder, nearest the top first."""
    if name in FOUND: return FOUND[name]
    home = os.path.realpath(os.path.expanduser('~')); q = name.replace('\\', '').replace('"', '')
    try: t = subprocess.run(['/usr/bin/mdfind', '-onlyin', home, f'kMDItemContentType == "public.folder" && kMDItemFSName == "{q}"c'], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired): t = ''
    c = [x for x in t.split('\n') if x.startswith(home + '/') and os.path.isdir(x) and not re.search(r'/(node_modules|\.git|Caches|\.Trash)/', x) and (not x.startswith(home + '/Library/') or 'com~apple~CloudDocs' in x) and '%20' not in x]
    c.sort(key=lambda x: (x.count('/'), len(x)))
    FOUND[name] = '~' + c[0][len(home):] if c else None
    return FOUND[name]

def unquote(p):
    """The real path behind a quoted one, such as ~/'My Folder'."""
    try: return os.path.expanduser(shlex.split(p)[0])
    except (ValueError, IndexError): return os.path.expanduser(p.strip("'"))
PATH1 = r"(?:~/)?(?:'[^']*'|[^\s'&;|()]+)"

NOT_PLACES = set('mb gb kb order total detail details short reverse color green red python java node javascript bash zsh terminal finder chrome safari spotify brew homebrew git github docker background foreground english uppercase lowercase capitals half two pieces parts one line lines table bytes seconds minutes hours days week month year today yesterday it them there here this that general use front stage production staging'.split())
def place(step, first):
    """The folder a step should happen in, such as "in my Downloads folder"."""
    for m in re.finditer(r'\b(?:in|inside|from|on|under|within)\s+(?:(?:my|the|this|all|folder|directory)\s+)*([\w.-]*\w)(\s+(?:folder|directory))?', step, re.I):
        if m[1].lower() in MACDIRS or m[2] or first and os.path.isdir(m[1]) or re.search(r'(folder|directory)\s+$', step[m.start():m.start(1)], re.I):
            at = locate(m[1], first, True)
            if at: return m[1].lower(), at
        elif first and m[1].lower() not in NOT_PLACES and m[1].lower() not in COMMON and not re.search(r'\.\w+$', m[1]) and not re.match(r'\d+$', m[1]):
            at = locate(m[1], first, m[1] != m[1].lower())  # "in Projects": a bare name, searched everywhere when it has a capital
            if at: return m[1].lower(), at
    return None, None

def inside(cmds, at):
    where = '~/' + shlex.quote(at[2:]) if at.startswith('~/') else shlex.quote(at)
    if cmds[0].startswith('mdfind '): return [c.replace('mdfind ', f'mdfind -onlyin {where} ', 1) for c in cmds]
    return [f"(cd {'~/' + shlex.quote(at[2:]) if at.startswith('~/') else shlex.quote(at)} && {c})" for c in cmds]

def real_paths(cmd, step):
    """In a command that only looks, point file names that are not here to where they really are."""
    if CHANGES.search(cmd) or re.match(r'(mdfind|find|cd|git|docker|kubectl)\b', cmd): return cmd
    try: toks = shlex.split(cmd)
    except ValueError: return cmd
    for t in toks[1:]:
        if len(t) < 4 or t.startswith(('-', '/', '~', '.', '$')) or re.search(r'[*?|<>{}=%]', t) or os.path.exists(t) or not ('.' in t or ' ' in t or t[0].isupper()) or names.norm(t) not in names.norm(step) or re.search(r'\b(grep|sed|awk)\b', cmd) and '.' not in t: continue
        got = names.look(names.full(t, step))
        if '.' not in t and not re.search(r'(?i)\bfiles?\b', step): got = [x for x in got if names.norm(os.path.basename(x)) == names.norm(t)]
        if not got: continue
        p = names.short(got[0]); p = '~/' + shlex.quote(p[2:]) if p.startswith('~/') else shlex.quote(p)
        for raw in (f"'{t}'", f'"{t}"', t.replace(' ', '\\ '), t):
            if raw in cmd: cmd = cmd.replace(raw, p, 1); break
    return cmd

GITTY = re.compile(r"(?i)\b(?:git|branch(?:es)?|commit(?:s|ted)?|push(?:ed)?|pull(?:ed)?|merge[ds]?|rebase|stash|checkout|cherry.?pick|origin|upstream|pull request|pr)\b")
_br = {}
def branches():
    """The branch names of the repository you stand in."""
    at = os.getcwd()
    if at not in _br:
        try: t = subprocess.run(['git', 'for-each-ref', '--format=%(refname:short)', 'refs/heads', 'refs/remotes', 'refs/tags'], capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.TimeoutExpired): t = ''
        _br[at] = {x.lower() for l in t.split() for x in (l, l.split('/', 1)[-1])}
    return _br[at]
def is_branch(word, step, after=''):
    """In a request about git, "main" is a branch and not one of the folders with this name, unless the word folder stands next to it."""
    w = re.sub(r'^\W+|\W+$', '', word).lower()
    if re.match(r'(?i)\W*(?:folder|directory|dir)\b', after) or re.search(rf'(?i)\b(?:folder|directory)\s+(?:called\s+|named\s+)?{re.escape(w)}\b', step): return False
    if re.match(r'(?i)\W*branch(?:es)?\b', after) or re.search(rf'(?i)\bbranch\s+(?:called\s+|named\s+)?{re.escape(w)}(?!\S)', step): return True
    return bool(GITTY.search(step)) and (w in {'main', 'master', 'develop', 'dev', 'staging', 'production', 'release', 'head', 'origin', 'upstream', 'remote'} or w in branches())
def where(step):
    """Find "in <one of your folders>" and take it out of the request: (request without it, folder, other matches)."""
    m = re.match(r'(?i)((?:please )?(?:show|list|see|display|count|sort)(?: me)?)\s+(?:all )?(?:my|the)\s+(downloads|documents|desktop|pictures|movies|music)\b(?! folder)(.*)', step)
    if m: return f'{m[1]} files{m[3]}', os.path.expanduser(MACDIRS[m[2].lower()]), []
    for m in re.finditer(r'(?i)\b(?:in|inside|from|under|within|of)\s+(?:(?:my|the|this)\s+)?(?:(?:folder|directory)\s+(?:called\s+|named\s+)?)?(?=\S)', step):
        rest = step[m.end():].split()
        if not rest or re.search(r'(?i)\b(?:put|save|store|place|export|write|extract|unpack|unzip|drop|move|copy)\b[^,;]*$', step[:m.start()]) and re.match(r'(?i)in', m[0]): continue
        first = re.sub(r'\W+$', '', rest[0]).lower()
        if is_branch(first, step, ' '.join(rest[1:3])): continue
        if first in MACDIRS: n, w, got = 1, first, [os.path.expanduser(MACDIRS[first])]
        elif first in NOT_PLACES or first in COMMON and len(rest) == 1: continue
        else:
            n, w, got = names.phrase(rest, True)
            here = [d for d in os.listdir('.') if d.lower() == first and os.path.isdir(d)] if n < 2 else []
            if here: n, w, got = 1, first, [os.path.abspath(here[0])]
            if n == 1 and (first in COMMON or m[0].lower().startswith('of') and rest[0] == rest[0].lower()): continue
        if not n or re.match(r'(?i)of', m[0]) and not re.search(r'(?i)(inside|contents|content|files|folders|list) of', step[max(0, m.start()-9):m.start()+2]): continue
        tail = rest[n:]
        if n == 1 and tail and shutil.which(first) and not re.match(r'(?i)(folder|directory|dir)\b', tail[0]): continue
        if tail and re.sub(r'\W+$', '', tail[0]).lower() in ('folder', 'directory'): tail = tail[1:]
        left = re.sub(r'\s+', ' ', step[:m.start()] + ' '.join(tail)).strip(' ,')
        if re.fullmatch(r"(?i)(?:so |hey )?(?:what'?s|what is|what are|see|look)", left): left = 'list the files'
        if len(left.split()) < 2 and not re.match(r'(?i)(ls|list|files|folders|show)', left): continue
        return left, got[0], got[1:]
    return step, None, []

GO = re.compile(r"(?i)^\s*(?:please |hey |can you |could you )*(?:go ?to|go in(?:to|side)?|cd(?: in)?(?: ?to)?|jump (?:in)?to|switch to|navigate to|move (?:in)?to|open)\s+(?:(?:my|the)\s+)?(?:(?:folder|directory|dir|project|repo)\s+)?(?=\S)")
REPO = re.compile(r"(?i)\b(?:commits?|branch(?:es)?|git status|status|git log|log|changes|diff|stash(?:es)?|tags?|remotes?|contributors?|history)\s+(?:of|for|from|on|inside)\s+(?:(?:my|the)\s+)?(?:(?:folder|directory|project|repo(?:sitory)?)\s+)?(?=\S)")
def folder_at(words, step=''):
    """The longest run of words that is the name of a folder that really exists: (how many words, folder)."""
    for n in range(min(4, len(words)), 0, -1):
        name = re.sub(r'[,;:?!]+$|\.$', '', ' '.join(words[:n])).strip('"\'')
        if len(name) < 2 or n == 1 and is_branch(name, step, ' '.join(words[1:3])) or re.search(r'(?i)(?:^|\s)(?:and|then|to)(?:\s|$)', name): continue
        got = os.path.expanduser(name) if name[0] in '~/' else locate(name, True, True)
        if got and os.path.isdir(os.path.expanduser(got)): return n, os.path.abspath(os.path.expanduser(got))
    return 0, None
def task_folder(step):
    """"go to X and ..." and "the commits of X": (the request without the folder, the folder)."""
    m = GO.match(step)
    if m:
        rest = step[m.end():].split(); n, at = folder_at(rest, step); tail = rest[n:]
        if n and tail and re.fullmatch(r'(?i)(?:folder|directory|dir|project|repo)[,;]?', tail[0]): tail = tail[1:]
        if n and tail and (re.fullmatch(r'(?i)(?:and|then|,|&)', tail[0]) or rest[n - 1].endswith(',')):
            left = ' '.join(tail if rest[n - 1].endswith(',') and not re.fullmatch(r'(?i)(?:and|then)', tail[0]) else tail[1:]); left = re.sub(r'(?i)^then\s+', '', left)
            if left and not re.search(r'(?i)\bbranch\b', ' '.join(rest[:n])): return left, at
    m = REPO.search(step)
    if m:
        rest = step[m.end():].split(); n, at = folder_at(rest, step)
        if n and os.path.isdir(os.path.join(at, '.git')):
            tail = rest[n:]; tail = tail[1:] if tail and re.fullmatch(r'(?i)(?:folder|directory|project|repo(?:sitory)?)[?.,]?', tail[0]) else tail
            return re.sub(r'\s+(?:of|for|from|on|inside)\s+(?:(?:my|the)\s+)?(?:(?:folder|directory|project|repo(?:sitory)?)\s+)?$', ' ', step[:m.end()]).strip() + (' ' + ' '.join(tail) if tail else ''), at
    return step, None

NAMED = re.compile(r"(?i)\b(?:in|inside|from|under|within|of|go ?to|cd(?: to)?|into)\s+(?:(?:my|the)\s+)?(?:(?:folder|directory)\s+(?:called\s+|named\s+)?[\"']?(?P<a>[\w.~/-]+)|[\"']?(?P<b>[\w.~/-]+)[\"']?\s+(?:folder|directory)\b)")
MAKES = re.compile(r"(?i)\b(?:make|create|creating|new|mkdir|put|save|store|move|copy|extract|unzip|unpack|untar|download|clone|export|rename|call(?:ed)? it|install|docker|container|bucket|s3|server|ssh|remote|volume|pod|zip|archive|backup|sync)\b")
def lost_folder(step):
    """A folder was named for the task, but there is none with this name. Then Bub asks, and never works in the wrong place."""
    if MAKES.search(step): return ''
    for m in NAMED.finditer(step):
        n = (m['a'] or m['b']).strip('.,;:?!'); low = n.lower()
        if len(n) < 3 or is_branch(n, step, step[m.end():]) or low in NOT_PLACES or low in COMMON or low in MACDIRS or low in ('this', 'that', 'the', 'current', 'same', 'each', 'every', 'any', 'all', 'one', 'other', 'another', 'whole', 'home', 'parent', 'root', 'main', 'top', 'project', 'and', 'then', 'with', 'here', 'trash', 'system', 'user', 'library', 'applications', 'working', 'first', 'last', 'big', 'biggest', 'empty', 'hidden', 'and'): continue
        if '/' in n or n[0] == '~': ok = os.path.isdir(os.path.expanduser(n))
        else: ok = locate(n, True, True) or names.look(n, True)
        if not ok: return n
    return ''
def resolve(step, req, entries, vec, first=True, went=()):
    if first and not re.match(r'(?i)(?:please )?(?:go|take me|bring me|jump|cd|move|switch)\s+(?:in|into|to)\b', step) and not re.search(r'(?i)\bgit\b', step):
        left, at, more = where(step)
        if at and os.path.isdir(at):
            global HERE_DIR
            home, back = os.getcwd(), HERE_DIR
            try:
                os.chdir(at); HERE_DIR = '.'
                ask = left if re.search(r'(?i)\b(here|to|into|called|named)\b', left) else left.rstrip('?.! ') + ' here'
                out = resolve_here(ask, ask if step == req else req, entries, vec, True, went)
            except OSError: out = None
            finally: os.chdir(home); HERE_DIR = back
            if out and out['cmds']:
                same = os.path.realpath(at) == os.path.realpath(home)
                if not same: out['cmds'] = inside(out['cmds'], names.short(at))
                if more and not same: out['info'].append(f'there is another folder with that name: {names.short(more[0])}')
                out['step'] = step; return out
    return resolve_here(step, req, entries, vec, first, went)

def resolve_here(step, req, entries, vec, first=True, went=()):
    """Split the request into clauses, look up only its main part, then add the other clauses one by one."""
    if not twist.details(step): return finish(step, resolve_plain(step, req, entries, vec, first, went), [])
    c = clauses.split(step, chat)
    if not c: return finish(step, resolve_plain(step, req, entries, vec, first, went), [])
    main = clauses.core(c)
    out = resolve_plain(main, main if step == req else req, entries, vec, first, went)
    if not out['cmds']: return finish(step, resolve_plain(step, req, entries, vec, first, went), [])
    left = []
    for k in ('limit', 'only', 'except', 'also', 'show'):
        if not c.get(k): continue
        if k == 'limit' and re.search(r'\d', c[k]) and re.search(rf"(?<!\d){re.search(r'[0-9]+', c[k])[0]}(?!\d)", ' '.join(out['cmds'])): continue
        new = clauses.apply(out['cmds'][-1], k, c[k])
        if new and not static(new): out['cmds'][-1] = new
        else: left.append(c[k])
    out['clauses'] = {k: v for k, v in c.items() if v}
    return finish(step, out, left)

def finish(step, out, left):
    """Anything the command shows no sign of handling goes to the model, and is never green."""
    if not out['cmds']: return out
    was = ' && '.join(out['cmds']); lost = twist.missing(step, out['cmds'], out['entry'])
    todo = lost + [x for x in left if twist.missing('x but ' + x, out['cmds'], out['entry']) and not any(x in y or y in x for y in lost)]
    out['risks'] = sorted({x for c in out['cmds'] for x in risks(c)})
    if not todo:
        if left: out['source'] = 'guess'; out['info'].append(f'please check "{left[0]}"')
        return out
    ask = f"They asked: {step}\nCommand so far: {was}\nIt still has to handle: {'; '.join(todo)}"
    try: ask += '\nNames here: ' + ', '.join(sorted(x for x in os.listdir('.') if not x.startswith('.'))[:20])[:400]
    except OSError: pass
    for m in re.findall(r'[\w-]+\.csv', step):
        try: ask += f"\nFirst lines of {m}: " + ' / '.join(open(m).read(400).split('\n')[:2])
        except OSError: pass
    cmd = chat(twist.EDIT, ask, n=110); bad = static(cmd); still = [] if bad else twist.missing(step, [cmd], out['entry'])
    out['source'] = 'guess'
    if bad or CHANGES.search(cmd) and not CHANGES.search(was) and is_question(step): out['info'].append(f'does not handle "{todo[0]}"'); return out
    out.update(cmds=[safe_out(cmd)], risks=risks(cmd)); out['info'] = [f'adjusted for "{todo[0]}"'] + [f'still does not handle "{x}"' for x in still]
    return out

def resolve_plain(step, req, entries, vec, first=True, went=()):
    out = pick(step, req, entries, vec, first)
    for n, c in enumerate(out['cmds']):  # "go to X" must lead to a folder that exists
        m = re.fullmatch(f'cd ({PATH1})', c)
        if m and first and not os.path.isdir(unquote(m[1])):
            at = locate(os.path.basename(unquote(m[1]).rstrip('/')), True, True)
            if at: out['cmds'][n] = 'cd ' + ('~/' + shlex.quote(at[2:]) if at.startswith('~/') else shlex.quote(at)); out['source'] = 'guide'; out['info'] = []
            else: out['source'] = 'guess'; out['info'].append(f'there is no folder called {m[1]}')
    name, at = place(step, first)
    used = ' '.join(out['cmds']).lower()
    if at and out['cmds'] and name not in used and at not in went and name not in out['entry'].lower():
        out['cmds'] = inside(out['cmds'], at)
        out['info'] = [i for i in out['info'] if i != f'does not use "{name}" from your request']
        if out['source'] == 'guess' and out.pop('only', None) == [name]: out['source'] = 'guide'
    if first and out['cmds'] and at is None:
        new = [real_paths(c, step) for c in out['cmds']]
        if new != out['cmds']: out['cmds'] = new; step = ' '.join(w for w in step.split() if not re.search(r'[(),]', w)) if len(step.split()) > 12 else step
    # last gate, for every kind of answer: a name you gave must be used, or the answer is not green
    if out['cmds']:
        e = next((x for x in entries if x['h'][0] == out['entry']), dict(h=['']))
        lost = [x for x in ignored(step, out['cmds'], e) if names.norm(x) not in names.norm(' '.join(out['cmds'])) and x not in ' '.join(went).lower() and x not in NOT_PLACES]
        for x in lost:
            out['source'] = 'guess'; out['info'] = [i for i in out['info'] if f'"{x}"' not in i]
            out['info'].append(f'could not find a folder called "{x}", so this does not use it' if re.search(rf'\b(in|inside|from|under)\s+(?:my |the )?{re.escape(x)}\b', step.lower()) else f'does not use "{x}" from your request')
    return out

def from_manual(step, req, only_named=False):
    page = manual.lookup(step, lambda texts: api('embed', dict(model='nomic-embed-text', input=texts))['embeddings'], only_named)
    if not page: return None
    cmd = chat(manual.ASK, f"Manual of {page['tool']}:\n{page['text']}\n\nRequest: {step}", n=120)
    if static(cmd) or not manual.valid(cmd, page) or is_question(req) and CHANGES.search(cmd): return None
    return dict(step=step, cmds=[safe_out(cmd)], source='guess', entry='', sim=0, info=[f"written from the manual of {page['tool']}"], note='', risks=risks(cmd))

def pick(step, req, entries, vec, first=True, hits=None, given=None):
    m = re.match(r'(?:please )?(?:use|using|with) ([a-z][\w.+-]*)\b', step.lower())
    if m and not any(re.match(re.escape(m[1]) + r'\b', c) for _, i in search(entries, vec, step, 3, req) for c in entries[i]['c']) or m and re.search(r'\d', step):
        got = from_manual(step, req, True)
        if got: return got
    again = hits is not None
    hits = hits or search(entries, vec, step, 6, req)
    if not again and hits[0][0] > 1.05: hits = hits[:1]  # practically the same words as a guide heading
    top = entries[hits[0][1]]
    if len(hits) == 1 and not any(SLOT.search(c) for c in top['c']):
        return dict(step=step, cmds=top['c'], source='guide', entry=top['h'][0], sim=round(hits[0][0], 2), info=[], note=top['n'], risks=sorted({x for c in top['c'] for x in risks(c)}))
    listing = '\n'.join(f"{n}. {' | '.join(entries[i]['h'][:3])} [blanks: {', '.join(dict.fromkeys(SLOT.findall(' '.join(entries[i]['c'])))) or 'none'}] does: {' && '.join(entries[i]['c'])[:90]}" for n, (_, i) in enumerate(hits, 1))
    note = ''
    for attempt in (0, 1):
        r = given.split('\n') if given and not attempt else chat(PICK, f'Whole request: {req}\nStep to match: {step}\n\nEntries:\n{listing}{note}', n=120).split('\n')
        m = re.match(r'\s*(\d+)', r[0])
        r = dict(choice=int(m[1]) if m and int(m[1]) <= len(hits) else 0, values=[dict(zip(('blank', 'value'), x.split('=', 1))) for x in r[1:] if '=' in x])
        if not r['choice']: break
        sim, i = hits[r['choice']-1]; e = entries[i]
        need = list(dict.fromkeys(s for c in e['c'] for s in SLOT.findall(c)))
        got = {x['blank'].strip('<> '): x['value'] for x in r['values']}
        if len(need) == 1 and len(got) == 1: got = {need[0]: next(iter(got.values()))}
        vals = {k: clean(k, got[k]) if k in got else None for k in need}
        if 'number' in vals and (vals['number'] is None or not grounded('number', vals['number'], req)) and re.search(r'-n <number>', ' '.join(e['c'])): vals['number'] = '10'
        for k in vals:
            if vals[k] and k in PATHS: vals[k] = names.full(real_name(vals[k], step), step)
        found = []
        if first and not re.match(r'(mkdir|touch|printf|git |docker|kubectl|aws)', e['c'][0]):
            for k in ('file', 'path', 'old', 'folder', 'otherfile'):
                v = vals.get(k)
                if not v or v.startswith(('/', '~', '.')) or os.path.exists(v) or k == 'old' and 'sed' in e['c'][0] or v.lower() in MACDIRS: continue
                if k == 'old' and '<new>' in ' '.join(e['c']): continue  # a rename must stay where the file is
                got = names.look(v, True if k == 'folder' else None)
                if got: found.append((k, names.short(got[0]), len(got))); 
        missing = [k for k, v in vals.items() if v is None]
        if missing:
            note = f"\n\nYour last answer picked {r['choice']} but had no usable value for: {', '.join(missing)}. Fill every blank, or choose 0."; continue
        left = ignored(step, [fill(c, vals) for c in e['c']], e)
        spot = place(step, first)[0]
        if [x for x in left if x != spot] and not attempt:
            note = f"\n\nYour last answer was entry {r['choice']}, but its command would ignore: {', '.join(left)}. Choose the entry that uses it, or 0."; continue
        loose = [k for k in vals if k in NUM and k not in ('number', 'port') or k == 'number' and '$<number>' in ' '.join(e['c']) + ' ' or k == 'number' and re.search(r'-[kf]<number>', ' '.join(e['c']))]
        loose = [k for k in loose if not grounded(k, vals[k], req)]
        if loose and not attempt:
            note = f"\n\nYour last answer was entry {r['choice']}, but the request gives no value for: {', '.join(loose)}. Choose an entry that fits what was given, or 0."; continue
        made_up = [k for k, v in vals.items() if not grounded(k, v, req) and not (k == 'number' and v == '10' and re.search(r'-n <number>', ' '.join(e['c'])))]
        if not e['c'][0].startswith('mkdir'):
            for k in ('folder', 'otherfolder'):
                if vals.get(k): vals[k] = locate(vals[k], first, True) or vals[k]
        for k, p, n in found: vals[k] = p
        cmds = [safe_out(fill(c, vals)) for c in e['c']]
        sure = not [k for k in made_up if k != 'message'] and sim >= .66
        info = [f'message written for you: {vals["message"]}'] if made_up == ['message'] else [f'{k} was guessed: {vals[k]}' for k in made_up]
        info += [f'{n} files have that name, this is the one nearest the top' for k, p, n in found if n > 1]
        info += [f'does not use "{x}" from your request' for x in left]
        return dict(step=step, cmds=cmds, source='guide' if sure and not left else 'guess', only=left if sure else None, entry=e['h'][0], sim=round(sim, 2), info=info, note=e['n'], risks=sorted({x for c in cmds for x in risks(c)}))
    got = from_manual(step, req)
    if got: return got
    cmd = guess(step, req, entries, hits)
    for sim, i in hits if cmd else []:  # the model wrote exactly what a guide entry says
        e = entries[i]
        if len(e['c']) == 1:
            m = re.fullmatch(SLOT.sub(lambda m: r"(\S+|'[^']*')", re.escape(e['c'][0])), cmd)
            if m and all(g.strip("'").lower() in req.lower() for g in m.groups()):
                return dict(step=step, cmds=[cmd], source='guide', entry=e['h'][0], sim=round(sim, 2), info=[], note=e['n'], risks=risks(cmd))
    return dict(step=step, cmds=[cmd] if cmd else [], source='guess', entry='', sim=round(hits[0][0], 2), info=[] if cmd else ['no working command found'], note='', risks=risks(cmd) if cmd else [])

UNIT = re.compile(r'(?i)[,\s]*\b(?:but|and|also|please|with)?\s*(?:(?:show|give|display|print|list|tell)\s+(?:me\s+)?)?(?:the\s+|their\s+)?(?:sizes?\s+|it\s+|them\s+)?(?:shown\s+)?(?<![\d])(?<!\d )\b(?:in|as)\s+(kb|mb|gb|kilobytes?|megabytes?|gigabytes?)\b')
def in_unit(cmd, unit):
    """Turn the sizes a command prints into one unit. Returns None if it does not print sizes this can convert."""
    div, digits = dict(k=(1000, 0), m=(1000000, 1), g=(1000000000, 2))[unit[0].lower()]
    show = lambda per: f"awk '{{b=$1*{per}; sub(/^[0-9]+[[:space:]]+/, \"\"); printf \"%.{digits}f {unit[0].upper()}B  %s\\n\", b/{div}, $0}}'"
    if '-exec du -A --si {} +' in cmd: return cmd.replace('-exec du -A --si {} +', "-exec stat -f '%z %N' {} +").replace('sort -rh', 'sort -rn') + ' | ' + show(1)
    if re.match(r'du -(s --si|sh) ', cmd): return re.sub(r'^du -(s --si|sh) ', 'du -sk ', cmd).replace('sort -rh', 'sort -rn') + ' | ' + show(1024)

def embed(texts): return api('embed', dict(model='nomic-embed-text', input=texts))['embeddings']

def quick(req, entries, vec):
    """A guide task without blanks that is almost the same sentence: no model needed."""
    h = search(entries, vec, req, 2, req)
    if h and not any(SLOT.search(c) for c in entries[h[0][1]]['c']) and h[0][0] >= .875 and not re.search(r'\d|\w\.\w', req) and not twist.details(req) and not where(req)[1]:
        e = entries[h[0][1]]; return dict(step=req, cmds=list(e['c']), source='guide', entry=e['h'][0], sim=1, info=[], note=e['n'], risks=sorted({x for c in e['c'] for x in risks(c)}), how='guide')

PLAINLY = set('ls cd cat mkdir touch cp mv rm echo pwd head tail wc sort uniq open grep'.split())
def write(req, entries, vec, shortcuts=True):
    """The trained model writes the whole command, with your real folder in view."""
    left, at, more = where(req); home = os.path.realpath(os.path.expanduser('~')); wrap_in = None; ask, back = req, os.getcwd()
    left2, at2 = task_folder(req) if not at else (req, None)
    lost_at = '' if at or at2 else lost_folder(req)
    if lost_at: return dict(step=req, cmds=[], question=f'I cannot find a folder called "{lost_at}". Where is it, or what is it called exactly?', source='guess', entry='', sim=0, info=[], note='', risks=[], how='ask')
    if at2 and os.path.realpath(at2) == os.path.realpath(back): ask = left2.rstrip('?.! ') + ' here'  # the folder you named is the one you are in
    elif at and os.path.realpath(at) == os.path.realpath(back): ask = left if re.search(r'(?i)\bhere\b', left) else left.rstrip('?.! ') + ' here'
    elif at2 and os.path.realpath(at2) != os.path.realpath(back): wrap_in = at2; ask = left2.rstrip('?.! ') + ' here'
    elif at and os.path.isdir(at) and os.path.realpath(at) != os.path.realpath(back) and (os.path.dirname(os.path.realpath(at)) != home):
        wrap_in = at; ask = left if re.search(r'(?i)\b(here|to|into|called|named)\b', left) else left.rstrip('?.! ') + ' here'
    else:
        m = re.match(r'(?i)(?:please )?(?:go|take me|bring me|jump|cd)\s+(?:in|into|to|over to)\s+(?:my |the )?(.+?)(?: folder)?[?.! ]*$', req)
        at2 = locate(m[1], True, True) if m else None
        if at2: return dict(step=req, cmds=['cd ' + ('~/' + shlex.quote(at2[2:]) if at2.startswith('~/') else shlex.quote(at2))], source='guide', entry='', sim=1, info=[], note='', risks=[], how='names')
    try:
        if wrap_in: os.chdir(wrap_in)
        ctx = writer.context(ask); al = learn.aliases() if shortcuts else {}; ln = learn.alias_line(ask, embed) if shortcuts else ''
        if ln: ctx += '\n' + ln
        if WHEN.search(ask): ctx += f"\nToday is {time.strftime('%A, %Y-%m-%d')}."
        near = names.near(ask)
        if near: ctx += '\n' + near
        doing('looking for the right program...'); best = learn.hints(ask, embed); tips = learn.hint_lines(best)
        base = ctx; t0 = time.time(); fit = learn.shared_candidates(ask, base, embed); t1 = time.time(); drafts = [writer.ask(base, ask)]; t2 = time.time(); cmd = drafts[0]; sub = ''; way = 'memory'
        main = lambda c: next((p for p in writer.programs(c) if learn.known(p) and p not in ('cd', 'echo')), None)
        tool = next((n for n in fit if learn.known(n)), None); used = main(cmd)
        if cmd.startswith('ASK'):  # it asks about something that is simply here
            here = set(os.listdir('.')); tool = tool if any(x.strip('/') in here for x in re.findall(r'[`"\']([^`"\']+)[`"\']', cmd)) else None
            if not tool: way = 'asks'
        elif used and used in PLAINLY and used in fit[:2]: tool = None  # nobody needs the manual for a plain ls
        elif used and used in fit and used not in PLAINLY: tool = used if fit.index(used) == 0 or learn.subcommand(cmd, used) else tool
        if used == 'defaults': tool = 'defaults'  # the names of settings are looked up, never guessed
        if not tool and used and not cmd.startswith('ASK') and [n for n in re.findall(r'\d+', ask) if n not in cmd]: tool = used  # a number from the request got lost, such as the 256 in sha256: read the help before answering
        same = None
        if tool:  # read once, never twice: a second page only confuses it
            doing(f'reading how {tool} works...')
            way = 'read'; sub = '' if cmd.startswith('ASK') else learn.subcommand(cmd, tool); ctx = base + ('\n' + tips if tips else '') + '\n' + learn.lesson(tool, ask, sub) + learn.others(fit, tool); c1 = writer.ask(ctx, ask); drafts.append(c1)
            if not c1.startswith('ASK') or cmd.startswith('ASK'): same = re.sub(r'\W+', ' ', c1) == re.sub(r'\W+', ' ', cmd); cmd = c1
        if same is False and not cmd.startswith('ASK'):  # two drafts, two answers: a third one from another angle, and the majority counts
            doing('my first two ideas differ, so I take a third look...')
            other = main(drafts[0]) if main(drafts[0]) != tool else next((e['t'] for _, e in best if e['t'] != tool and learn.known(e['t'])), None)
            c3 = writer.ask(base + ('\n' + tips if tips else '') + ('\n' + learn.lesson(other, ask, learn.subcommand(drafts[0], other)) if other else '') + learn.others(fit, other or tool), ask); drafts.append(c3); cmd = learn.choose_draft(drafts, ask, static, writer.problem); same = learn.plain(drafts[0]) == learn.plain(cmd) and learn.plain(c3) == learn.plain(cmd) or learn.plain(drafts[1]) == learn.plain(c3)
        doubt = next((d for d in drafts if d.startswith('ASK')), None)
        if doubt and way != 'asks' and not (cmd.startswith('ASK') or tool and drafts[0] is doubt and not CHANGES.search(re.sub(r"'[^']*'", '', cmd)) and not risks(cmd) and not re.search(r'\b(trash|rm|mv)\b', cmd)): cmd = doubt  # one draft wanted to ask first, and this would change something
        times = [round(t1 - t0, 1), round(t2 - t1, 1), round(time.time() - t2, 1)]
        first = cmd = learn.expand(cmd, al)[0]
        if wants_to_see(ask): first = cmd = re.sub(r'^(?:(?:export|unset) \w+\s*(?:&&|;)\s*)+(?=\S)', '', cmd)
        if ln and wants_to_see(ask) and silent(cmd): os.chdir(back); return write(req, entries, vec, False)  # one of your shortcuts only sets something: think again without them
        if cmd.startswith('ASK'): return dict(step=req, cmds=[], question=cmd[4:].strip(': '), source='guess', entry='', sim=0, info=[], note='', risks=[], how='ask', drafts=drafts, fit=fit, way=way, times=times, same=same)
        cmd = writer.tidy(cmd, ask); bad = writer.problem(cmd, ask, static) or learn.broken(cmd) or names.other_app(cmd, ask) or aws.old_dates(cmd, ask); go = 0
        q = writer.must_ask(cmd, ask)
        if q: return dict(step=req, cmds=[], question=q, source='guess', entry='', sim=0, info=[], note='', risks=[], how='ask', drafts=drafts, fit=fit, way=way, times=times, same=same)
        if not bad and is_question(ask) and (CHANGES.search(re.sub(r"'[^']*'", '', cmd)) or TOUCHES.search(cmd)): bad = 'it changes something, but the request only asks to see something'
        if not bad and wants_to_see(ask) and silent(cmd): bad = 'it only sets something and prints nothing, but the request asks a question. Write the command that shows the answer'; ctx = '\n'.join(l for l in ctx.split('\n') if not l.startswith('Shortcuts from'))  # the shortcut that misled it is left out of the second try
        gone_tool = re.match(r'(\S+) is not installed on this Mac', bad or '')
        if gone_tool and re.search(rf'(?i)\b{re.escape(gone_tool[1])}\b', ask):  # the person named it, so nothing else is used in its place without asking
            return dict(step=req, cmds=[], question=f'{gone_tool[1]} is not installed on this Mac. Should I install it, or do this another way?', source='guess', entry='', sim=0, info=[], note='', risks=[], how='ask', drafts=drafts, fit=fit, way=way, times=times, same=same)
        if bad:
            doing('that was not right yet, trying again...')
            c2 = writer.ask(ctx, ask + f'\n(Do not answer: {first[:200]}\nbecause {bad}.)'); c2 = writer.tidy(c2, ask); go = 1
            if not c2.startswith('ASK') and not writer.problem(c2, ask, static) and not learn.broken(c2) and not aws.old_dates(c2, ask) and not (is_question(ask) and (CHANGES.search(re.sub(r"'[^']*'", '', c2)) or TOUCHES.search(c2) or silent(learn.expand(c2, al)[0]))): cmd, bad = learn.expand(c2, al)[0], ''
        if bad: return dict(step=req, cmds=[], bad=bad, source='guess', entry='', sim=0, info=[], note='', risks=[], how='bad', drafts=drafts, fit=fit, way=way, times=times, same=same)
        cmd = writer.regions(agent.widen(safe_out(real_paths(cmd, ask) if not wrap_in else cmd), req), ask); lost = twist.missing(ask, [cmd]); gone = [x for x in ignored(ask, [cmd], dict(h=[''])) if x not in NOT_PLACES]
    finally: os.chdir(back)
    out = dict(step=req, cmds=[cmd], source='guide', entry='', sim=0, info=[], note='', risks=risks(cmd), how='writer', retry=go, lost=lost, gone=gone, drafts=drafts, fit=fit, way=way, times=times, same=same)
    if wrap_in: out['cmds'] = inside(out['cmds'], names.short(wrap_in))
    elif at and os.path.isdir(at) and os.path.realpath(at) != os.path.realpath(back) and os.path.basename(at.rstrip('/')).lower() not in cmd.lower() and not cmd.startswith(('cd ', '(cd ')):  # the folder you named wins over the one you are in
        out['cmds'] = inside(out['cmds'], names.short(at)); out['gone'] = [x for x in gone if x.lower().strip('~/') not in at.lower()]; gone = out['gone']
    if re.search(r'\baws ce ', cmd): out['note'] = 'AWS charges about 1 cent for every cost request like this'
    odd = settings.invented(cmd)
    if odd: out['source'] = 'guess'; out['info'].append(f'I do not know a Mac setting called "{odd}", so this may do nothing')
    for x in lost[:1]: out['source'] = 'guess'; out['info'].append(f'please check "{x}"')
    for x in gone[:1]: out['source'] = 'guess'; out['info'].append(f'does not use "{x}" from your request')
    if go: out['source'] = 'guess'
    return out

def guide_tips(q, entries, vec, most=3):
    """The guide's best matches in one line each. The model decides whether one of them fits."""
    try: hits = search(entries, vec, q, most)
    except Exception: return []
    return [f"{entries[i]['h'][0]} => {' && '.join(entries[i]['c'])}"[:230] for s, i in hits if s >= .55]

def going(req):
    """Where a sentence like "go to the shop folder" leads: also for folders with a dot in the name, like shop.com, when they are on this Mac."""
    to = agent.go(req, locate, in_repo())
    if to: return to
    m = agent.GO.match(req); got = [p for p in names.look(m[2], True) if os.path.isdir(p)] if m and re.search(r'\w\.\w+$', m[2]) else []
    return ('open' if m[1].lower() == 'open' else 'cd', got, m[2]) if got else None
def may(req, take=''):
    """The first door: a request that Bub does not do ends here, before anything is looked up, thought or written."""
    import refuse, screen
    to = None if take else going(req)
    if to and to[1]: return  # only going to a folder that is on this Mac: this never becomes more than a cd
    screen.think('may')
    try: engine.current()[0] != 'own' and not brain_there() or brain_up(); refuse.check(req, take)
    finally: screen.think()
def brain_there():
    import brain; return bool(brain.base() and brain.program())
def brain_up():
    import brain, screen; brain.up(lambda t: screen.think('wake')); screen.think('may')
def plan(req, log=None):
    may(req)
    try: return true_case(plan_quiet(req, log))
    finally: doing()

def forgotten(req, plain_words):
    """A repository named in the request but missing from the steps is put back, so that nothing happens in the wrong place."""
    if plain_words.startswith('go to '): return plain_words
    for t in dict.fromkeys(re.findall(r'[\w][\w.+-]{2,}', re.sub(r'"[^"]*"', ' ', req))):
        t = t.strip('.,'); low = t.lower()
        if low in plain_words.lower() or low in COMMON or low in NOT_PLACES or is_branch(t, req): continue
        got = [p for p in names.look(t, True) or [] if os.path.basename(p).lower() == low and os.path.isdir(os.path.join(p, '.git'))]
        if got: return f'go to {t} folder, {plain_words}'
    return plain_words
def true_case(steps):
    """README.MD and README.md are the same file for the Mac, but not for git: names are written the way the file is really called."""
    base = os.getcwd()
    for s in steps:
        for i, c in enumerate(s['cmds']):
            m = re.fullmatch(r'cd (.+)', c)
            if m:
                try: base = os.path.join(base, os.path.expanduser(''.join(shlex.split(m[1].replace("~/'", "'~/"))[:1])))
                except ValueError: pass
                continue
            at = base; w = re.match(r"\(cd (\S*'[^']*'|\S+) && ", c)
            if w:
                try: at = os.path.join(base, os.path.expanduser(shlex.split(w[1].replace("~/'", "'~/"))[0]))
                except (ValueError, IndexError): pass
            try: real = {x.lower(): x for x in os.listdir(at)}
            except OSError: continue
            def fix(k): n = real.get(k[0].lower()); return n if n and n != k[0] and k[0] not in real.values() else k[0]
            s['cmds'][i] = ''.join(p if q % 2 else re.sub(r"(?<![\w./*?-])[\w-]+(?:\.[\w-]+)+(?![\w/*?-])", fix, p) for q, p in enumerate(re.split(r"('[^']*'|\"[^\"]*\")", c)))
    return steps

def the_manual(q, ctx):
    """The text of the one tool that fits, in the form the add-on was trained with, or ''. Plain file commands need none."""
    try: fit = learn.shared_candidates(q, ctx, embed)
    except Exception: return ''
    import teach; no = {x.casefold() for x in teach.stops()}; t = next((n for n in fit if learn.known(n) and n.casefold() not in no), None); return learn.lesson(t, q) if t and t not in PLAINLY else ''

def never(cmd):
    """What this command would do, when it is one that Bub never runs, else ''."""
    l, what, more = scope.judge(cmd, risks(cmd)); return (what or 'is on the list of what I never do') + (f'. {more}' if what.startswith('you have') else '') if l == 'never' else ''
def not_shown(cmd, why, instead=''):
    """A refused command is never shown, that would be a hint how to do it."""
    print(f"  I don't do that: {why if why.startswith(('it ', 'you')) else 'it ' + why}." + (f'\n  {instead}' if instead and 'spctl' not in instead else '')); forget_all()
agent.refuse = not_shown
_judge = scope.judge
def judge(cmd, risks=(), cwd='.'):
    """The rules of scope.py, and before them what the person has forbidden."""
    import teach
    l = _judge(cmd, risks, cwd); w = teach.forbidden(cmd, cwd, l[0] == 'look'); return ('never', f'you have forbidden {w}', f'To allow it again: bub allow {w}') if w else l
scope.judge = judge

def last_touch(cmd, req, al):
    """The same last corrections for every idea: a shortcut becomes what it really runs, deleting means the Trash."""
    w = cmd.split()[0] if cmd.split() else ''
    if w in al and al[w].split()[:1] != [w] and len(cmd.split()) > 1 and shutil.which(w): return to_trash('command ' + cmd, req)  # "gs" with options is the program gs, not the person's shortcut of the same name
    return to_trash(learn.expand(cmd, al)[0], req)
def certain(cmd, req):
    """Why this command certainly cannot work here, or ''."""
    return faulty(cmd, req) or next((f'{p} is not installed on this Mac' for p in writer.programs(cmd) if p not in writer.BUILTIN and not shutil.which(p) and p not in learn.SHELL and not re.search(rf'\b{re.escape(p)}=|\bfor {re.escape(p)}\b', cmd)), '')
def one(req, cmd, **more):
    """A plan of one command, ready for the rules about risk."""
    s = dict(step=req, cmds=[cmd], source='guide', entry='', sim=0, info=[], note='', risks=risks(cmd), how='170'); odd = settings.invented(cmd)
    if odd: s['source'] = 'guess'; s['info'].append(f'I do not know a Mac setting called "{odd}", so this may do nothing')
    return dict(s, **more)

def plan_today(req, log=None):
    try: g = gitsteps.plan(req, locate)
    except Exception: g = None
    if not g and decompose.ABOUT.search(req) and len(decompose.MORE.findall(req)) > 0 and not is_question(req):  # any other wording: the model breaks it down, the same rules write and check the commands
        doing('breaking it down into steps...')
        try: plain_words = decompose.sentence(req, chat)[0]; g = gitsteps.plan(forgotten(req, plain_words), locate) if plain_words else None
        except Exception: g = None
    if g and g.get('question'): return [dict(step=req, cmds=[], question=g['question'], source='guess', entry='', sim=0, info=[], note='', risks=[], how='ask')]
    if g and g.get('bad'): return [dict(step=req, cmds=[], bad=g['bad'], source='guide', entry='', sim=0, info=[], note='', risks=[], how='git')]
    if g:  # clear git steps need no model: one after the other, and the first one that fails stops the rest
        go = ['cd ' + agent.path(g['at'])] if os.path.realpath(g['at']) != os.path.realpath('.') else []; cmds = go + g['cmds']
        return [dict(step=req, cmds=cmds, source='guide', entry='', sim=1, info=[g['note']] if g.get('note') else [], note='', risks=sorted({r for c in cmds for r in risks(c)}), how='git')]
    v = versions.find(req)
    if v and v.get('install'):
        got = versions.install(*v['install']); name = ' '.join(v['install'])
        return [dict(step=req, cmds=got or [], bad=f'I could not find {name} to download, or there is no internet', source='guide', entry='', sim=1, info=[], note='downloads it from the internet', risks=[], how='count')]
    if v and v.get('cmd'): return [dict(step=req, cmds=[v['cmd']], source='guide', entry='', sim=1, info=[], note=v['note'], risks=[], how='versions')]
    p = agent.ports(req)
    if p: return [dict(step=req, cmds=[p], source='guide', entry='', sim=1, info=[], note='your own programs only; ports used by macOS itself need sudo to see', risks=[], how='ports')]
    n = agent.count(req, where)
    if n and not n[0]: return [dict(step=req, cmds=[], bad=f'there is no folder called {n[1]} in your home folder or iCloud Drive', source='guess', entry='', sim=0, info=[], note='', risks=[], how='count')]
    if n:
        cmds = inside([n[0]], names.short(n[1])) if n[1] and os.path.realpath(n[1]) != os.path.realpath('.') else [n[0]]
        return [dict(step=req, cmds=cmds, source='guide', entry='', sim=1, info=[], note='', risks=[], how='count')]
    big = agent.whole(req)
    if big: return [dict(step=req, cmds=[big], source='guide', entry='', sim=1, info=[], note='', risks=[], how='whole')]
    entries = load(); vec = vectors(entries); q = None if agent.WHOLE.search(req) and re.search(r'(?i)\bfiles?\b|\bfolders?\b', req) else quick(req, entries, vec)
    if q: return [q]
    items = install.wanted(req)
    out = None if items else write(req, entries, vec)
    if out and (out['cmds'] or out.get('question')): return [out]
    doing('going through it step by step...'); old = plan_guide(req, log)
    for s in old:
        s['source'] = 'guess'; s['how'] = 'old'
        c = [aws.fix(x, req) for x in s['cmds']]; no = next((w for x in c if (w := learn.broken(x) or aws.old_dates(x, req) or (wants_to_see(req) and silent(x) and 'it would show nothing'))), '')  # the same checks as above
        s['cmds'] = [] if no else c
        if no: s['bad'] = no; s['info'] = []
    return old

def plan_quiet(req, log=None):
    """Today's proven way, with what the person taught in view, and every idea it had for the screen."""
    import teach, screen, check6
    names_, tool = teach.fits(req); told = [f'{a} = {b}' for a, b in names_]; TOLD[:] = told; TRIES.clear(); t0 = time.time()
    try: S = plan_today(req + (f' with {tool}' if tool else ''), log)
    finally: TOLD.clear(); screen.think()
    if told: screen.think('look', told)
    n = len(TRIES); k = len({' '.join(a.split()) for _, a in TRIES})
    if n: screen.think('write', f"{n} {'try' if n == 1 else 'tries'}" + ('' if n < 2 else ', always the same command' if k == 1 else f', {k} different ideas'))
    if len(S) != 1 or len(S[0]['cmds']) != 1: return S
    s = S[0]; cmd = s['cmds'][0]; al = learn.aliases(); I = screen.ideas(cmd, [(req, '', a) for _, a in TRIES], lambda c: last_touch(writer.tidy(c, req), req, al), lambda c: certain(c, req), check6.missing) if n else [(cmd, 'my last idea, and every option in it exists')]
    if (w := never(cmd)).startswith('you have forbidden') and (ok := next((z for z in I[1:] if not never(z[0]) and not z[1].startswith('dropped')), None)): print(f"  {D}My first idea used something {w.split('. ')[0]}, so I take another one.{X}"); s = one(req, ok[0]); I = [ok, *(z for z in I[1:] if z != ok)]
    return [dict(s, ideas=[z for k, z in enumerate(I) if not k or not never(z[0])], tries=[(p, a) for p, a in TRIES])]
TOLD, TRIES = [], []

def show_ideas(steps, req, out, menu=False, chosen=None):
    """Bub's ideas on the screen; the person takes one, changes one or asks for more."""
    import brain, screen
    s = steps[0]; al = learn.aliases(); I = [tuple(z) for z in s['ideas']]
    if w := never(I[0][0]): not_shown('', w); return 12
    fix = lambda c: last_touch(writer.tidy(c, req), req, al)
    def more():
        T = s.get('tries') or []
        if not T: ctx = writer.context(req); T = [(writer.prompt(ctx, req), '')]
        screen.think('more'); got = []
        try:
            if engine.current()[0] != 'own':  # further ideas come from the model that was chosen, one question for all of them
                a = engine.chat(writer.SYS, T[-1][0] + '\n(Give three other, really different commands that do the same, one per line, nothing else. Not this one: ' + I[0][0] + ')', n=400); got += [writer.clean(re.sub(r'^\s*(?:\d+[.)]|[-*])\s+', '', l)) for l in a.split('\n') if l.strip()][:4]
            else: brain_up()
            for k in range(3 if engine.current()[0] == 'own' else 0): got.append(writer.clean(brain.call(T[-1][0], 1, brain.COMMAND, 200, warm=.6 + .3 * k, seed=11 + k)))
        finally: screen.think()
        screen.think('more', f'{len(got)} more tries'); out = []
        for c in got:
            c = fix(c) if c and not c.startswith('ASK') else ''
            if c and not certain(c, req) and not never(c) and c not in [x for x, _ in out]: out.append((c, 'another idea'))
        return out
    def step(c, first=I[0][0]):
        z = one(req, c)
        return dict(z, info=s['info'] + [i for i in z['info'] if i not in s['info']], note=s['note']) if c == first else z  # what was found out about the first idea stays on the screen
    return screen.run(req, I, step, out, lambda c, e: repair(req, c, e), more, menu, lambda c: certain(c, req), never, not_shown)

def faulty(cmd, req):
    """The certain mistakes of static(), but a request with several steps may have a long command."""
    if '\n' in cmd: return 'it has several lines'
    short = ' '.join(z for z in cmd.split() if z not in req.split())  # what the person wrote is never a placeholder
    if SLOT.search(short) or re.search(r'(?i)your[ _-]?name|/path/to', short): return 'it contains a placeholder instead of a real value'
    if re.search(r'(^|[;&|]\s*|xargs |exec )(sudo )?rm\b', cmd) and re.search(r'[;|]|-exec', cmd): return 'it deletes files as part of a longer command'
    if re.search(r'\b(numfmt|tac|sysdiagnose)\b|find .*-printf', cmd): return 'that tool or option does not exist on macOS'
    p = subprocess.run(['/bin/zsh', '-fnc', cmd], capture_output=True, text=True, timeout=10); return p.stderr.strip()[:200] if p.returncode else ''

def to_trash(cmd, req):
    """Deleting means the Trash, unless the person wants it gone for good. The same three rules as before, for every step of the command."""
    if re.search(r'(?i)permanent|for good|forever|skip\w* the trash', req) or '.Trash' in cmd: return cmd
    name = r"""(?:'[^']*'|"[^"]*"|\\.|[^\s;|&\\'"])+"""
    cmd = re.sub(rf"(^|&& )rm(?: -\w+)* ({name}(?: {name})*)(?= &&|\s*$)", lambda m: f'{m[1]}mv -n {m[2]} ~/.Trash/', cmd)
    cmd = re.sub(r'-exec rm(?: -\w+)* \{\} (?:\\;|\+)', lambda m: r'-exec mv -n {} ~/.Trash/ \;', cmd)
    return re.sub(r'(^|&& )(find [^&|;]*?) -delete(?= &&|\s*$)', lambda m: m[1] + m[2] + r' -exec mv -n {} ~/.Trash/ \;', cmd)

def plan_guide(req, log=None):
    """How to show sizes ("in MB") is set aside first, then applied to the finished commands."""
    m = UNIT.search(req)
    if not m: return plan_steps(req, log)
    out = plan_steps(re.sub(r'\s+', ' ', req[:m.start()] + req[m.end():]).strip(), log); done = False
    for s in out:
        for n, c in enumerate(s['cmds']):
            w = re.fullmatch(rf"(\(cd {PATH1} && )(.*)\)", c)
            new = in_unit(w[2] if w else c, m[1])
            if new: s['cmds'][n] = w[1] + new + ')' if w else new; done = True
    if not done and out: out[-1]['source'] = 'guess'; out[-1]['info'].append(f'does not show sizes in {m[1]}')
    return out

def plan_steps(req, log=None):
    global HERE_DIR
    HERE_DIR = '.'
    entries = load(); vec = vectors(entries)
    try: steps = chat(SPLIT, f'Request: {req}\nSteps:', dict(type='array', items=dict(type='string'), minItems=1, maxItems=12))
    except ValueError: steps = [req]  # the list was cut off: treat it as one step
    if len(steps) == 1: steps = [req]
    out = []
    for s in steps:
        if log: log(s)
        items = install.wanted(s)
        if items:
            for p in install.find(items, chat):
                if p['name']: out.append(dict(step=f"install {p['want']}", cmds=[] if p['have'] else [p['cmd']], done=bool(p['have']), source='guide' if p['sure'] else 'guess', entry='install', sim=1, note='', risks=[],
                    info=[f"already installed: {p['have']}"] if p['have'] else [f"{p['full']}: {p['desc']}"] + p['warn']))
                else: out.append(dict(step=f"install {p['want']}", cmds=[], source='guess', entry='', sim=0, info=[], note='', risks=[]))
            continue
        went = {c[3:].strip() for x in out for c in x['cmds'] if c.startswith('cd ')}
        out.append(resolve(s, req, entries, vec, not out, went))
        for c in out[-1]['cmds']:
            if c.startswith('cd ') and '&&' not in c: HERE_DIR = os.path.join(HERE_DIR, unquote(c[3:]))
    return sensible(tidy(out))

def sensible(out):
    """Reading a folder means listing it, and nothing is ever moved into itself."""
    here = '.'
    for s in out:
        keep = []
        for c in s['cmds']:
            m = re.fullmatch(r"(?:cat|less|open -t|stat -x|file) (?:-- )?(\S+|'[^']*')", c)
            if m and not c.startswith(('stat', 'file')):
                name = m[1].strip("'"); at = os.path.join(here, os.path.expanduser(name))
                std = MACDIRS.get(name.lower())
                if not os.path.isdir(at) and std: at = os.path.expanduser(std)
                if os.path.isdir(at): c = 'ls ' + (std or m[1])
            m = re.fullmatch(r"mv -n (\S+|'[^']*') (\S+|'[^']*')/?", c)
            if m and m[1].rstrip('/') == m[2].rstrip('/'): continue
            keep.append(c)
            m = re.fullmatch(f'cd ({PATH1})', c)
            if m: here = os.path.join(here, unquote(m[1]))
        s['cmds'] = keep
    return [s for i, s in enumerate(out) if s['cmds'] or s.get('done') or len(out) == 1 or s['source'] == 'guess' and not s['entry']]

def tidy(out):
    """Order and sanity rules that should not depend on the model."""
    is_ = lambda s, rx: bool(s['cmds']) and bool(re.match(rx, s['cmds'][0]))
    for i in range(1, len(out)):
        if is_(out[i], r'git stash push|git reset --hard') and is_(out[i-1], r'git switch (?!-c)'): out[i-1], out[i] = out[i], out[i-1]
    # a new branch must exist before the edits and commits meant for it, unless the plan already committed on purpose elsewhere
    for i, s in enumerate(out):
        if is_(s, r'git switch -c '):
            j = i
            while j and not is_(out[j-1], r'(cd|git (switch|stash|init|reset|pull|fetch|merge|clone))\b'): j -= 1
            if j < i: out.insert(j, out.pop(i))
            break
    here = '.'
    for s in out:  # check branch names against the real repository
        for n, c in enumerate(s['cmds']):
            m = re.fullmatch(f'cd ({PATH1})', c)
            if m: here = os.path.join(here, unquote(m[1]))
            m = re.fullmatch(r'git switch (-c )?(\S+)', c)
            if m and os.path.isdir(here):
                try: has = subprocess.run(['git', '-C', here, 'branch', '-a', '--format=%(refname:short)'], capture_output=True, text=True, timeout=5)
                except (OSError, subprocess.TimeoutExpired): continue
                if has.returncode: continue
                names = {x.removeprefix('origin/') for x in has.stdout.split()}
                made = any(f'git switch -c {m[2]}' in x['cmds'] for x in out if x is not s)
                if m[1] and m[2] in names: s['cmds'][n] = f'git switch {m[2]}'; s['info'].append(f'{m[2]} already exists, so this switches to it')
                elif not m[1] and m[2] not in names and not made: s['source'] = 'guess'; s['info'].append(f'there is no branch called {m[2]}')
    out = [s for i, s in enumerate(out) if not i or not s['cmds'] or s['cmds'] != out[i-1]['cmds']]
    seen = set()
    for s in out:
        for c in s['cmds']:
            m = re.match(r'git switch (?:-c )?(\S+)', c)
            if m: seen.add(m[1])
            m = re.match(r'git push -u origin (?!HEAD)(\S+)$', c)
            if m and 'current' in s['step']: s['cmds'] = ['git push -u origin HEAD']; continue
            if m and seen and m[1] not in seen: s['source'] = 'guess'; s['info'].append(f'nothing in this plan switches to {m[1]}')
    return out

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.last.json')
C = '\033[36m'
R, G, Y, D, B, X = '\033[31m', '\033[32m', '\033[33m', '\033[2m', '\033[1m', '\033[0m'

def show_install(found, out):
    todo = []
    for p in found:
        if not p['name']:
            print(f"{Y}Homebrew has nothing I can match to \"{p['want']}\".{X}" + (f" Close names: {', '.join(p['others'])}" if p['others'] else '')); continue
        if p['have']: print(f"{G}\u25cf {p['full']} is already installed{X}  {D}{p['have']}{X}"); continue
        print((f'{G}\u25cf found' if p['sure'] else f'{Y}\u25cf best match, please check') + f"{X}  {B}{p['full']}{X} {p['version']}  {D}{'app' if p['kind'] == 'cask' else 'command line tool'}{X}\n  {p['desc']}\n  {D}{p['home']}{X}")
        for o in p['others']: print(f"  {Y}There is also: {o}{X}")
        for w in p['warn']: print(f'  {Y}Note: {w}{X}')
        print(f"  {B}{p['cmd']}{X}"); todo.append(p)
    if not todo: return 12
    open(out, 'w').write(''.join(f"{p['cmd']}\t{p['check']}\n" for p in todo))
    return 11

def show(steps, looks=()):
    multi = sum(len(s['cmds']) for s in steps) > 1; n = 0
    for s in steps:
        mark = f'{Y}\u25cf please check{X}' if s.get('how') == '170' and s['source'] == 'guide' else f'{G}\u25cf looks right{X}' if s['source'] == 'guide' else f'{Y}\u25cf guess, please check{X}'
        if multi: print(f"{mark}  {D}{s['step']}{X}")
        else: print(mark)
        for c in s['cmds']:
            n += 1
            if multi: print(f'  {n}. {B}{c}{X}')
            for l in (looks[n-1][0] if len(looks) >= n else []): print(f'  {C}{l}{X}')
        for i in s['info']: print(f'  {Y}{i}{X}')
        if s['note']: print(f"  {D}{s['note']}{X}")

def repair(req, was, wrong):
    """One corrected command, given what went wrong. A command the error message itself suggests comes first."""
    for m in re.finditer(r"(?i)\b(?:run|try|use|execute|running|with)\b[^`'\"\n]{0,40}[`'\"]([^`'\"\n]{4,120})[`'\"]|\b(?:use|run|try):?\s*\n\s+((?:git|brew|npm|nvm|sdk|pip3?|docker) [^\n]{3,110})", wrong):
        tip = (m[1] or m[2]).strip(); w = tip.split()[0]
        if tip != was and '<' not in tip and not static(tip) and (shutil.which(w) or w in ('nvm', 'sdk')) and scope.judge(tip, risks(tip))[0] != 'never':
            return [dict(step=req, cmds=[tip], source='guide', entry='', sim=0, info=['this is what the error message suggests'], note='', risks=risks(tip), how='tip')]
    ctx = writer.context(req); tool = next((p for p in writer.programs(was) if learn.known(p) and p not in ('cd', 'echo')), None)
    if tool: ctx += '\n' + learn.lesson(tool, req, learn.subcommand(was, tool))  # what the tool itself says, before trying again
    cmd = writer.ask(ctx, f'{req}\n(Do not answer: {was[:250]}\nbecause it failed with: {wrong[:250]})')
    if not cmd.startswith('ASK'):
        cmd = agent.widen(safe_out(real_paths(writer.tidy(cmd, req), req)), req)
        if cmd != was and not writer.problem(cmd, req, static) and not (is_question(req) and CHANGES.search(re.sub(r"'[^']*'", '', cmd))):
            return [dict(step=req, cmds=[cmd], source='guess', entry='', sim=0, info=[], note='', risks=risks(cmd), how='repair')]

def main():
    mode, out, text = sys.argv[1], sys.argv[2], ' '.join(sys.argv[3:]).strip()
    try:
        if mode == 'learn':
            import teach; head, cmd = text.split('\n', 1); cmd = ' && '.join(c.strip() for c in cmd.split('\n') if c.strip()); may(head, cmd)
            if w := never(cmd): not_shown('', w); return 12
            teach.keep(head, cmd)
            print(f'  {G}\u2713{X} {teach.said(head, cmd)}'); return 0
        if mode == 'diagnose':  # text is the install command, out is the log
            say, cmd = install.diagnose(open(out).read(), text)
            print(f'{Y}{say}{X}'); open(out, 'w').write(cmd or ''); return 0 if cmd else 1
        if mode == 'done':  # out holds the commands that worked, text is the folder they started in
            ok, bad = agent.after([c for c in open(out).read().split('\n') if c], text)
            for x in bad: print(f'{Y}\u25cf Check this: {x}{X}')
            if ok and not bad: print(f"{G}\u25cf Done.{X} {D}{'; '.join(ok[:3])}{'...' if len(ok) > 3 else ''}{X}")
            elif not bad: print(f'{G}\u25cf Done.{X}')
            return 0
        if mode == 'plan' and (m := re.match(r"(?i)(?:(forbid|allow)\s+(.+?)|(?:this |the |my )?(?:(?:app|tool|folder|file|program)\s+)?(.+?)\s+is\s+(forbidden|allowed)(?:\s+again)?(?:[\s,.!]+(?:do ?n[o']?t|never)\s+use(?:\s+it)?)?)[\s.!]*$", text)):  # bub forbid X, bub X is forbidden, bub allow X
            import teach; on = (m[1] or m[4]).lower() in ('forbid', 'forbidden'); x = re.sub(r'(?i)(?<=\w)\s+(?:app|tool|folder|file|program)$', '', re.sub(r'(?i)^(?:(?:this|the|my)\s+)?(?:(?:app|tool|folder|file|program)\s+)', '', teach.bare(m[2] or m[3]))); L = teach.stops()
            if not on:
                hit = [z for z in L if teach.KEY(z) == teach.KEY(x) or os.path.expanduser(z) == os.path.abspath(os.path.expanduser(x)) or os.path.basename(z).casefold() == x.casefold()]
                for z in hit: teach.keep(z, '')
                print(f"  {G}\u2713{X} Allowed again: {', '.join(hit)}" if hit else f'  {Y}{x} was not forbidden.{X}' + (f"  Forbidden now: {', '.join(L)}" if L else '')); return 12
            P = teach.places(x)
            if len(P) > 1:
                a = agent.choose(f'There are several called {x}. Which one is forbidden?', [names.short(p) for p in P] + [f'everything called {x}'])
                if not a: print('  Nothing was changed.'); return 12
                x = x if a.startswith('everything') else a
            elif P: x = names.short(P[0])
            teach.keep(x, teach.STOP); print(f"  {G}\u2713{X} Forbidden: {x}. I never use it from now on{', nor anything in it' if '/' in x and os.path.isdir(os.path.expanduser(x)) else ''}.\n  {D}To allow it again: bub allow {x}     To see all: mine{X}"); return 12
        if mode == 'plan' and (m := re.match(r'(?i)(learn|forget|mine|better)\b\s*(.*)$', text, re.S)):  # Bub's own commands, always written this way
            import teach; w, rest = m[1].lower(), m[2].strip()
            if w == 'learn':
                P = teach.split(rest)
                if not P: print(f'{Y}\u25cf Tell me both parts, like this:{X}\n  bub learn show my disk use df -h\n  bub learn music server use the running process tunesd\n  bub learn list files use eza'); return 12
                if len(P) > 1:
                    a = agent.choose('Where does your command begin?', [f'{x}  =>  {y}' for x, y in P[:4]]); P = [p for p in P if a == f'{p[0]}  =>  {p[1]}']
                    if not P: print('  Nothing learned.'); return 12
                a, b = P[0]; may(a, b)
                if teach.kind(b) != 'name' and (w_ := never(b)): not_shown('', w_); return 12
                old = next((y for x, y in teach.rows() if teach.KEY(x) == teach.KEY(a)), ''); teach.keep(a, b); print(f'  {G}\u2713{X} {teach.said(a, b)}')
                if old and old != b: print(f'  {D}Before: {old}{X}')
                print(f'  {D}Wrong? bub forget {a}     To see all: mine{X}'); return 12
            if w == 'forget' and any(teach.KEY(x) == teach.KEY(rest) for x, _ in teach.rows()): teach.keep(rest, ''); print(f'  {G}\u2713{X} Forgotten: {rest}'); return 12
            if w == 'mine' and not rest:
                R_ = teach.rows(); print('\n'.join(f'  {x}  {D}=>{X}  {y}' for x, y in R_) or '  You have not taught me anything yet. Like this:  bub learn show my disk use df -h'); return 12
            if w == 'better' and not rest: mode = 'better'
        ensure_server()
        if mode == 'warm': vectors(load()); learn.knowledge.vectors(embed); return 0  # reads the guide once, so the first question is quick
        if mode == 'better':  # the ideas of the last request once more
            import screen; l = screen.last()
            if not l: print(f'  {Y}There is no last request yet.{X}'); return 12
            may(l['q'])
            if os.path.isdir(l['at']) and os.path.realpath(l['at']) != os.path.realpath('.'): print(f"  {D}You asked this in {names.short(l['at'])}, now you are in {names.short(os.getcwd())}.{X}")
            print(f"  {D}{l['q']}{X}"); I = l['ideas']; k = l['chosen']; I = [I[k]] + [z for j, z in enumerate(I) if j != k]
            if len(I) < 2: print(f"  {B}1  {I[0][0]}{X}")
            json.dump(dict(req=l['q'], cmds=[[I[0][0]]]), open(STATE, 'w')); return show_ideas([one(l['q'], I[0][0], ideas=I)], l['q'], out, True)
        if mode == 'failed':  # out holds the error text, text is the command
            import screen, teach; l = screen.last()
            if l and teach.own(l['q']) == text: teach.keep(l['q'], ''); print(f'{D}I do not keep this one as your answer, because it did not work.{X}')
            err = open(out, errors='replace').read().strip()[-600:]; req = json.load(open(STATE))['req']
            if 'Operation not permitted' in err: print(f'{Y}\u25cf macOS protects this place, and sudo would not help.{X} If you trust this, allow your terminal in System Settings > Privacy & Security > Full Disk Access.'); return 12
            if re.search('Permission denied|must be root|requires root|superuser', err) and 'sudo' not in text and '&&' not in text and '|' not in text:
                print(f'{Y}\u25cf This needs administrator rights.{X}'); cmd = 'sudo ' + text
                return agent.finish([dict(step=req, cmds=[cmd], source='guide', info=[], note='', risks=risks(cmd))], req, out, show)
            todo = [c for z in json.load(open(STATE)).get('cmds', []) for c in z]; known = gitsteps.trouble(text, err, todo[todo.index(text) + 1:] if text in todo else ())
            if known and not known[0]: print(f'{Y}\u25cf {known[1][0].upper() + known[1][1:]}{X}'); return 12
            if known: return agent.finish([dict(step=req, cmds=known[0], source='guide', entry='', sim=1, info=[known[1]], note='', risks=sorted({r for c in known[0] for r in risks(c)}), how='git')], req, out, show)
            may(req); print(f'{D}Looking for a fix...{X}'); steps = repair(req, text, err)
            if not steps: print(f"{R}\u25cf I couldn't fix this one.{X} Try telling me what is different, with: fix ..."); return 1
            return agent.finish(steps, req, out, show)
        if mode == 'plan' and agent.INDEX.search(text):
            import index
            d = index.last()
            if d: print(f"{D}Last updated {index.ago(d['made'])}: {d['folders']:,} folders, {d['files']:,} files, {d['tools']:,} commands, {d['apps']:,} apps. Names only, and only on this Mac.{X}")
            if not re.search(r'(?i)\b(when|status|how old|last)\b', text): index.background(); print(f"{G}\u25cf Updating my index in the background.{X} {D}It stops by itself when done" + (f", about {max(1, round(d['seconds']))} seconds" if d else '') + f".{X}")
            return 12
        want = engine.parse(text) if mode == 'plan' else None
        if want: ensure_server(); return agent.model(want)
        engine.TELL = mode in ('plan', 'fix', 'failed')  # says so at the moment another model is really asked, not before
        if mode == 'plan':
            no = agent.not_mine(text)
            if no: print(f'{Y}\u25cf {no}{X}'); return 12
            no = agent.banned(text)
            if no: agent.refuse(text, *no); return 12
        items = install.wanted(text) if mode == 'plan' else None
        if items: may(text); return show_install(install.find(items, chat), out)
        asked = 0
        if mode == 'fix':
            last = json.load(open(STATE)); req = last['req']
            steps = plan(f'{req}. {text}')
            if [s['cmds'] for s in steps] == last['cmds'] or len(steps) != len(last['cmds']) == 1:
                steps = repair(req, ' && '.join(c for s in last['cmds'] for c in s), text) or [dict(step=req, cmds=[], source='guess', info=[], note='', risks=[])]
        else:
            req = text; import teach; own = teach.own(req)
            if own: may(req, own); print(f'  {G}\u2713{X} you taught me this one'); steps = [one(req, own, ideas=[(own, 'yours')])]
            else:
                may(req); v = agent.vague(req)
                if v:
                    a = agent.choose(*v); asked += 1
                    if not a: return 12
                    req = a if a in v[1] or len(a.split()) > 2 else f'{req}: {a}'
                v = versions.find(req)
                if v and v.get('ask'):
                    a = agent.choose(v['ask'], v['options']); asked += 1
                    if not a: return 12
                    req = a if a in v['options'] else v['options'][0] if 'install' in a.lower() and v['options'][0].startswith('install') else f'{req} {a}'
                to = going(req)
                if to:
                    verb, got, name = to
                    if not got: print(f'{Y}\u25cf I found no folder like "{name}"{X} in your home folder or iCloud Drive.\n  {D}If it is new, say: bub update your index{X}'); return 12
                    p = got[0] if len(got) == 1 else agent.pick_folder(*to)
                    if not p: return 12
                    steps = [dict(step=req, cmds=[f'{verb} {agent.path(p)}'], source='guide', info=[], note='', risks=[])]; json.dump(dict(req=req, cmds=[s['cmds'] for s in steps]), open(STATE, 'w'))
                    return agent.finish(steps, req, out, show)
                two = agent.same_name(req, where, MACDIRS)
                if two:
                    a = agent.choose(f'You have {len(two)} folders called {os.path.basename(two[0])}. Which one?', [names.short(p) for p in two]); asked += 1
                    p = os.path.expanduser(a or '')
                    if p not in two: return 12
                    names.PICKED[names.norm(os.path.basename(p))] = p
                steps = plan(req)
            before = set()  # Bub asks until it is clear; only the same question twice ends it
            while steps and steps[0].get('question'):
                q = steps[0]['question']
                if q in before: print(f"{Y}\u25cf I still can't tell what you mean:{X} {q}\n  {D}Ask again with the exact file or folder and what to do with it.{X}"); return 12
                before.add(q)
                a = agent.choose(q, agent.answers(req, q, writer.context(req), chat)); asked += 1
                if not a: return 12
                req = a if len(a.split()) > 3 else f'{req} ({a})'; steps = plan(req)
        json.dump(dict(req=req, cmds=[s['cmds'] for s in steps]), open(STATE, 'w'))
        empty = [s for s in steps if not s['cmds'] and not s.get('done')]
        if empty: print(f"{R}\u25cf I can't do this one yet:{X} {'; '.join(s['step'] for s in empty)}\n  {D}{('' if empty[0].get('how') in ('count', 'git') else 'What I tried was wrong: ') + empty[0]['bad'] + '. ' if empty[0].get('bad') else ''}{'' if empty[0].get('how') == 'git' else 'Try naming the exact file or folder, or ask for one thing at a time.'}{X}"); return 1
        if len(steps) == 1 and steps[0].get('ideas'): return show_ideas(steps, req, out)
        return agent.finish(steps, req, out, show, lambda c, e: repair(req, c, e))
    except KeyboardInterrupt: return 130
    except Exception as e:
        import refuse
        if isinstance(e, refuse.Refused): print(f'  {refuse.SAY}'); forget_all(); return 12
        print(f'{R}Helper problem:{X} {e}'); return 1

def forget_all():
    """After a no there is nothing left to come back to with better, fix or learn."""
    import screen
    for p in (STATE, screen.LAST):
        try: os.remove(p)
        except OSError: pass

if __name__ == '__main__': sys.exit(main())
