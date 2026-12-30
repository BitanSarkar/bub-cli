"""The trained model writes the command. Code gives it your real folders and files first, and checks its answer afterwards."""
import json, os, re, shlex, shutil, subprocess, urllib.request
import engine, names, toolbox, versions
from prompt import SYS, prompt, user
MODEL = os.environ.get('TH_MODEL', 'bub-cli')
BUILTIN = set('cd echo printf test [ [[ for while if do done then fi else : true false read pwd export source alias history type whence command eval wait jobs exit return local let print unalias set'.split())

def clean(r): r = r.split('</think>')[-1].strip(); return re.sub(r'^```\w*\n?|\n?```$', '', r).strip().strip('`').strip()
def ask(ctx, request, more=''):
    if engine.current()[0] != 'own':  # the model the person chose
        import helper_state; r = engine.chat(SYS, user(ctx, request) + more, n=400); helper_state.TRIES().append((user(ctx, request) + more, r)); return r
    import brain, helper_state
    if helper_state.TOLD(): ctx += ''.join(f'\nLooked up: {l}' for l in helper_state.TOLD())
    p = prompt(ctx, request) + more; r = clean(brain.call(p, 1, brain.COMMAND, 160)); helper_state.TRIES().append((p, r))
    if r.startswith('aws '): import aws; r = aws.fix(r, request)  # before the drafts are compared
    return r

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
MADE_UP = re.compile(r"s([/|#,])(?:foo|old|old_?text|search|find|pattern|old_?string|text_to_find|original)\1(?:bar|new|new_?text|replace(?:ment)?|new_?string)\1", re.I)
def must_ask(cmd, request):
    """The question that has to come first, or ''. Only when something would be changed for good and the request leaves out what."""
    low = request.lower()
    if MADE_UP.search(cmd) and not re.search(r'\b(foo|old|search|find|pattern|original)\b.*\b(bar|new|replace\w*)\b', re.sub(r'\breplace (across|in|on|all|every\w*)\b', '', low)): return 'Which text should be replaced, and with what?'
    if re.search(r'\bgit reset\b[^;&|]*--hard', cmd) and not re.search(r'\b(last|previous|latest|one|two|three|\d+) (?:\w+ )?commits?\b|head|\b[0-9a-f]{7,40}\b|origin|remote|upstream|uncommitted|unstaged|unsaved|local changes|all changes|my changes|discard|throw away|undo (?:the |my )?(?:last|commit)', low): return 'Back to which point? This throws away everything after it. Name a commit, or say: throw away my uncommitted changes'
    return ''
def slips(cmd, request):
    """Mistakes that look fine at first sight. Each rule is general and says what to do instead."""
    low = request.lower()
    if re.search(r'(^|[;&|(]\s*)uniq\b', cmd) and not re.search(r'\bsort\b.*\|\s*uniq|\bsort\b.*;\s*uniq', cmd) and not re.search(r'consecutive|adjacent|neighbou?r|in a row|next to each other|already sorted', low): return 'uniq only joins equal lines that follow each other, so sort has to come first'
    if 'AppleShowAllFiles' in cmd and not re.search(r'hidden|dot ?files|invisible|all files', low): return 'this switches hidden files on or off everywhere. One file or folder is hidden with: chflags hidden NAME'
    if re.search(r'\bopen\s+[\'"]?https?://', cmd) and not re.search(r'https?:|www\.|\.(com|org|net|io|dev|app)\b|website|web ?site|web ?page|browser|\burl\b|\blink\b|google|youtube|github', low): return 'it opens a website that nobody asked for. Use a program on this Mac'
    m = re.search(r'(?:col(?:umn)?s?|fields?|words?) (\d+) (?:onwards?|on\b|and (?:after|up|beyond|later)|to (?:the )?(?:end|last))', low)
    if m and 'awk' in cmd and not re.search(r'\bNF\b|\bfor\b|substr|\bcut\b', cmd): return f'it prints only column {m[1]}. Everything from column {m[1]} on needs a loop: for (i = {m[1]}; i <= NF; i++)'
    if re.search(r'\bunzip\b[^|;&]*-d\s*\S+', cmd) and re.search(r'\b(only|just)\b', low) and len(re.findall(r"(?<!\S)(?!-)\S+", re.sub(r'-d\s*\S+', '', re.search(r'\bunzip\b([^|;&]*)', cmd)[1]))) < 2: return '-d only says where the files go, and everything is unpacked. Name the part to unpack after the zip file, like "docs/*"'
    m = re.search(r'(?<!\S)(-auto-approve|--auto-approve|--yes|--assume-yes|--no-confirm|--force|-y)(?!\S)', cmd)
    if m and re.search(r'\b(review|confirm|check|look|ask me|preview|see)\b.{0,20}\b(first|before)\b|\bdry.?run\b|\blet me (?:review|check|look|see|confirm)\b', low): return f'they want to look first, and {m[1]} goes ahead without asking. Leave it out, or show the plan'
    if re.search(r'\bsips\b', cmd) and re.search(r'\bpages?\b', low) and re.search(r'\bpdf\b', low): return 'sips cannot take pages out of a PDF'
    if re.search(r"stat -f ['\"]?[^'\"|]*%[macB]\b", cmd) and '|' not in cmd and not re.search(r'epoch|unix|seconds since|timestamp', low): return 'it shows the time as a bare number of seconds. To see dates and file details, use stat -x'
    return ''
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
    why = slips(cmd, request)
    if why: return why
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

def _tidy(cmd, request):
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


def any_case(cmd, request):
    """Looking for a name finds it with small and capital letters, as Finder does. Only when nothing gets changed or deleted, and not when the person cares about capitals."""
    if not re.search(r'(?:^|[(&|;]\s*)find\s', cmd) or re.search(r'(?i)\bcase\b|capital|exact|upper|lower', request): return cmd
    if re.search(r'-delete\b|-exec(?:dir)?\s+(?!(?:stat|ls|du|grep|wc|file|head|cat|md5|shasum|mdls|echo|basename)\b)|-ok\b|\bxargs\b|\b(?:rm|mv|cp|trash|chmod|chown|sudo|tar|zip|rsync)\b|(?<![0-9&])>(?!\s*/dev/null)', cmd): return cmd
    def fix(m): return m[0] if re.search(r'[A-Z]', m[1]) and not re.search(re.escape(m[1].strip('*.?')), request) else '-iname ' + m[1]
    return re.sub(r"""-name\s+('[^']*'|"[^"]*"|[^\s)]+)""", fix, cmd)

def counted(cmd, request):
    """Counting lines only works when every line is one thing: no heading, and one per line."""
    if not re.search(r'\|\s*wc -l\s*$', cmd): return cmd
    m = re.match(r'docker (?:images|image ls|ps|container ls|volume ls|network ls)\b', cmd)
    if m and not re.search(r'\s(?:-\w*q\w*|--quiet|--format)\b|grep|awk|tail', cmd): cmd = m[0] + ' -q' + cmd[m.end():]
    if re.match(r'kubectl get\s', cmd) and not re.search(r'--no-headers|\s-o\b|--output|grep|awk|tail', cmd): cmd = re.sub(r'\s*\|\s*wc -l\s*$', ' --no-headers | wc -l', cmd)
    q = re.search(r"--query\s+('[^']*'|\"[^\"]*\"|\S+)", cmd)
    if re.match(r'aws\s', cmd) and re.search(r'--output[= ]text', cmd) and q and re.search(r'\[\*?\]\.\w+[\'"]?$', q[1]): cmd = re.sub(r'wc -l\s*$', 'wc -w', cmd)  # AWS puts them all on one line
    return cmd

def regions(cmd, request):
    """AWS answers for one region at a time, so "in all regions" asks each of them."""
    if not re.search(r'(?i)\b(?:all|every|each|any|across)\b.{0,14}\bregions?\b', request): return cmd
    m = re.match(r'aws (?!s3|iam|route53|cloudfront|sts|configure|organizations)[\w-]+ (?:describe|list|get)-(?!regions)[\w-]+', cmd)
    if not m or re.search(r'--region|--all-regions|describe-regions|&&|;|\bfor\b', cmd): return cmd
    first, bar, rest = cmd.partition(' | ')
    return "aws ec2 describe-regions --query 'Regions[].RegionName' --output text | tr '\\t' '\\n' | xargs -P 8 -I {} " + first + ' --region {}' + bar + rest

def tidy(cmd, request):
    if re.search(r'\baws\s', cmd): import aws; cmd = aws.fix(cmd, request)
    return counted(any_case(_tidy(cmd, request), request), request)
