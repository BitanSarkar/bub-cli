"""The trained model writes the command. Code gives it your real folders and files first, and checks its answer afterwards."""
import json, os, re, shlex, shutil, subprocess, urllib.request
import engine, names, toolbox, versions
from prompt import SYS, prompt, user
MODEL = os.environ.get('TH_MODEL', 'bub-cli')
BUILTIN = set('cd echo printf test [ [[ for while if do done then fi else : true false read pwd export source alias history type whence command eval wait jobs exit return local let print unalias set'.split())

def ask(ctx, request, more=''):
    if engine.current()[0] != 'own': return engine.chat(SYS, user(ctx, request) + more, n=400)
    p = prompt(ctx, request)
    if more: p += more
    b = dict(model=MODEL, prompt=p, raw=True, stream=False, keep_alive='2m', options=dict(temperature=0, num_ctx=4096, num_predict=260, stop=['<|im_end|>']))
    for go in (1, 2):
        try: r = json.load(urllib.request.urlopen(urllib.request.Request('http://localhost:11434/api/generate', json.dumps(b).encode()), timeout=45))['response']; break
        except OSError:
            if go == 2: return ''
    r = r.split('</think>')[-1].strip(); return re.sub(r'^```\w*\n?|\n?```$', '', r).strip().strip('`').strip()

def context(request):
    """What is here, in the same words the model was trained with, plus any folder of yours that the request names."""
    home = os.path.expanduser('~'); here = os.getcwd(); sh = names.short(here) if here != home else '~'
    items = sorted(x for x in os.listdir('.') if not x.startswith('.')); files = [x for x in items if os.path.isfile(x)]
    low = request.lower(); files.sort(key=lambda f: (f.lower() not in low, f)); c = [f'You are already in the folder {sh}, so use plain names for files here.']
    if files: c.append('Files here: ' + ', '.join(sorted(files[:25])))
    for f in files[:25]:
        if f.lower().endswith('.csv') and f.lower() in low:
            try: c.append(f'First line of {f}: ' + open(f).readline(300).strip())
            except (OSError, UnicodeDecodeError): pass
    dirs = [x for x in items if os.path.isdir(x)] if here != home else []
    if dirs: c.append('Folders here: ' + ', '.join(dirs[:20]))
    other = sorted('~/' + x for x in os.listdir(home) if not x.startswith('.') and x != 'Library' and os.path.isdir(f'{home}/{x}') and f'{home}/{x}' != here); c.append('Other folders: ' + ', '.join(other[:18]))
    try:
        b = subprocess.run(['git', 'for-each-ref', '--format=%(HEAD)%(refname:short)', 'refs/heads'], capture_output=True, text=True, timeout=4, env=dict(os.environ, GIT_OPTIONAL_LOCKS='0')).stdout.split('\n')
        b = [x[1:] + ' (current)' if x[0] == '*' else x.strip() for x in b if x]
        if b: c.append('Branches: ' + ', '.join(sorted(b, key=lambda x: '(current)' not in x)[:15]))
    except (OSError, subprocess.TimeoutExpired): pass
    t = toolbox.line(request) if os.environ.get('TH_TOOLBOX') != 'off' else ''
    if t: c.append(t)
    return '\n'.join(c)

def programs(cmd):
    bare = re.sub(r"'[^']*'|\"[^\"]*\"", 'x', cmd); return re.findall(r'(?:^|[|;(]\s*|&&\s*|\|\|\s*|-exec\s+|xargs\s+(?:-\S+\s+(?:\{\}\s+)?)*)(?:sudo\s+)?([A-Za-z_][\w.-]*)(?=\s|$|\))', bare)
def problem(cmd, request, static):
    """Why this command cannot be right, in words the model can act on, or ''."""
    if not cmd: return 'it is empty'
    bad = static(cmd)
    if bad: return bad
    for p in programs(cmd):
        if p not in BUILTIN and not shutil.which(p) and not re.search(rf'\b{re.escape(p)}=|\bfor {re.escape(p)}\b', cmd): return f'{p} is not installed on this Mac'
    if 'java_home' in cmd and versions.installed('java') and not os.listdir('/Library/Java/JavaVirtualMachines'): return 'java_home finds nothing on this Mac. SDKMAN manages Java here: sdk use java ' + versions.installed('java')[0]
    if re.search(r"\bgrep\b(?! -\w*[rR])(?!.*(\{\}|\||<|--include|--exclude)).* \.$", cmd): return 'grep needs -r to search a folder'
    if re.search(r"sed -i '' '\d+[aic] ", cmd): return "macOS sed cannot add a line this way, use awk"
    if re.search(r'\bmv (?:-n )?(\S+) (\S+) && mv (?:-n )?\2 \1\b', cmd): return 'the second file would be overwritten, use a temporary name'
    for w in written(request):
        if w.lower() not in cmd.lower(): return f'it never writes "{w}"'
    return ''
def written(request):
    """Text the request says must end up in a file or a message."""
    out = []; t = request.strip().rstrip('.!')
    for m in re.finditer(r"(?i)\b(?:set|change|replace)(?: the contents of)? \S+\.\w+ (?:to|with) (.+?)(?=,| and (?:commit|push|then|save)|$)|\badd (?:the line |a line saying )?(?!all\b|everything|a (?:row|folder|file)|\S+\.\w+)(.+?) to (?:the (?:end|top|bottom) of )?\S+\.\w+|\b(?:message(?: is)?|saying) (.+?)(?=,| and | but |$)|\bwrite (.+?) (?:in|into|to) \S+\.\w+", t):
        w = next(x for x in m.groups() if x).strip(' "\'')
        if 0 < len(w.split()) < 9 and not re.match(r'(only|just|its|the first|line)\b', w): out.append(w)
    return out

def tidy(cmd, request):
    """Small, certain corrections."""
    low = request.lower(); keep = re.search(r'permanent|for good|forever|skip\w* the trash', low)
    m = re.fullmatch(r"stat -f '?%z'? (\S+|~/'[^']+')(?: \| awk .*)?", cmd)
    if m and os.path.isdir(os.path.expanduser(m[1].replace("'", ''))): cmd = f'du -sh {m[1]}'
    cmd = re.sub(r"\b(find \S+ [^|;&]*?)-type d (-exec )stat -f (?:%z|'%z %N') \{\} \+ \| sort -rn", r"du -sk */ | sort -rn", cmd) if re.search(r'folder', low) and re.search(r'larg|big|size', low) else cmd
    if re.search(r'how many (folders|directories)|(count|number of)( the)? (folders|directories)', low) and not re.search(r'subfolder|nested|all levels|inside them', low): cmd = re.sub(r'find (\S+) -type d \| wc -l', r'find \1 -mindepth 1 -maxdepth 1 -type d | wc -l', cmd)
    # "the biggest files" without a number means a short list, not one
    if not re.search(r'\d|\b(one|two|three|four|five|six|seven|eight|nine|ten)\b', re.sub(r'\S+\.\w+', '', low)) and re.search(r'\b(biggest|largest|heaviest|smallest|newest|latest|oldest|recent) (?:\w+ )?(files|folders|things|stuff|items|photos|videos|images|pdfs|apps|documents|screenshots)\b|\b(files|folders|things|stuff)\b.*\b(newest|oldest|biggest|largest|smallest) first|sorted by|taking up|hogging|eating', low):
        cmd = re.sub(r'(sort -r?n\w*|sort -rh) \| head -n 1\b', r'\1 | head -n 10', cmd)
    # sizes in a named unit are always converted here, never by the model
    u = re.search(r'(?<!\d)(?<!\d )\b(kb|mb|gb|kilobytes?|megabytes?|gigabytes?)\b', low)
    m = re.match(r"(.*?)-exec stat -f '?%z(?: %N)?'? \{\} \+ \| sort (-r?n\w*) \| head -n (\d+)(?: \|.*)?$", cmd, re.S)
    if u and m and not cmd.startswith('('):
        n, d, k = dict(k=(1000, 0, 'KB'), m=(1000000, 1, 'MB'), g=(1000000000, 2, 'GB'))[u[1][0]]
        cmd = f"{m[1]}-exec stat -f '%z %N' {{}} + | sort {m[2]} | head -n {m[3]} | awk '{{b=$1; sub(/^[0-9]+ /, \"\"); printf \"%.{d}f {k}  %s\\n\", b/{n}, $0}}'"
    # keep the whole file name, also when it has spaces
    cmd = re.sub(r"awk '\{printf \"%\.(\d)f ([KMG]B) +%s\\n\", \$1/(1000|1000000|1000000000), \$2\}'", r'''awk '{b=$1; sub(/^[0-9]+ /, ""); printf "%.\1f \2  %s\\n", b/\3, $0}''' + "'", cmd)
    if not keep:
        m = re.fullmatch(r"(.*?&& )?rm(?: -\w+)* ((?:'[^']*'|\"[^\"]*\"|[^\s;|&*]+)(?: (?:'[^']*'|\"[^\"]*\"|[^\s;|&*]+))*)", cmd)
        if m and '.Trash' not in cmd: cmd = f'{m[1] or ""}mv -n {m[2]} ~/.Trash/'
        cmd = re.sub(r'-exec rm(?: -\w+)* \{\} (?:\\;|\+)', r'-exec mv -n {} ~/.Trash/ \\;', cmd); cmd = re.sub(r'^(find .*) -delete$', r'\1 -exec mv -n {} ~/.Trash/ \\;', cmd)
    if re.search(r'\bgit reset --hard( HEAD)?$', cmd) and not keep: cmd = re.sub(r'git reset --hard( HEAD)?$', 'git stash push -u', cmd)
    if re.search(r'\bgit branch -D\b', cmd) and not re.search(r'not merged|force|for good|dont need|anyway', low): cmd = cmd.replace('git branch -D', 'git branch -d')
    return cmd
