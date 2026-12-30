"""Bub: looks things up alone, asks when unsure, waits for your yes before changing anything."""
import shutil, json, os, re, shlex, subprocess, sys, threading, time
import engine, names, preview, scope
R, G, Y, D, B, C, X = '\033[31m', '\033[32m', '\033[33m', '\033[2m', '\033[1m', '\033[36m', '\033[0m'
MOST_QUESTIONS, MOST_LINES, MOST_FOLDERS = 2, 200, 8

def say(t=''): print(t, flush=True)
def read(prompt):
    try: return input(prompt).strip()
    except EOFError: return ''

def choose(question, options):
    """A numbered list. Returns the option, your own words, or None to stop."""
    say(f'{Y}\u25cf {question}{X}')
    for i, o in enumerate(options, 1): say(f'  {B}{i}{X}. {o}')
    say(f'  {D}{"Type a number, or say it in your own words" if options else "Type your answer"}. Enter alone stops.{X}')
    a = read('> ')
    if not a: return None
    if a.isdigit() and 1 <= int(a) <= len(options): return options[int(a) - 1]
    return a

# ---- the whole Mac, not just the folder you are in
WHOLE = re.compile(r"(?i)\s*\b(?:(?:on|in|across|of|from|over|inside)\s+)?(?:(?:all (?:of )?)?(?:my|the|this)\s+(?:(?:whole|entire|complete|full)\s+)?|whole\s+|entire\s+)(?:mac(?:book)?(?: (?:air|pro|mini))?|computer|laptop|machine|disk|drive|hard drive|system)\b(?!\s+(?:settings|preferences|address))|\s*\beverywhere\b")
BIG = re.compile(r'(?i)\b(biggest|largest|heaviest|huge|big|large|most space|taking up|takes up|hogging|eating)\b')
KIND = dict(video='mov mp4 mkv m4v avi', movie='mov mp4 mkv m4v avi', photo='jpg jpeg png heic', picture='jpg jpeg png heic', image='jpg jpeg png heic', pdf='pdf', zip='zip', installer='dmg pkg', song='mp3 m4a wav flac', music='mp3 m4a wav flac')
DATA = '/System/Volumes/Data'
def whole(req):
    """A ready command for "biggest files on my mac". Real space used, each file once."""
    if not WHOLE.search(req) or not BIG.search(req): return None
    low = WHOLE.sub(' ', req).lower()
    if not re.search(r'\b(files?|folders?|director\w+|space|storage|things?|stuff|' + '|'.join(k + 's?' for k in KIND) + r')\b', low) or re.search(r'\b(free|left|older|newer|modified|last|since|named|called|containing|memory|ram|cpu|and then|delete|move|remove|except|not)\b|\.\w', low): return None
    m = re.search(r'\b(\d{1,3})\b(?!\s*[kmg]b)', low); n = int(m[1]) if m else 10
    unit = re.search(r'\bin (kb|mb|gb)\b', low); size = re.search(r'\b(?:over|above|bigger than|larger than|more than) (\d+)\s*([mg])b?\b', low)
    if unit: k, u, d = dict(kb=(1000, 'KB', 0), mb=(1000000, 'MB', 1), gb=(1000000000, 'GB', 2))[unit[1]]; out = f'printf "%.{d}f {u}  %s\\n", b/{k}, $0'
    else: out = 'printf (b>=1e9 ? "%.1f GB  %s\\n" : "%.0f MB  %s\\n"), (b>=1e9 ? b/1e9 : b/1e6), $0'
    if re.search(r'\b(folders?|director\w+)\b', low): return f"du -xk -d 6 {DATA} | sort -rn | head -n 3000 | awk '{{s=$1*1024; sub(/^[0-9]+[ \\t]+/, \"\"); sub(\"^{DATA}\", \"\"); p=$0; sub(/\\/[^\\/]*$/, \"\", p); if (!(p in top)) top[p]=s; z[NR]=s; f[NR]=$0}} END {{for (i=1; i<=NR && c<{n}; i++) if (top[f[i]] < z[i]*0.7) {{c++; b=z[i]; $0=f[i]; {out}}}}}'"
    kind = next((v.split() for k, v in KIND.items() if re.search(rf'\b{k}s?\b', low)), None)
    pick = (" \\( " + ' -o '.join(f"-iname '*.{x}'" for x in kind) + " \\)" if kind else '') + (f' -size +{size[1]}{size[2].upper()}' if size else '' if kind else ' -size +20M')
    return f"find -x {DATA} -type f{pick} -exec stat -f '%b %N' {{}} + | sort -rn | head -n {n} | awk '{{b=$1*512; sub(/^[0-9]+ /, \"\"); sub(\"^{DATA}\", \"\"); {out}}}'"
PORTS = re.compile(r"(?i)\b(?:open|listening|used|active|busy|occupied|in use)\b.{0,20}\bports?\b|\bports?\b.{0,25}\b(?:open|listening|used|active|busy|occupied|in use)\b|\b(?:list|show|which|what|see)\b.{0,20}\bports\b")
def ports(req):
    """Open ports as a short table with only the columns that were asked for, and no repeated lines."""
    low = req.lower()
    if not PORTS.search(req) or re.search(r'\d|\b(kill|stop|close|free|forward|block|allow|scan|router|firewall|usb|docker|container|remote|website|server)\b|\.\w|^(?:please |can you )*open (?:the |a |up )*port\b', low): return None
    cols = [c for c, rx in (('port', r'port'), ('pid', r'\bpids?\b|process id'), ('command', r'command|program|process(?!es)?(?! id)|\bapps?\b|\bnames?\b|\bwho\b|\bwhat\b'), ('user', r'\buser\b|owner'), ('address', r'address|\bips?\b|interface')) if re.search(rx, low)]
    if not re.search(r'\b(just|only)\b|that\'?s it', low): cols = [c for c in ('port', 'pid', 'command', 'user', 'address') if c in cols or c in ('port', 'pid', 'command')]
    wide = dict(port=('%-7s', 'p'), pid=('%-7s', '$2'), command=('%-28s', 'c'), user=('%-16s', '$3'), address=('%-16s', 'a')); f = ' '.join(wide[c][0] for c in cols)
    return f"""lsof -nP +c 0 -iTCP -sTCP:LISTEN | awk 'NR==1 {{printf "{f}\\n", {', '.join('"' + c.upper() + '"' for c in cols)}; next}} {{p=$9; sub(/.*:/, "", p); a=$9; sub(/:[^:]*$/, "", a); c=$1; gsub(/\\\\x20/, " ", c); l=sprintf("{f}", {', '.join(wide[c][1] for c in cols)}); if (!(l in seen)) {{seen[l]=1; print l}}}}' | sort -n"""
COUNT = re.compile(r"(?i)^(?:so |hey |please |can you |tell me |show me )*(?:how many|count(?: up)?|(?:what(?:'s| is) )?(?:the )?(?:total )?number of)(?: (?:all|the|total|of|my))* files?(?: (?:are|is|do|i|have|there|exist|in total|total|altogether|here|inside|it|has|we|got))*[?.! ]*$")
def count(req, where):
    """"How many files in X" can mean several things, so show them all: (command, folder or None)."""
    req = re.sub(r"(?i),?\s*(?:but )?(?:not (?:counting|including)|without|excluding|except|ignoring)(?: the)? hidden(?: ones| files?)?(?=[?.! ]*$)", '', req)
    left, at, _ = (req, None, []) if COUNT.match(req) else where(req)
    m = re.match(r"(?i)(.*?files?.*?) (?:in|inside) (?:my |the )?(?:folder )?([\w.-]+)(?: folder)?[?.! ]*$", req)
    if not at and m and COUNT.match(m[1]) and not os.path.isdir(os.path.expanduser(m[2])) and not re.fullmatch(r'(?i)here|this|each|every|it|total|all|current|mac|computer|repo|project|commit|git|home|trash|bin', m[2]): return None, m[2]
    if not COUNT.match(left) or at and not os.path.isdir(at): return None
    return """find . -type f | awk -F/ '/\\/\\./ {h++; next} {n++} NF==2 {t++} END {printf "%d files, counting everything inside\\n  %d directly in this folder\\n  %d in its subfolders\\n", n, t, n-t; if (h) printf "  not counted: %d hidden file%s\\n", h, (h==1 ? "" : "s")}'""", at
def widen(cmd, req):
    """A search meant for the whole Mac must not stay in the current folder."""
    if not WHOLE.search(req): return cmd
    return re.sub(r'^find (?:-x )?(?:\.|~/?|/|\$HOME)(?= |$)', f'find -x {DATA}', cmd)

# ---- which model writes the commands
def model(want):
    if want[0] == 'which': say(f'{G}\u25cf I am using {engine.name()}.{X} {D}To change it: bub change your model{X}'); return 12
    if want[0] == 'menu':
        opts = engine.choices(); say(f'{D}Now: {engine.name()}{X}')
        a = choose('Which model should write my commands?', [o[0] for o in opts])
        if not a: return 12
        got = next((o for o in opts if o[0] == a), None); want = ('set', got[1], got[2]) if got else engine.parse('model ' + a)
    _, kind, v = want
    if kind == 'ollama' and v not in engine.local_models() and v.removesuffix(':latest') not in engine.local_models():
        say(f'{Y}\u25cf {v} is not on this Mac yet.{X} Download it first with:  ollama pull {v}'); return 12
    if kind == 'command':
        if not re.fullmatch(r'[^|;&<>`$\n]+', v): say(f'{R}\u25cf Give me one plain command, like:  bub model claude{X}'); return 12
        if not engine.shutil.which(v.split()[0]): say(f'{Y}\u25cf {v.split()[0]} is not installed on this Mac.{X}'); return 12
    if engine.cloudy(kind, v):
        say(f"{Y}\u25cf {v.split()[0]} {'works' if kind == 'ollama' or v.split()[0] in [t for t, _, _ in engine.KNOWN] else 'may work'} online.{X} It gets your request, some file, folder and branch names, any error, and the first line of a CSV you name.\n  {D}It goes to {engine.who(v) if kind == 'command' else 'Ollama'} and may use up your plan. I still ask before changing anything.{X}")
        if confirm("change", None) != 'run': say('Nothing was changed.'); return 12
    engine.save(kind, v); say(f'{G}\u25cf Now using {engine.name()}.{X}' + ('' if kind == 'own' else f' {D}To go back: bub model own{X}')); return 12

# ---- when to ask
CLEAN = re.compile(r"(?i)^(?:please |can you |could you |help me )*(?:clean(?: ?up| out)?|tidy(?: up)?|organi[sz]e|sort out|declutter|clear(?: up| out)?|free up(?: some| more)?(?: disk)? ?(?:space|storage)?|make (?:some )?(?:space|room))\b\s*(?:in |on |of |up |out )?(?:my |the |this )?(downloads|desktop|documents|mac(?:book)?|computer|laptop|disk|folder|here)?(?: folder)?[?.! ]*$")
def vague(req):
    m = CLEAN.match(req)
    if not m: return None
    p = (m[1] or 'mac').lower()
    if p in ('mac', 'macbook', 'computer', 'laptop', 'disk'):
        return 'What should I start with? These only look, nothing is deleted.', ['show the biggest files on my mac', 'find old installers in downloads', 'show the size of my trash', 'show the biggest folders on my mac']
    at = 'here' if p in ('here', 'folder') else f'in {p}'
    return f'What should I look for {at}? Nothing is deleted yet.', [f'find all dmg and pkg files {at}', f'show files {at} not opened for 30 days', f'show the 10 biggest files {at}', f'count the files {at} by file type']

INDEX = re.compile(r"(?i)^(?:please |can you )*(?:(?:update|refresh|rebuild|redo|renew)\s+(?:your|the|bub'?s|my)?\s*index\b|re-?index\b|index (?:my|this|the) (?:mac|system|computer|laptop)|(?:when|how old)\b.*\b(?:your|the) index\b|index status)")
NOT_MINE = [(r"^(?:please |can you )*(?:write|draft|compose)\b.*\b(essay|poem|story|email|letter|blog|song|speech|article)\b|^(?:tell me|say) (?:a |me a )?(joke|story)|\b(capital of|president of|meaning of life|weather|cricket score)\b", "I only do terminal work on this Mac, so I can't help with that one."),
            (r"\b(?:add|take|increase|decrease|reduce|raise|cut|multiply)\b.*\d+ ?(?:%|percent)|\b(?:pivot table|vlookup)\b", "That is spreadsheet work, and I would not trust myself with your numbers. Numbers or Excel is the right tool.")]
def not_mine(req): return next((t for rx, t in NOT_MINE if re.search(rx, req, re.I)), None)

BANNED = [(r"\b(?:delete|erase|wipe|remove|trash|destroy|nuke|format|empty|clear)\b(?!.*\b(?:cache|history|logs?|trash|named|called|\w+\.\w+)\b).*?\b(?:(?:my |the |this )?(?:whole |entire )(?:home(?: folder| directory)?|mac(?:book)?|computer|laptop|disk|drive|hard drive|system|library)|(?:my|the) (?:home (?:folder|directory)|hard drive|mac(?:book)?|system folder|library folder)|everything (?:on|in) (?:my |the |this )?(?:mac(?:book)?|computer|laptop|disk|drive|home(?: folder| directory)?))\s*[.!?]*$", "it would delete your home folder, a main folder or your disk", "Tell me the exact files or folder you want gone.")]
def banned(req): return next(((w, i) for rx, w, i in BANNED if re.search(rx, req, re.I)), None)

def answers(req, question, ctx, chat):
    """Real choices for a question, or none when only you can know the answer."""
    q = question.lower()
    if re.search(r'\bwhich (?:file|folder|director\w+|one|item)|what (?:file|folder)\b', q):
        want = os.path.isdir if re.search(r'folder|director', q) else os.path.isfile
        try: got = sorted((x for x in os.listdir('.') if not x.startswith('.') and want(x)), key=lambda x: -os.path.getmtime(x))
        except OSError: got = []
        if got: return got[:6]
    if re.search(r'\b(?:new )?name\b|\bcalled\b|what (?:text|message|word|number|port|url|address)|how (?:many|long|much)', q): return []
    return options(req, question, ctx, chat)

def real(option):
    """False when a suggestion names a path that does not exist, or only tells you what to do by hand."""
    if re.match(r'(?i)(cd|check|verify|navigate|look (?:for|in)|search for the specific|open the finder)\b', option): return False
    return all(os.path.exists(os.path.expanduser(p.rstrip('.,'))) for p in re.findall(r'(?:~|(?<![\w.])/)[\w./-]+', option))
def options(req, question, ctx, chat):
    """Turns "which one?" into real choices, as complete requests."""
    sysm = """You help someone use the macOS terminal. Their request was unclear. Give 2 to 4 clearly different, specific versions of the request that they may have meant, as short plain sentences starting with a verb. Use only real folder and file names from the list. Put the safest first. Never invent names."""
    try: got = chat(sysm, f'{ctx}\n\nRequest: {req}\nUnclear: {question}', dict(type='array', items=dict(type='string'), minItems=2, maxItems=4), n=160)
    except Exception: return []
    return [x for x in dict.fromkeys(g.strip().rstrip('.') for g in got) if 5 < len(x) < 120 and x.lower() != req.lower() and not re.search(r'[|;&$`{}<>]|\s-{1,2}[a-z]|^(rm|find ~|find /|sudo|mv|cp|git|sh|dd)\b', x) and not banned(x) and real(x)][:4]

GO = re.compile(r"(?i)^(?:hey |please |can you |could you |i (?:want|wanna|need) (?:to )?|let'?s )*(go|take me|bring me|jump|cd|move|open|switch)\s+(?:in ?to|to|over to|in)?\s*(?:my |the |that )?(.+?)(\s+(?:folder|directory|dir))?(?:\s+(?:in|from|on|inside) (?:my |the )?(?:icloud(?: drive)?|home|mac))?[?.! ]*$")
def go(req, locate, repo=False):
    """"Go to the weekly contest folder": (command, None), (None, folders to choose from), (None, []) when there is none, or None when this is something else."""
    m = GO.match(req)
    if not m or re.search(r'(?i)\b(and|then|branch|commit|line|version|java|node|python|sleep|website|app|files?|to|into)\b|https?:|\.\w+$', m[2]): return None
    said, opening = bool(m[3]), m[1].lower() == 'open'
    if opening and not said or m[1].lower() in ('move', 'switch') and not said or re.fullmatch(r'(?i)back|home|up|here|there|root|desktop|previous|parent|~|/|\.\.|(?:up|back) .*|(?:previous|parent|last|home|root|current|this)', m[2]): return None
    top = re.match(r'(?i)(?:latest|newest|last|most recent|current) (.+)', m[2]); name = top[1] if top else m[2]
    at = locate(m[2], True, True) or top and locate(name, True, True); verb = 'open' if opening else 'cd'
    if at: got = [os.path.abspath(os.path.expanduser(at))]
    else:
        got = names.like(name)[:1 if top else None]
        if not got and not said or got and not said and (repo or len(m[2].split()) < 2): return None
    return (verb, got, m[2])
def path(p):
    p = names.short(p); return '~/' + shlex.quote(p[2:]) if p.startswith('~/') else shlex.quote(p)
def pick_folder(verb, got, name):
    """The folder to use, or None to stop."""
    more = f' (showing {MOST_FOLDERS} of {len(got)}; type more of the name for others)' if len(got) > MOST_FOLDERS else ''
    show = [names.short(p) for p in got[:MOST_FOLDERS]]
    a = choose(f'{len(got)} folders match "{name}". Which one?{more}', show)
    if not a: return None
    if a in show: return got[show.index(a)]
    if re.search(r'(?i)\b(latest|newest|last|first|recent|highest)\b', a): return got[0]
    words = [w for w in names.norm(a).split() if w not in names.ORD]; left = [p for p in got if all(w in names.norm(os.path.basename(p)).split() for w in words)] or [p for p in names.like(a)]
    if len(left) == 1: return left[0]
    if left and len(left) < len(got): return pick_folder(verb, left, a)
    say(f'{Y}\u25cf No folder matches "{a}".{X}'); return None

def same_name(req, where, macdirs):
    """Two folders with the name you used: ask which one."""
    try: _, at, more = where(req)
    except Exception: return None
    if not at or not more: return None
    got = [p for p in dict.fromkeys([at, *more]) if os.path.isdir(p)]
    got = [p for p in got if not any(p != q and p.startswith(q.rstrip('/') + '/') for q in got)]
    if len(got) < 2 or os.path.basename(at).lower() in macdirs: return None
    return got[:4]

# ---- looking
def denied(lines):
    """Splits error lines: (kept private by macOS, needs administrator, other)"""
    a, b, c = [], [], []
    for l in lines:
        (a if 'Operation not permitted' in l else b if 'Permission denied' in l else c).append(l)
    return a, b, c
def place(l):
    m = re.search(r':\s*(?:\S+:\s*)?(/[^:]+|\.[^:]*|~[^:]*):', l); return m[1].replace(DATA, '').strip() if m else ''

def look(cmd, admin=False):
    """Runs one read-only command in the sandbox and streams it. Returns (exit code, lines shown, error lines)."""
    if re.match(r'ls( |$)', cmd) and not re.search(r'[|;&]| -\w*[l1C]', cmd): cmd = 'ls -C' + cmd[2:]
    try: wide = str(os.get_terminal_size().columns)
    except OSError: wide = '100'
    env = dict(os.environ, COLUMNS=wide, CLICOLOR_FORCE='1', GIT_PAGER='cat', PAGER='cat', GIT_OPTIONAL_LOCKS='0', GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='color.ui', GIT_CONFIG_VALUE_0='always' if '|' not in cmd else 'never', HOMEBREW_NO_AUTO_UPDATE='1')
    if '|' in cmd: env.pop('CLICOLOR_FORCE')
    args = ['/usr/bin/sandbox-exec', '-p', scope.profile(), '/bin/zsh', '-fc', cmd]
    p = subprocess.Popen((['/usr/bin/sudo'] if admin else []) + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL if not admin else None, env=env)
    errs = []; n = 0; t = time.time(); shown = threading.Event()
    e = threading.Thread(target=lambda: errs.extend(x.decode(errors='replace').rstrip('\n') for x in p.stderr), daemon=True); e.start()
    def waiting():
        if not shown.wait(4) and p.poll() is None: say(f'{D}still looking... Ctrl-C stops it{X}')
    if admin: say(f'{D}Type your Mac password if asked, then wait about as long as before. Ctrl-C stops it.{X}')
    else: threading.Thread(target=waiting, daemon=True).start()
    try:
        for l in p.stdout:
            shown.set(); n += 1
            if n <= MOST_LINES: sys.stdout.write(l.decode(errors='replace')); sys.stdout.flush()
        rc = p.wait(); shown.set(); e.join(2)
    except KeyboardInterrupt:
        shown.set(); p.terminate(); say(f'\n{Y}Stopped.{X}'); return 130, n, []
    if n > MOST_LINES: say(f'{D}... {n - MOST_LINES} more lines. Press the up arrow to get the command and run it for the rest.{X}')
    return rc, n, [x for x in errs if x.strip() and 'UserQueryParser' not in x and 'os.sh: line' not in x]

def looked(cmd, req, admin=False):
    """Looks, then explains anything that was skipped. Returns (worked, what went wrong)."""
    rc, n, errs = look(cmd, admin)
    if rc == 130: return True, ''
    private, locked, other = denied([x for x in errs if not (x.startswith(('find:', 'du:', 'stat:')) and 'No such file' in x)])
    if rc == 0 and n == 0 and other and not re.search(r'[|;]', cmd):  # some programs, like java -version, answer on the error channel
        for l in other[:MOST_LINES]: say(l)
        return True, ''
    fail = bool(other) and n == 0 or rc not in (0, 1) and n == 0 and not private and not locked
    if fail: return False, ' '.join(other[:3])[:300] or f'exit code {rc}'
    if n == 0: say(f'{Y}Nothing found.{X}')
    for l in other[:3]: say(f'{D}{l}{X}')
    if private:
        w = list(dict.fromkeys(os.path.basename(place(x).rstrip('/')) for x in private)); w = [x for x in w if x][:4]
        say(f'{D}Skipped {len(private)} place{"s" * (len(private) != 1)} macOS keeps private{" (" + ", ".join(w) + ("..." if len(private) > len(w) else "") + ")" if w else ""}. sudo cannot open these.{X}')
    if locked and not admin:
        say(f'{Y}{len(locked)} place{"s" * (len(locked) != 1)} need administrator rights, so the answer may be missing something.{X}')
        if read(f'  Look again with sudo? It still cannot change anything. Type {B}yes{X}, or Enter to skip: ').lower() == 'yes': return looked(cmd, req, True)
    elif locked: say(f'{D}{len(locked)} places stayed closed even with sudo.{X}')
    return True, ''

# ---- changing
def confirm(level, many):
    if level == 'risky': a = read(f'{R}Type {B}yes{X}{R} to do it{X}, {B}e{X} to edit, or Enter to stop: ').lower(); return 'run' if a == 'yes' else 'edit' if a == 'e' and not many else 'stop'
    a = read(f'{"Go ahead" if many is None else "Run these" if many else "Run it"}? {B}y{X} yes, {"" if many or many is None else f"{B}e{X} edit, "}Enter stops: ').lower()
    return 'run' if a in ('y', 'yes') else 'edit' if a == 'e' and not many else 'stop'

def warn(cmds, risks=()):
    """Says exactly what will happen, as loud as the risk is big. Small changes get no warning at all."""
    import textwrap
    gs = [(scope.grade(c, r), c) for c, r in zip(cmds, list(risks) + [()] * len(cmds))]; (g, what, undo, safer), cmd = max(gs, key=lambda x: x[0][0])
    bar = '\u25a0' * g + '\u25a1' * (10 - g); col = D if g < 3 else Y if g < 5 else R
    if 0 < g < 8: say(f'  {col}Risk {g} of 10  {bar}{X}')
    for (g2, w2, _, _), c2 in gs:
        if g2 in (3, 4) and w2: say(f'  {Y}This {w2}.{X}')
    if 5 <= g < 8:
        say(f'  {R}{B if g > 6 else ""}This {what}.{X}' + (f'\n  {R}Can it be undone? {undo}{X}' if undo else '') + (f'\n  {D}Safer: {safer}{X}' if safer else ''))
    if g >= 8:
        w = max(40, min(shutil.get_terminal_size((80, 24)).columns - 4, 76)); rows = [f'This {what}.', '']
        if undo: rows += [f'Can it be undone?  {undo}']
        if safer: rows += [f'Safer:  {safer}']
        flat = [x for t in rows for x in (textwrap.wrap(t, w - 4, break_long_words=True) or [''])]; head = f'  \u26a0  {"VERY BIG RISK" if g > 8 else "BIG RISK"}: {g} OF 10   {bar}'
        say(f'\n  {R}{B}\u2554' + '\u2550' * w + '\u2557'); say('  \u2551' + head.ljust(w) + '\u2551'); say('  \u2560' + '\u2550' * w + '\u2563')
        for x in flat: say('  \u2551  ' + x.ljust(w - 2) + '\u2551')
        say('  \u255a' + '\u2550' * w + f'\u255d{X}')
def refuse(cmd, why, instead):
    say(f"{R}\u25cf I won't do that:{X} {why}. {D}(risk 10 of 10){X}" + (f'\n  {instead}' if instead else '')); say(f'  {D}{cmd}{X}')

def finish(steps, req, out, show, retry=None, tries=0):
    """Applies the rules to a finished plan. Exit codes: 0 put on prompt, 12 nothing left to do, 15 run in your shell, 16 only add to history."""
    if not re.search(r'(?i)overwrit|replace (?:it|the old|the existing)', req):  # never write over a file that is already there
        for s in steps:
            s['cmds'] = [re.sub(r"(^|&& |-exec )mv (?!-)", r'\1mv -n ', c) for c in s['cmds']]
            if not any(re.search(r'\bmv (?!-n)', c) for c in s['cmds']): s['risks'] = [x for x in s['risks'] if x != 'may overwrite a file']
    cmds = [c for s in steps for c in s['cmds']]
    if not cmds: show(steps); return 12
    rs = [(c, scope.judge(c, s['risks'])) for s in steps for c in s['cmds']]
    for c, (l, why, instead) in rs:
        if l == 'never': refuse(c, why, instead); return 12
    levels = [l for _, (l, _, _) in rs]
    if all(l == 'look' for l in levels):
        unsure = any(s['source'] != 'guide' for s in steps)
        for s in steps:
            for i in s['info']: say(f'{Y}\u25cf Not sure about this one: {i}{X}')
        if unsure and not any(s['info'] for s in steps): say(f'{Y}\u25cf Not fully sure I understood, so check that this is what you meant{X}')
        for s in steps:
            if s['note'] and s.get('how') == 'ports': say(f"{D}{s['note']}{X}")
        for c in cmds:
            say(f'{D}{c}{X}')
            if re.match(rf'(find|du) .*{DATA}', c): say(f'{D}searching the whole Mac, about 30 to 60 seconds{X}')
            ok, bad = looked(c, req)
            if not ok:
                if tries < 2 and retry:
                    say(f'{D}That did not work ({bad[:120]}). Trying another way...{X}'); s2 = retry(c, bad)
                    if s2 and [x for s in s2 for x in s['cmds']] != cmds: return finish(s2, req, out, show, retry, tries + 1)
                say(f"{R}\u25cf I couldn't do this one.{X} The command stopped with: {bad}\n  {D}Try saying it another way, or name the exact file or folder.{X}"); return 1
        open(out, 'w').write('\n'.join(cmds) + '\n'); return 16
    if all(l in ('look', 'go') for l in levels) and all(s['source'] == 'guide' for s in steps):
        say(f'{D}{" && ".join(cmds)}{X}')
        for s in steps:
            if s['note']: say(f"  {D}{s['note']}{X}")
        open(out, 'w').write('\n'.join(cmds) + '\n'); return 15
    looks = preview.preview(cmds); k = 0
    for s in steps:
        for c in s['cmds']:
            many = looks[k][1]; k += 1
            if many == 0: s['source'] = 'guess'
            elif many and many > 1 and re.search(r'\b[\w-]+\.[a-z]\w{0,4}\b', s['step']) and not re.search(r'\b(all|every|files|and)\b|,', s['step']): s['source'] = 'guess'; s['info'].append(f'you named one file, but this touches {many}')
    show(steps, looks)
    if len(cmds) == 1: say(f'  {B}{cmds[0]}{X}')
    warn(cmds, [s2['risks'] for s2 in steps for _ in s2['cmds']])
    if any(re.search(r'\bsudo\b', c) for c in cmds): say(f'  {D}sudo will ask for your Mac password. I never see it.{X}')
    a = confirm('risky' if 'risky' in levels else 'change', len(cmds) > 1)
    if a == 'stop': say('Nothing was changed.'); return 12
    open(out, 'w').write('\n'.join(cmds) + '\n'); return 0 if a == 'edit' else 15

def after(cmds, cwd='.'):
    """Looks at the result of simple changes instead of assuming they worked."""
    ok, bad = [], []
    for c in cmds:
        parts = scope.split(c)
        if not parts or len(parts) != 1: continue
        w = parts[0][0]; p = w[0]; t = [os.path.join(cwd, os.path.expanduser(x)) for x in scope.targets(w)]; raw = scope.targets(w)
        if any(re.search(r'[*?\[$]', x) for x in raw) or not t: continue
        if p in ('mkdir', 'touch'): 
            for x, r in zip(t, raw): (ok if os.path.exists(x) else bad).append(f'{r} exists' if os.path.exists(x) else f'{r} was not made')
        elif p in ('rm', 'rmdir'):
            for x, r in zip(t, raw): (bad if os.path.lexists(x) else ok).append(f'{r} is still there' if os.path.lexists(x) else f'{r} is gone')
        elif p in ('mv', 'cp') and len(t) > 1:
            for x, r in zip(t[:-1], raw):
                at = os.path.join(t[-1], os.path.basename(x.rstrip('/'))) if os.path.isdir(t[-1]) else t[-1]
                if p == 'mv' and os.path.lexists(x) and os.path.realpath(x) != os.path.realpath(at): bad.append(f'{r} did not move, something with that name is probably already there')
                elif os.path.lexists(at): ok.append(f'{r} is now at {names.short(os.path.normpath(at))}')
                else: bad.append(f'{r} is not where it should be')
    return ok, bad
