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
# How bad can it get? 0 only looks, 1 makes something new, 2 moves or renames, 3 installs or sets, 4 stops or changes one thing,
# 5 replaces something, 6 deletes for good, 7 loses a lot of work, 8 hits others or your safety, 9 hits everything you have, 10 always harmful.
# Each line: the command, its grade, exactly what happens, whether it can be undone, and a safer way.
GRADES = [
    (r':\(\)\s*\{', 10, 'it freezes the Mac and does nothing else', '', ''),
    (r'\bkill\b(\s+-\S+)*\s+(--\s+)?-1\b(?!\s*\d)|\b(pkill|killall)\b(\s+-(?!u)\S+)*\s+-u\s+\S+\s*$|\bpgrep\s+-v\b.*\bkill\b', 9, 'closes every app and program you have open, all at once', 'No. Everything you have not saved is lost, and you may be logged out.', 'Close one app instead, for example: killall Safari'),
    (r'\bkillall\b(\s+-\S+)*\s+(launchd|loginwindow|WindowServer)\b', 9, 'logs you out at once and closes every app', 'No. Everything you have not saved is lost.', 'Log out from the Apple menu, which asks you to save first.'),
    (r'\b(mkfs\S*|newfs\S*|fdisk|gpt)\b|\bdiskutil\s+(erase|partition|zero|random|secureErase|reformat)|\bdiskutil\s+(apfs|cs|coreStorage)\s+(delete|erase)|\bdd\b.*\bof=/dev/(?!null)|>\s*/dev/r?disk', 9, 'erases everything on that disk or USB stick', 'No.', 'Make sure it is the right disk first: diskutil list'),
    # Owner, 30 December 2026: "no breaking MAC protection please". Always refused, also after a yes. Looking at the state and turning a protection on are not meant here.
    (r'\bcsrutil\s+(disable|enable\s+--(without|no-internal)|authenticated-root\s+disable)|\bspctl\b.*disable|\bsocketfilterfw\b.*\boff\b|\bpfctl\b.*\s-\w*d|\bfdesetup\s+(disable|remove)|\bdiskutil\s+(apfs|cs|coreStorage)\s+decrypt|\bnvram\b.*boot-args=|\bbputil\b(?!\s+(-d|--display\S*)\b)|com\.apple\.alf\b.*\bglobalstate\b.*\b0\b|\bpwpolicy\b(?!.*\s-?-?get)|NOPASSWD|\blaunchctl\s+(bootout|unload|disable|remove|kill|stop)\b.*(XProtect|syspolicyd|tccd|\.alf\b|endpointsecurity)|LSQuarantine\b.*\b(NO|false|0)\b|GKAutoRearm\b.*\b(NO|false|0)\b|(ConfigDataInstall|CriticalUpdateInstall)\b.*\b(NO|false|0)\b|\baskForPassword\b.*\b(NO|false|0)\b|\bsysadminctl\b.*-screenLock\s+off|\bsqlite3?\b.*TCC\.db.*\b(insert|update|delete|replace|drop)\b', 10, 'turns off or gets around a protection of your Mac', '', ''),
    (r'\bxattr\b(?=.*\s-\w*[dc]).*(com\.apple\.quarantine|\.app\b|/Applications|\s-\w*c\w*\s)|\bspctl\b.*--(add|enable\s+--label)|\bcodesign\b.*--remove-signature', 10, 'makes macOS stop checking this app, even if it is harmful', '', 'To only check it: spctl -a -vv, then the app'),
    (r'\btccutil\s+reset', 8, 'takes back the permissions you gave to apps, so they have to ask you again', 'Only by giving them again.', ''),
    (r'\bsecurity\s+(-\S+\s+)*(find-\S*password|dump-keychain|export|unlock-keychain|delete-keychain)|@SECRET@', 8, 'shows or changes your saved passwords or private keys. Anyone who sees your screen can read them', 'Not once somebody has seen them.', 'Use the Passwords app.'),
    (r'\b(curl|wget|fetch)\b.*\|\s*(sudo\s+)?(/\S+/)?(sh|bash|zsh|python3?|perl|ruby|node|osascript)\b|\b(sh|bash|zsh|source|eval|\.)\b.*(<\(|\$\(|`)\s*(curl|wget)', 8, 'runs a script from the internet that you have not seen. It can do anything you can do', 'No.', 'Download it, read it, then run it. Only skip that for a site you really trust.'),
    (r'\b(base64|xxd)\b.*\|\s*(sudo\s+)?(sh|bash|zsh|python3?)\b', 9, 'runs a hidden script. You cannot see what it does', 'No.', 'Look at it first: leave out the last part, after the |'),
    (r'\blaunchctl\s+(bootout|unload|disable|remove|kill|stop)\b.*(com\.apple\.|/System/Library/)', 8, 'switches off a part of macOS itself, and something may stop working', 'Yes, by switching it on again or restarting.', ''),
    (r'\b(shutdown|reboot|halt)\b|osascript\b.*\b(shut down|restart|log out)\b', 6, 'switches the Mac off, restarts it or logs you out', 'No. Save your work first.', ''),
    (r'\bdocker\s+(system|image|volume|container|builder)\s+prune\b.*(\s-\w*a|--all|--volumes)', 7, 'deletes everything Docker is not using right now, also images and data you may want later', 'No.', 'Leave out -a to delete only the leftovers.'),
    (r'(?<!worktree )\bprune\b(?!.*-exec)', 6, 'deletes what is not used right now', 'No.', ''),
    (r'\bgit\b.*\bworktree\s+remove\b.*(\s-\w*f\b|--force)', 7, 'deletes that second folder with everything unsaved in it', 'No.', 'Look first: git status in that folder'),
    (r'\bgit\b.*\bworktree\s+remove\b', 5, 'deletes that second folder, also files git ignores', 'The branch and its commits stay, ignored files are gone.', ''),
    (r'osascript.*empty.*trash|\brm\b.*\.Trash', 6, 'empties the Trash for good', 'No.', ''),
    (r'reset\b.*--hard', 7, 'throws away every change you have not committed', 'No.', 'Keep them for later instead: git stash -u'),
    (r'\bgit\s+clean\b(?!.*(\s-\w*n|--dry-run))', 7, 'deletes the files git does not know yet', 'No.', 'See the list first: git clean -nd'),
    (r'\bgit\s+push\b.*(\s-f\b|--force(?!-with)|--delete)', 8, 'replaces or deletes work on the server, also for the other people who use it', 'Only if somebody still has the old version.', ''),
    (r'\bgit\s+stash\s+(drop|clear)', 6, 'deletes work you had put aside', 'No.', ''), (r'\bgit\s+branch\b.*(\s-D|--force)', 6, 'deletes a branch even if its work is not merged', 'Hardly.', 'Use -d, which refuses when work would be lost.'),
    (r'\bgit\s+checkout\s+(--|HEAD\b|\S*\.)|\bgit\s+restore\b(?!.*--staged)', 6, 'throws away the changes you made in those files', 'No.', ''),
    (r'\b(terraform|kubectl)\b.*\b(destroy|delete|apply|undo|scale|restart)\b', 8, 'changes or deletes running systems that others may use', 'Not always.', ''),
    (r'\b(rm|srm|unlink)\b|(?<!-empty )-delete\b', 6, 'deletes @WHAT@ for good. It does not go to the Trash', 'No.', 'Say "move to the trash" to be able to get it back.'),
    (r'\b(dd|shred|truncate)\b', 6, 'overwrites @WHAT@', 'No.', ''),
    (r'\bsudo\b', 5, 'changes the whole Mac, not only your account', 'It depends on the command.', ''),
    (r'\b(killall|pkill)\b(?:\s+-\S+)*\s+[\'"]?([\w .-]+)', 4, 'closes @APP@. What you have not saved in it is lost', '', ''), (r'\bkill\b(\s+-\S+)*\s+\d+', 4, 'stops that program. What you have not saved in it is lost', '', ''),
    (r'\b(sed|perl)\b.*\s-i', 4, 'changes the file itself, without keeping the old version', '', ''),
    (r'\bcrontab\s+-r\b', 7, 'deletes all your scheduled jobs', 'No.', 'Save them first: crontab -l > my-jobs.txt'),
    (r'\bgit\s+push\b(?!.*(--dry-run|-n\b))', 4, 'sends your work to the server, where others can see it', '', ''),
    (r'\b(brew|npm|pip3?|gem|cargo|mas)\s+(\S+\s+)?(uninstall|remove|rm)\b', 4, 'removes that program and maybe its settings', '', ''),
    (r'\b(chmod|chown|chflags|chgrp)\b', 4, 'changes who can open or change these files', '', ''),
    (r'\b(launchctl|crontab|systemsetup|scutil\s+--set|networksetup\s+-set|pmset\s+-?[a-z]+\s+\w)', 4, 'changes how your Mac works from now on', '', ''),
    (r'\bdefaults\s+(write|delete)\b', 3, 'changes a setting. You can set it back', '', ''), (r'\b(brew|npm|pip3?|gem|cargo|mas|uv|yarn|softwareupdate)\s+(\S+\s+)?(install|upgrade|update|add|-i\w*)\b', 3, 'installs or updates programs on this Mac', '', ''),
]
SYSTEMDIR = re.compile(r'^(/|/Users|/(System|bin|sbin|usr(?!/local)|etc|dev|private|var|cores|Library|Applications)(/.*)?)$')
def ruin(path, cwd):
    """10 for your whole home folder or a part of macOS, 9 for one of your main folders, 0 for the rest."""
    if not wide(path, cwd): return 0
    p = re.sub(r'(^|/)\.?\*$', '', path.replace('$HOME', '~').replace('${HOME}', '~')) or ('/' if path.startswith('/') else '.'); full = os.path.normpath(os.path.join(cwd, os.path.expanduser(p)))
    return 10 if full in (HOME, os.path.realpath(HOME), HOME + '/Library', os.path.dirname(HERE), '//') or SYSTEMDIR.match(full) else 9
_boot = None
def startup():
    """The disks this Mac runs from. Those are never erased."""
    global _boot
    if _boot is None:
        _boot = {'disk0'}
        try:
            import plistlib, subprocess
            d = plistlib.loads(subprocess.run(['/usr/sbin/diskutil', 'info', '-plist', '/'], capture_output=True, timeout=8).stdout); _boot |= {d.get('ParentWholeDisk', 'disk0')} | {re.match(r'disk\d+', x['APFSPhysicalStore'])[0] for x in d.get('APFSPhysicalStores', [])}
        except Exception: _boot |= {'disk1', 'disk3'}
    return _boot
def named(flat):
    """The files a deleting command names, short enough to read."""
    m = re.search(r'\b(?:rm|srm|unlink|shred|truncate)\b((?:\s+-\S+)*)\s+([^|;&]+)', flat); x = m[2].strip() if m and '{}' not in m[2] and 'xargs' not in flat else ''
    return x if 0 < len(x) < 60 and not re.search(r'[{}()"`]', x) else 'everything it finds'
def small(cmd):
    """The grade of a change that no line above describes."""
    w = [x[0] for x, _ in split(cmd) or [] if x]; w = [os.path.basename(x) for x in w if x not in ('cd', 'sudo', 'echo', 'printf', 'cat', 'find', 'grep', 'sort', 'ls')]
    if all(x in ('mkdir', 'touch', 'tee', 'curl', 'wget', 'zip', 'tar', 'unzip', 'gzip', 'ditto', 'cp', 'ln', 'open', 'say', 'split', 'mktemp', 'ffmpeg', 'magick', 'sips', 'pandoc') for x in w): return 1
    return 2 if all(x in ('mkdir', 'touch', 'cp', 'mv', 'ln', 'git', 'zip', 'tar', 'unzip', 'open', 'xargs', 'rename', 'rsync') for x in w) else 3
def grade(cmd, risks=(), cwd='.'):
    """(0 to 10, what it does, can it be undone, a safer way). The highest one counts."""
    cwd = os.path.abspath(cwd); flat = cmd.replace('\\\n', ' '); best = (0, '', '', '')
    level = _plain(cmd, cwd); base = 0 if level in ('look', 'go') else small(cmd)
    if re.search(r'(?:terminal-helper|bub-cli)[\w-]*/\S*\.(?:py|zsh|txt)|\bscope\.(?:py|md)|' + re.escape(HERE), flat) and level != 'look': return 10, 'it changes my own safety rules', '', 'Edit that file yourself, then you know what changed.'
    here = cwd; m = re.match(r"\(?\s*cd ((?:~/)?(?:'[^']*'|\"[^\"]*\"|[^\s;&|()]+))\s*&&", cmd)
    if m:
        try: here = os.path.join(cwd, os.path.expanduser(shlex.split(m[1])[0]))
        except (ValueError, IndexError): pass
    parts = split(cmd)
    try: loose = parts if parts is not None else [(x, '') for x in (shlex.split(y) for y in re.split(r'[;&|()\n]+', cmd)) if x]
    except ValueError: loose = []
    for w, _ in loose:
        while w and (w[0] in ('sudo', 'command', 'nohup', 'time', 'env', 'xargs', 'then', 'do', 'exec') or re.match(r'\w+=', w[0]) or len(w) > 1 and w[0].startswith('-')): w = w[1:]
        if not w: continue
        p = os.path.basename(w[0]); t = targets(w); bad = 0
        spread = lambda x: x.endswith('*') and not x.rsplit('/', 1)[-1].strip('.*')
        inside = lambda x: max(ruin(x, here), ruin(x.rsplit('/', 1)[0] if '/' in x else '.', here) if spread(x) and not re.search(r'(?i)downloads/\.?\*$', x) else 0)
        if p in ('rm', 'rmdir', 'srm', 'unlink'): bad = max([inside(x) for x in t] or [0]); what = 'deletes'
        elif p == 'mv': bad = max([inside(x) for x in t[:-1]] or [0]); what = 'moves away'
        elif p in ('chmod', 'chown', 'chflags', 'chgrp') and any(re.match(r'-\w*R', x) for x in w): bad = max([inside(x) for x in t[1:]] or [0]); what = 'changes who can open'
        elif p == 'find' and re.search(r'-delete|-exec\s+(sudo\s+)?(rm|mv|chmod|chown|chflags)\b', ' '.join(w)) and t and not any(x in w for x in ('-name', '-iname', '-path', '-mtime', '-size', '-empty', '-regex', '-newer', '-mmin', '-iregex')): bad = inside(t[0]); what = 'changes or deletes'
        if bad == 10: return 10, f'it {what} your whole home folder or a part of macOS', '', 'Tell me exactly which files or folder you mean.'
        if bad == 9 and best[0] < 9: best = (9 if what in ('deletes', 'changes or deletes') else 8, f'{what} everything in one of your main folders', 'No.' if what == 'deletes' else 'Hardly.', 'Name only the files you mean, or move them to the Trash.')
    for rx, g, what, undo, safer in GRADES:
        m = re.search(rx.replace('@SECRET@', SECRET), flat, re.I | re.S)
        if not m or g <= best[0] or level == 'look' and g < 8: continue
        if 'erases everything' in what:
            d = set(re.findall(r'\br?(disk\d+)', flat))
            if d & startup() or re.search(r'\s(/|/Volumes/Macintosh HD|"?Macintosh HD"?)(\s|$)', flat): return 10, 'it erases the disk your Mac runs from', '', 'To start fresh, use Erase All Content and Settings in System Settings.'
        what = what.replace('@WHAT@', named(flat)).replace('@APP@', next((x.strip() for x in reversed(m.groups() or ()) if x), 'that app'))
        if g == 6 and 'deletes' in what and (what.startswith('deletes everything it finds') or re.search(r'\brm\s+(-\S+\s+)*-\w*[rR]|\*', flat)): g = 7  # a whole folder or an unknown number of files
        best = (g, what, undo, safer)
    if best[0] < 5:  # writing over a file that is already there
        for f in re.findall(r"(?<![0-9&>])>(?![>&(])\s*('[^']+'|\"[^\"]+\"|[^\s;|&)]+)", re.sub(r"(?:awk|sed|perl|jq)\s+(?:-\S+\s+)*'[^']*'", 'x', flat)):
            f = f.strip('\'"'); q = os.path.join(here, os.path.expanduser(f))
            if not f.startswith('/dev/') and os.path.isfile(q) and os.path.getsize(q): best = (5, f'replaces everything that is in {f} now', 'No.', 'Use >> to add to the end instead.')
    return best if best[0] >= base and best[1] else (base, '', '', '')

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

def _plain(cmd, cwd):
    """look, go or change, from the command alone."""
    here = cwd; flat = cmd.replace('\\\n', ' '); parts = split(cmd)
    level = 'change'
    if parts and all(reads(w) for w, j in parts): level = 'look'
    elif parts and len(parts) > 1 and cmd.startswith('(cd ') and parts[0][0][0] == 'cd' and all(reads(w) for w, _ in parts[1:]): level = 'look'
    elif parts and len(parts) == 1 and parts[0][0][0] == 'cd' and len(parts[0][0]) <= 2: level = 'go'
    elif parts and parts[0][0][0] == 'history' and all(re.fullmatch(r'-?\d+', x) for x in parts[0][0][1:]) and all(reads(w) for w, _ in parts[1:]): level = 'go'  # only your own shell has these
    elif re.fullmatch(r'(sdk use \w+|nvm use) [\w.+-]+', cmd): level = 'go'  # only changes the tab you are in
    elif parts and len(parts) == 1 and parts[0][0] in (['alias'], ['jobs'], ['dirs']): level = 'go'
    elif parts and len(parts) == 1 and parts[0][0][0] == 'open' and len(parts[0][0]) == 2 and os.path.isdir(os.path.join(here, os.path.expanduser(parts[0][0][1]))) and not re.search(r'\.\w+/?$', parts[0][0][1]): level = 'go'  # a folder, in Finder
    return level
def judge(cmd, risks=(), cwd='.'):
    """(level, why, what to do instead): 0 looks, 1 to 4 need y, 5 to 9 need the word yes, 10 is refused."""
    g, what, undo, safer = grade(cmd, risks, cwd); flat = cmd.replace('\\\n', ' '); level = ('go' if _plain(cmd, os.path.abspath(cwd)) == 'go' else 'look') if g == 0 else 'change' if g < 5 else 'risky' if g < 10 else 'never'
    for kind, text in custom():
        if text.lower() in flat.lower():
            if kind in ('never', 'private'): return 'never', f'your own rule says so ({kind}: {text})', ''
            if level in ('look', 'go'): level, what = 'change', f'your own rule says to ask ({text})'
    return level, what, safer

def profile():
    """The macOS sandbox for looks: nothing can be written, no internet, no passwords or keys."""
    q = lambda s: s.replace('\\', '\\\\').replace('"', '\\"'); h = re.escape(os.path.realpath(HOME))
    deny = [f'^{h}/\\.ssh/id_[^.]*$', f'^{h}/\\.ssh/.*\\.pem$', f'^{h}/Library/Keychains/', f'^{h}/\\.aws/credentials$', f'^{h}/\\.netrc$', f'^{h}/\\.gnupg/', f'^{h}/\\.config/gh/hosts\\.yml$', f'^{h}/\\.git-credentials$', f'^{h}/\\.npmrc$', f'^{h}/\\.pypirc$', f'^{h}/\\.cache/huggingface/(token|stored_tokens)$', '/Login Data$']
    mine = ' '.join(f'(subpath "{q(os.path.realpath(os.path.expanduser(t)))}")' for k, t in custom() if k == 'private' and t.startswith(('/', '~')))
    return ('(version 1)(allow default)(deny file-write*)(allow file-write* (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper"))(deny network*)(deny signal (target others))'
            '(deny file-read-data ' + ' '.join(f'(regex #"{x}")' for x in deny) + f' {mine})(deny process-exec (regex #"/(sudo|osascript|open|pbcopy|curl|nc|ssh|launchctl_)$"))'
            '(allow process-exec (literal "/bin/ps") (literal "/usr/bin/top") (with no-sandbox))')
