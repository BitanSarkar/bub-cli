"""Spots details added to a request ("but only the pdfs", "without the header", "just 2 times") that a plain command would drop."""
import re
# phrases that change what a command must do
SIGNS = [r'\b(?:but|except|excluding|unless|apart from|other than)\b.*', r'\b(?:without|not counting|not including|ignoring|skip(?:ping)?|leave out|leaving out)\b.*',
         r'\b(?:only|just)\b.*', r'\bnot (?:in|on|the|from|on)\b.*', r'\band (?:call|name) it\b.*', r'\bwith (?:the )?(?:dates?|times?|sizes?|line numbers?|names?|details)\b',
         r'\b(?:lowest|smallest|oldest|newest|latest|highest|biggest|largest|longest|shortest|alphabetically|in reverse|reversed)\b(?: first)?', r'\b(?:over|under|above|below|more than|less than|at least|at most|older than|newer than|bigger than|smaller than|between)\s+\S+(?:\s+\w+)?',
         r'\b(?:before|after|since|until)\s+\S+(?:\s+\w+)?', r'\bfirst without\b.*', r'\bdry run\b', r'\b\d+ times\b', r'\bas \S+\.\w+\b', r'\bwith \S+\.\w{2,}\b', r'\bsort(?:ed)? by \w+', r'\bfrom (?:the )?branch \w+|\bfrom dev\b|\bfrom main\b']
# for a detail, what must be visible in the command (or the guide wording) for it to count as handled
PROOF = [(r'\b(name|names)\b', r"--name-only|-exec basename|awk|cut|sed|comm|ls\b(?! -l)|-l\b.*grep|grep -\w*l|find (?!.*(-exec|stat|du))"), (r'\bdates?\b|\btimes?\b(?!\s*$)', r'--date|%c[drsi]|%ad|ls -\w*l|stat|--format=.*%'), (r'\bline numbers?\b', r'grep -\w*n|cat -n|nl\b'),
         (r'\bsizes?\b', r'du |ls -\w*[hsS]|stat'), (r'\bnewest|latest\b', r'-t\b|ls -\w*t|sort -rn|-mtime'), (r'\boldest\b', r'-tr|ls -\w*r|sort -n'), (r'\bsmallest|lowest|shortest\b', r'sort (?!-\w*r)|-\w*Sr|sort -\w*n(?!r)(?!\w*r)'),
         (r'\bbiggest|largest|highest|longest\b', r'sort -\w*r|-\w*S|sort .*-\w*r'), (r'\bhidden\b', r"\.\*|ls\b"), (r'\bheader\b', r'NR>1|tail -n \+2|NR==1'), (r'\bcop(y|ies)\b', r'\bcp\b'), (r'\breverse', r'-\w*r|rev\b'), (r'\balphabetical', r'\bsort\b')]
KINDS = {'pdf': 'pdf', 'video': 'mp4', 'image': 'png', 'photo': 'jp', 'picture': 'jp', 'screenshot': 'creenshot', 'song': 'mp3', 'music': 'mp3', 'zip': 'zip', 'log': 'log', 'csv': 'csv', 'json': 'json', 'folder': '-type d|\\*/', 'file': '-type f'}
STOP = set('call it put top bottom message saying alone work changes save saving want need into commit push but only just the a an my me it its them they that this those with without not and or of in on to for from is are be as first except excluding skip skipping ignoring counting including leave leaving out any all else everything other than then too also show give list keep please every some more less over under above below at least most while still let here there there\'s rows row files file ones one things something'.split())

def details(step):
    t = step.strip().rstrip('?.! '); out = []
    for s in SIGNS:
        for m in re.finditer(s, t, re.I):
            if m.start() == 0 and not re.match(r'(?i)(only|just)\b', m[0]): continue
            if not any(m[0] in x for x in out): out = [x for x in out if x not in m[0]] + [m[0].strip()]
    return out

def missing(step, cmds, heading=''):
    """The details the commands do not show any sign of handling."""
    c = ' '.join(cmds); low = c.lower(); lost = []
    for d in details(step):
        dl = re.sub(r'^and (call|name) it', '', d.lower()); need = [w for w in re.findall(r"[a-z0-9][\w.-]*", dl) if w not in STOP]; ok = True; seen = False
        if re.search(r'keep everything else|leave (the )?(rest|others)', dl): continue
        for w in need:
            proof = next((p for k, p in PROOF if re.search(k, w)), None); kind = next((v for k, v in KINDS.items() if w.rstrip('s') == k), None)
            if re.fullmatch(r'\d+', w): good = bool(re.search(rf'(?<!\d){w}(?!\d)', c))
            elif proof: good = bool(re.search(proof, c))
            elif kind and 'git ' in c: good = True
            elif kind: good = bool(re.search(kind, c))
            else: good = w in low or w.rstrip('s') in low or re.sub(r'(ing|ed|s)$', '', w) in heading.lower()
            ok = ok and good; seen = True
        if re.search(r'\b(except|without|skip\w*|but not|not in|not counting|excluding|ignoring|leave out)\b', dl) and not re.search(r"-not\b|!|-v\b|--exclude|:\(exclude\)|:!|\.\.|NR>1|tail -n \+2|grep -\w*v|--cached|reset", c): ok = False
        if re.search(r'\bonly|just\b', dl) and not need: continue
        if not ok: lost.append(d)
    # a kind of file, an app or a csv column that was named but plays no part in the command
    sl = step.lower()
    if 'git ' not in c and not re.search(r'\.(pdf|mp4|png|jpg|mp3|zip|csv|json|log)\b', sl):
        for k in ('pdf', 'video', 'image', 'photo', 'picture', 'screenshot', 'song', 'csv', 'json', 'log', 'zip'):
            if re.search(rf'\b{k}s\b|\b{k} files?\b', sl) and not re.search(rf'(folder|in|to|into|inside|from|my) (the |my )?{k}s\b(?! (files|in|from|to))', sl) and not re.search(KINDS[k] + '|' + k, low) and not lost: lost.append(f'only the {k} files')
    for a in APPS():
        if re.search(rf'\b{re.escape(a)}\b', sl) and a not in low and re.search(r'\b(open|launch|start|quit|close|kill|run)\b', sl): lost.append(f'the app {a}')
    for q in re.findall(r"'([^']*)'", c):
        if len(q.split()) >= 3 and re.search(r'\b(files|folders|everything|all|bigger|older|than)\b', q) and re.match(r'(mv|cp|rm|zip)\b', c): lost.append(f'"{q}" is a description, not a file name')
    for f in re.findall(r'[\w-]+\.csv\b', step):
        try: heads = [x.strip().lower() for x in open(f).readline().split(',')]
        except (OSError, UnicodeDecodeError): continue
        used = [int(x) for x in re.findall(r'(?:-f ?|-k ?|\$)(\d+)', c)]
        for n, x in enumerate(heads, 1):
            if x and re.search(rf'\b{re.escape(x)}s?\b', sl) and used and n not in used and f'c={x}' not in low: lost.append(f'the column "{x}" is number {n} of {len(heads)}')
        if used and max(used) > len(heads): lost.append(f'the file has only {len(heads)} columns: {", ".join(heads)}')
        if re.search(r'\b(over|above|under|below|more than|less than)\b \d', sl) and used == [1] and len(heads) > 1: lost.append(f'the numbers are not in column 1; the columns are {", ".join(heads)}')
    return lost

_apps = None
def APPS():
    global _apps
    if _apps is None:
        import glob, os
        _apps = set()
        for p in glob.glob('/Applications/*.app') + glob.glob('/System/Applications/*.app'):
            n = os.path.basename(p)[:-4].lower(); _apps.add(n)
            if n.startswith(('google ', 'microsoft ')): _apps.add(n.split(' ', 1)[1])
        _apps -= {'home', 'time machine', 'preview', 'stickies', 'shortcuts', 'tips', 'clock', 'music', 'photos', 'notes', 'mail', 'books', 'news', 'maps', 'terminal', 'git', 'passwords', 'phone', 'games', 'journal', 'calendar', 'contacts', 'reminders', 'messages', 'weather', 'stocks', 'freeform'}
    return _apps

EDIT = """You adjust ONE macOS zsh command so it does everything a person asked, including the details it currently misses.
Rules: macOS has BSD tools (sed -i '', stat -f, no du -b, no find -printf, no head -n -1). Keep as much of the command as possible. Keep every file name and folder exactly as written.
Never change or delete files unless the person asked for that. If they say without saving, or show me first, only print the result.
Useful pieces: open a site in an app: open -a 'Google Chrome' https://SITE ; move big files: find . -maxdepth 1 -type f -size +2M -exec mv -n {} FOLDER/ \\; ; exclude files: find . -type f -not -iname '*.mp4' ; only names: | sed 's#.*/##' ; first N only: | head -n N ; git with dates: git log --format='%h %ad %s' --date=short ; git add everything except a file: git add -A -- ':!FILE' ; csv column by name: awk -F, 'NR==1{for(i=1;i<=NF;i++)if($i=="NAME")c=i;next}{print $c}' FILE
Output only the command, no markdown, no explanation."""
