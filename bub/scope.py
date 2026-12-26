"""What Bub may do. Plain code decides, never the model.
look: only reads, runs alone inside a sandbox. change: needs y. risky: needs the word yes. never: refused.
Anything not recognised as a look needs your yes."""
import os, re, shlex
HERE = os.path.dirname(os.path.abspath(__file__)); RULES = os.path.join(HERE, 'scope.md'); HOME = os.path.expanduser('~')

def split(cmd):
    """[(words, joiner after)], or None when the command has parts this simple reader does not follow."""
    out, words, w, q, i, has = [], [], '', '', 0, False
    def word():
        nonlocal w, has
        if has: words.append(w)
        w, has = '', False
    def seg(j):
        nonlocal words
        word()
        if words: out.append((words, j))
        words = []
    while i < len(cmd):
        c = cmd[i]
        if q:
            if c == q: q = ''
            elif q == '"' and (c == '`' or cmd[i:i+2] == '$('): return None
            elif q == '"' and c == '\\' and i + 1 < len(cmd): i += 1; w += cmd[i]
            else: w += c
        elif c in '\'"': q = c; has = True
        elif c == '\\' and i + 1 < len(cmd): i += 1; w += cmd[i]; has = True
        elif c in ' \t': word()
        elif c == '`' or cmd[i:i+2] in ('$(', '<(', '>(', '=(', '<<'): return None
        elif c == '>':
            m = re.match(r'>>?\s*(/dev/null|&\s*[12])(?=[\s|;&)]|$)', cmd[i:])
            if not m: return None
            if w in ('1', '2'): w, has = '', False
            word(); i += len(m[0]) - 1
        elif c == '<': word()
        elif c in '|&;()\n':
            two = cmd[i:i+2] if cmd[i:i+2] in ('||', '&&', '|&') else c
            if two == '&': return None
            seg(two); i += len(two) - 1
        elif c == '#' and not has: return None
        else: w += c; has = True
        i += 1
    if q: return None
    seg(''); return out

PLAIN = set('''ls cat head tail wc cut tr grep egrep fgrep zgrep zcat stat du df ps uptime cal who whoami w id groups uname sw_vers system_profiler vm_stat
printf echo pwd basename dirname realpath readlink which whence type diff cmp comm md5 shasum cksum tree jq column lsof pgrep mdfind mdls nl rev fold paste
strings hexdump xxd netstat arch locale last iostat seq true false test [ file otool lipo zipinfo expand unexpand look pdfinfo pdffonts ffprobe'''.split())
GIT = set('status log diff show blame shortlog rev-parse ls-files ls-tree describe reflog cat-file grep whatchanged count-objects rev-list merge-base'.split())
def reads(a):
    """True only when this one program, with these words, can only read."""
    p, r = a[0], a[1:]; has = lambda *x: any(y in x for y in r); flag = lambda rx: any(re.match(rx, y) for y in r)
    if p in PLAIN: return not (p in ('reflog',) or p == 'tree' and has('-o') or p == 'file' and has('-C') or p == 'xxd' and has('-r'))
    if p == 'sort': return not flag(r'-\w*o|--output|--compress')
    if p == 'uniq': return len([x for x in r if not x.startswith('-')]) <= 1
    if p == 'rg': return not flag(r'--pre')
    if p in ('awk', 'gawk'): return not flag(r'-f|--file|-i|-l') and not any(re.search(r'system\s*\(|>|\|\s*(getline|&|")|getline\s*<|close\s*\(', re.sub(r'\$?[\w\])]+ ?>=? ?[\w$(.]+(?=\s*(\{|&&|\|\||\)|$|\?))', '', x)) for x in r)
    if p == 'ipconfig': return r[:1] in (['getifaddr'], ['getsummary'], ['ifcount'])
    if p == 'sed': return not flag(r'-\w*[iIf]|--in-place|--file') and not re.search(r'(^|[;{}\s\d$/])[wWe]\s|/[gpI\d]*[we]\b', ' '.join(r))
    if p == 'find':
        if flag(r'-(delete|ok|okdir|fprint|fls)'): return False
        i = 0
        while i < len(r):
            if r[i] in ('-exec', '-execdir'):
                j = next((k for k in range(i + 1, len(r)) if r[k] in (';', '+')), None)
                if j is None or j == i + 1 or r[i+1] in ('find', 'xargs') or not reads(r[i+1:j]): return False
                i = j
            i += 1
        return True
    if p == 'xargs':
        i = 0
        while i < len(r) and r[i].startswith('-'): i += 2 if r[i] in ('-I', '-n', '-L', '-P', '-s', '-J', '-R', '-E') else 1
        return i < len(r) and r[i] not in ('find', 'xargs') and reads(r[i:])
    if p == 'git':
        while r[:1] and r[0] in ('-C', '--no-pager'): r = r[2:] if r[0] == '-C' else r[1:]
        if not r: return False
        s, t = r[0], r[1:]
        if any(re.match(r'--(output|ext-diff|upload-pack|open-files)|-O', x) for x in t): return False
        if s == 'reflog': return not t or t[0] in ('show',) or t[0].startswith('-')
        if s in GIT: return True
        if s == 'branch': return not [x for x in t if not re.fullmatch(r'-a|-r|-v+|-l|--list|--all|--remotes|--show-current|--(no-)?merged|--sort=\S+|--format=.*', x)] or bool(t) and t[0] in ('--merged', '--no-merged', '--contains') and len(t) <= 2
        if s == 'remote': return not t or t[0] in ('-v', 'get-url')
        if s == 'tag': return not t or t[0] in ('-l', '--list', '-n') or all(x.startswith('--sort') for x in t)
        if s == 'stash': return bool(t) and t[0] in ('list', 'show')
        if s == 'config': return bool(t) and any(x in ('--get', '--list', '-l', '--get-all') for x in t) and '--unset' not in t
        if s == 'worktree': return t[:1] == ['list']
        return False
    if p == 'java' or p.endswith('/bin/java') and p.startswith(('$JAVA_HOME', '/')): return r in (['-version'], ['--version'])
    if p == 'pdftotext': return r[-1:] == ['-']
    if p == 'command': return r[:1] in (['-v'], ['-V'])
    if p == 'date': return not r or r[0].startswith('+') or r[0] in ('-u', '-R', '-r', '-j', '-v') or r[0].startswith('-v')
    if p == 'hostname': return not [x for x in r if not x.startswith('-')]
    if p == 'ifconfig': return len(r) <= 1
    if p == 'sysctl': return not has('-w', '-f') and not any('=' in x for x in r)
    if p == 'top': return has('-l')
    if p == 'defaults': return r[:1] in (['read'], ['domains'], ['find'], ['read-type'])
    if p == 'scutil': return r[:1] in (['--get'], ['--dns'], ['--proxy'])
    if p == 'pmset': return r[:1] == ['-g']
    if p == 'networksetup': return bool(r) and bool(re.match(r'-(get|list|show|is)', r[0]))
    if p == 'launchctl': return r[:1] in (['list'], ['print'])
    if p == 'diskutil': return r[:1] in (['list'], ['info']) or r[:2] == ['apfs', 'list']
    if p == 'tmutil': return bool(r) and (r[0].startswith('list') or r[0] in ('status', 'latestbackup', 'destinationinfo'))
    if p == 'crontab': return r == ['-l']
    if p == 'csrutil' or p == 'fdesetup': return r == ['status']
    if p == 'spctl': return r == ['--status']
    if p == 'plutil': return r[:1] in (['-p'], ['-lint'])
    if p == 'tar': return bool(r) and bool(re.fullmatch(r'-?t[vzjJ]*f?', r[0])) and not flag(r'--(use-compress|to-command|checkpoint)')
    if p == 'unzip': return r[:1] in (['-l'], ['-v'], ['-t'])
    if p == 'brew': return r[:1] in (['list'], ['leaves'], ['--prefix'], ['--version'], ['deps'], ['uses'], ['config'])
    if p in ('python3', 'node', 'npm', 'java', 'ruby', 'go', 'cargo', 'rustc', 'docker', 'ollama', 'bash', 'zsh', 'git', 'pip3', 'perl', 'swift', 'terraform', 'aws', 'kubectl'): return r in (['--version'], ['-version'], ['version'], ['-V'])
    return False

ROOTS = r"(?:/|/\*|/(?:System|Library|Users|usr|bin|sbin|etc|var|private|Applications|opt|Volumes)(?:/\*?)?)"
SECRET = r"(?:\.ssh/(?:id_\w+(?!\S*\.pub)|\S*\.pem|\*)|Library/Keychains|\.aws/credentials|\.netrc\b|\.gnupg\b|\.config/gh/hosts\.yml|\.git-credentials|\.docker/config\.json|\.npmrc\b|\.pypirc\b|huggingface/token|/Login Data|\.zsh_sessions|/etc/(?:master\.passwd|sudoers))"
NEVER = [(r'\b(mkfs\S*|newfs\S*|fdisk|gpt)\b|\bdiskutil\s+(erase|partition|zero|random|secureErase|reformat)|\bdiskutil\s+(apfs|cs|coreStorage)\s+(delete|erase)|\bdd\b.*\bof=/dev/|>\s*/dev/r?disk', 'it erases a disk', 'Use Disk Utility, where you can see which disk you picked.'),
         (r'\bcsrutil\s+(disable|authenticated-root)|\bspctl\b.*(disable)|\bsocketfilterfw\b.*\boff\b|\bfdesetup\s+(disable|remove)|\bnvram\b.*boot-args|\bbputil\b|com\.apple\.alf.*globalstate.*\b0\b|\btccutil\s+reset|\bpwpolicy\b|NOPASSWD|\blaunchctl\b.*(XProtect|syspolicyd|tccd)', 'it turns off a Mac security feature', 'If you are sure, change it yourself in System Settings.'),
         (r'\bsecurity\s+(-\S+\s+)*(find-\S*password|dump-keychain|export|unlock-keychain|delete-keychain)', 'it reads or changes saved passwords', 'Open the Passwords app instead.'),
         (r'\b(curl|wget|fetch)\b.*\|\s*(sudo\s+)?(/\S+/)?(sh|bash|zsh|python3?|perl|ruby|node|osascript)\b|\b(sh|bash|zsh|source|eval|\.)\b.*(<\(|\$\(|`)\s*(curl|wget)|\b(base64|xxd)\b.*\|\s*(sudo\s+)?(sh|bash|zsh|python3?)\b', 'it runs a script straight from the internet or a hidden one', 'Download it, read it, then run it yourself.'),
         (r':\(\)\s*\{', 'it would freeze the Mac', '')]

def targets(a):
    return [x for x in a[1:] if not x.startswith('-')]
def wide(path, cwd):
    """Is this the whole disk, a system folder, your home folder, or everything in it?"""
    p = path.replace('$HOME', '~').replace('${HOME}', '~'); star = bool(re.search(r'(^|/)(\.?\*|\{\,\.\}\*|\.\*)$', p)); base = re.sub(r'(^|/)\.?\*$', '', p) or ('/' if p.startswith('/') else '.')
    full = os.path.normpath(os.path.join(cwd, os.path.expanduser(base)))
    if full == '//': full = '/'
    if full in (HOME, os.path.realpath(HOME), '/', '/Users', HOME + '/Library', os.path.dirname(HERE)): return True
    if re.match(r'/(System|bin|sbin|usr(?!/local)|etc|dev|private/etc)(/|$)', full) and not full.startswith('/System/Volumes/Data/Users/'): return True
    if full in ('/Library', '/Applications', '/private', '/var', '/private/var', '/opt', '/opt/homebrew', '/Volumes', '/usr/local'): return True
    return star is False and full in tuple(f'{HOME}/{d}' for d in ('Documents', 'Desktop', 'Downloads', 'Pictures', 'Movies', 'Music', '.ssh', 'Library/Mobile Documents', 'Library/Mobile Documents/com~apple~CloudDocs'))

def custom():
    """Your own extra rules in scope.md. They can only make Bub stricter."""
    out = []
    try:
        for l in open(RULES):
            m = re.match(r'\s*(ask|never|private)\s*:\s*(.+?)\s*$', l)
            if m: out.append((m[1], m[2]))
    except OSError: pass
    return out

def judge(cmd, risks=(), cwd='.'):
    """(level, why, what to do instead)"""
    cwd = os.path.abspath(cwd); flat = cmd.replace('\\\n', ' ')
    for rx, why, instead in NEVER:
        if re.search(rx, flat, re.I | re.S): return 'never', why, instead
    if re.search(SECRET, flat): return 'never', 'it touches passwords or private keys', 'Do this one yourself.'
    if re.search(r'(?:terminal-helper|bub-cli)[\w-]*/\S*\.(?:py|zsh|txt)|\bscope\.(?:py|md)|' + re.escape(HERE), flat) and not (split(cmd) and all(reads(w) for w, _ in split(cmd))): return 'never', 'it would change my own rules', 'Edit that file yourself.'
    here = cwd
    m = re.match(r"\(?\s*cd ((?:~/)?(?:'[^']*'|\"[^\"]*\"|[^\s;&|()]+))\s*&&", cmd)
    if m:
        try: here = os.path.join(cwd, os.path.expanduser(shlex.split(m[1])[0]))
        except (ValueError, IndexError): pass
    parts = split(cmd)
    try: loose = parts if parts is not None else [(x, '') for x in (shlex.split(y) for y in re.split(r'[;&|()\n]+', cmd)) if x]
    except ValueError: loose = []
    for w, _ in loose:
        while w and (w[0] in ('sudo', 'command', 'nohup', 'time', 'env', 'xargs', 'then', 'do', 'exec') or re.match(r'\w+=', w[0]) or len(w) > 1 and w[0].startswith('-')): w = w[1:]
        if not w: continue
        p = os.path.basename(w[0]); t = targets(w)
        if p in ('rm', 'rmdir', 'srm', 'unlink') and any(wide(x, here) or x.endswith('*') and '/' not in x.rsplit('/', 1)[-1].strip('.*') and not x.rsplit('/', 1)[-1].strip('.*') and wide(x.rsplit('/', 1)[0] if '/' in x else '.', here) and not re.search(r'(?i)downloads/\.?\*$', x) for x in t): return 'never', 'it deletes your home folder, a main folder or part of macOS', 'Tell me the exact files or folder you mean.'
        if p == 'mv' and any(wide(x, here) for x in t[:-1]): return 'never', 'it moves your home folder, a main folder or part of macOS', 'Tell me the exact files or folder you mean.'
        if p in ('chmod', 'chown', 'chflags', 'chgrp') and any(re.match(r'-\w*R', x) for x in w) and any(wide(x, here) for x in t[1:]): return 'never', 'it changes permissions on a main folder and can break your Mac', 'Tell me the one file that has the problem.'
        if p == 'find' and re.search(r'-delete|-exec\s+(sudo\s+)?(rm|mv|chmod|chown|chflags)\b', ' '.join(w)) and t and not any(x in w for x in ('-name', '-iname', '-path', '-mtime', '-size', '-empty', '-regex', '-newer', '-mmin', '-iregex')) and wide(t[0], here): return 'never', 'it changes everything in a main folder', 'Tell me which files you mean.'
    level, why = 'change', ''
    if re.search(r'(?i)osascript.*empty.*trash|\brm\b.*\.Trash', flat): return 'risky', 'it deletes everything in the Trash for good', ''
    if parts and all(reads(w) for w, j in parts): level = 'look'
    elif parts and len(parts) > 1 and cmd.startswith('(cd ') and parts[0][0][0] == 'cd' and all(reads(w) for w, _ in parts[1:]): level = 'look'
    elif parts and len(parts) == 1 and parts[0][0][0] == 'cd' and len(parts[0][0]) <= 2: level = 'go'
    elif parts and parts[0][0][0] == 'history' and all(re.fullmatch(r'-?\d+', x) for x in parts[0][0][1:]) and all(reads(w) for w, _ in parts[1:]): level = 'go'  # only your own shell has these
    elif re.fullmatch(r'(sdk use \w+|nvm use) [\w.+-]+', cmd): level = 'go'  # only changes the tab you are in
    elif parts and len(parts) == 1 and parts[0][0] in (['alias'], ['jobs'], ['dirs']): level = 'go'
    elif parts and len(parts) == 1 and parts[0][0][0] == 'open' and len(parts[0][0]) == 2 and os.path.isdir(os.path.join(here, os.path.expanduser(parts[0][0][1]))) and not re.search(r'\.\w+/?$', parts[0][0][1]): level = 'go'  # a folder, in Finder
    hard = [r for r in risks if r not in ('may overwrite a file', 'stops programs', 'edits files directly')]
    if level == 'change' and hard: level, why = 'risky', ', '.join(hard)
    for kind, text in custom():
        if text.lower() in flat.lower():
            if kind in ('never', 'private'): return 'never', f'your own rule says so ({kind}: {text})', ''
            if level in ('look', 'go'): level, why = 'change', f'your own rule says to ask ({text})'
    return level, why, ''

def profile():
    """The macOS sandbox for looks: nothing can be written, no internet, no passwords or keys."""
    q = lambda s: s.replace('\\', '\\\\').replace('"', '\\"'); h = re.escape(os.path.realpath(HOME))
    deny = [f'^{h}/\\.ssh/id_[^.]*$', f'^{h}/\\.ssh/.*\\.pem$', f'^{h}/Library/Keychains/', f'^{h}/\\.aws/credentials$', f'^{h}/\\.netrc$', f'^{h}/\\.gnupg/', f'^{h}/\\.config/gh/hosts\\.yml$', f'^{h}/\\.git-credentials$', f'^{h}/\\.npmrc$', f'^{h}/\\.pypirc$', f'^{h}/\\.cache/huggingface/(token|stored_tokens)$', '/Login Data$']
    mine = ' '.join(f'(subpath "{q(os.path.realpath(os.path.expanduser(t)))}")' for k, t in custom() if k == 'private' and t.startswith(('/', '~')))
    return ('(version 1)(allow default)(deny file-write*)(allow file-write* (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper"))(deny network*)(deny signal (target others))'
            '(deny file-read-data ' + ' '.join(f'(regex #"{x}")' for x in deny) + f' {mine})(deny process-exec (regex #"/(sudo|osascript|open|pbcopy|curl|nc|ssh|launchctl_)$"))'
            '(allow process-exec (literal "/bin/ps") (literal "/usr/bin/top") (with no-sandbox))')
