"""Read-only look at what a risky command would touch. Nothing here changes anything, and no shell runs your text."""
import glob, os, re, shlex, subprocess

def out(args, cwd):
    args = ['/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny file-write*)(allow file-write* (literal "/dev/null"))'] + args  # cannot write anything
    try: p = subprocess.run(args, cwd=cwd, env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'), capture_output=True, text=True, timeout=6, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired): return None
    return p.stdout if p.returncode == 0 else None

def size(paths):
    n = total = 0
    for p in paths:
        if os.path.isdir(p) and not os.path.islink(p):
            for d, _, fs in os.walk(p):
                for f in fs:
                    n += 1
                    try: total += os.lstat(os.path.join(d, f)).st_size
                    except OSError: pass
                if n > 50000: return n, total
        elif os.path.lexists(p): n += 1; total += os.lstat(p).st_size
    return n, total

def human(b):
    for u in ('bytes', 'KB', 'MB', 'GB'):
        if b < 1000 or u == 'GB': return f'{b:.0f} {u}' if u == 'bytes' else f'{b:.1f} {u}'
        b /= 1000

def listing(verb, names, cwd, note=''):
    n, b = size([os.path.join(cwd, x) for x in names])
    head = f'{verb} {n} file{"s" * (n != 1)} ({human(b)}){note}:'
    return [head] + ['  ' + x for x in names[:5]] + ([f'  ... and {len(names) - 5} more'] if len(names) > 5 else [])

def expand(args, cwd):
    res = []
    for a in args:
        a = os.path.expanduser(a)
        if re.search(r'[*?\[]', a): res += sorted(os.path.relpath(x, cwd) if not a.startswith('/') else x for x in glob.glob(os.path.join(cwd, a)))
        else: res.append(a)
    return res

def one(cmd, cwd):
    """Returns (lines, count) for one command. count is how many things it would delete, or None."""
    m = re.fullmatch(r"\(cd ((?:~/)?(?:'[^']*'|[^\s'&;|()]+)) && (.*)\)", cmd, re.S)
    if m: cwd = os.path.join(cwd, os.path.expanduser(shlex.split(m[1])[0])); cmd = m[2]
    if not os.path.isdir(cwd): return [], None
    m = re.fullmatch(r'lsof -tiTCP:(\d+) -sTCP:LISTEN \| xargs kill(?: -9)?', cmd)
    if m:
        o = out(['lsof', '-nP', f'-iTCP:{m[1]}', '-sTCP:LISTEN'], cwd)
        progs = sorted({' '.join(l.split()[:2]) for l in (o or '').split('\n')[1:] if l})
        return ([f'Stops: {", ".join(progs)} (name, process id)'] if progs else [f'Nothing is using port {m[1]} right now']), None
    m = re.search(r'(?<![>&\d])>(?!>)\s*(\S+|\'[^\']*\')\s*$', cmd)
    if m and '&&' not in cmd and '/dev/' not in m[1]:
        f = os.path.join(cwd, os.path.expanduser(m[1].strip("'")))
        if os.path.isfile(f) and os.path.getsize(f): return [f'Replaces everything in {m[1]} ({human(os.path.getsize(f))} now)'], None
        return [], None
    if re.search(r'[|;&`\n]|\$\(', re.sub(r"'[^']*'|\\;", '', cmd)): return [], None  # only simple commands from here
    try: a = shlex.split(cmd)
    except ValueError: return [], None
    if not a: return [], None
    if a[0] == 'find':
        if '-delete' in a: a.remove('-delete')
        elif '-exec' in a and a[a.index('-exec') + 1] == 'rm': a = a[:a.index('-exec')]
        else: return [], None
        if any(x.startswith(('-exec', '-ok', '-fprint', '-fls', '-delete')) for x in a): return [], None
        o = out(a + ['-print'], cwd)
        if o is None: return [], None
        names = [x for x in o.split('\n') if x]
        return (listing('Deletes for good', names, cwd) if names else ['Nothing matches, so nothing would be deleted']), len(names)
    if a[0] in ('rm', 'mv', 'cp'):
        args = expand([x for x in a[1:] if not x.startswith('-')], cwd)
        trash = a[0] == 'mv' and args and args[-1].rstrip('/') == os.path.expanduser('~/.Trash')
        if a[0] != 'rm':
            if not trash and not re.search(r'[*?]', cmd): return [], None
            args = args[:-1]
        there = [x for x in args if os.path.lexists(os.path.join(cwd, x))]; gone = [x for x in args if x not in there]
        verb = 'Deletes for good' if a[0] == 'rm' else 'Moves to the Trash' if trash else 'Moves' if a[0] == 'mv' else 'Copies'
        lines = listing(verb, there, cwd) if there else []
        lines += [f'Not found here: {x}' for x in gone] or ([] if there else ['Nothing matches'])
        return lines, len(there) if a[0] == 'rm' or trash else None
    if a[0] == 'sed' and '-i' in a:
        files = expand(a[a.index('-i') + 3:], cwd); script = a[a.index('-i') + 2]; hits = []
        if not re.fullmatch(r's/(?:[^/\\\n]|\\.)*/(?:[^/\\\n]|\\.)*/[gI]*|/(?:[^/\\\n]|\\.)*/d|(?:\d+|\$)d', script): return [], None
        for f in files[:200]:
            new = out(['sed', script, f], cwd)
            try: old = open(os.path.join(cwd, f), errors='replace').read()
            except OSError: continue
            if new is not None:
                if new.count('\n') != old.count('\n'): n = abs(old.count('\n') - new.count('\n')); what = 'removed'
                else: n = sum(x != y for x, y in zip(old.split('\n'), new.split('\n'))); what = 'changed'
                if n: hits.append(f'  {f}: {n} line{"s" * (n != 1)} {what}')
        return ([f'Edits {len(hits)} file{"s" * (len(hits) != 1)}:'] + hits[:5] + ([f'  ... and {len(hits) - 5} more'] if len(hits) > 5 else [])) if hits else ['Nothing matches, so nothing would change'], None
    if a[0] == 'git':
        g = lambda *x: (out(['git', '-c', 'core.fsmonitor=false', *x], cwd) or '').strip('\n').split('\n')
        s = ' '.join(a[1:])
        if re.match(r'(reset .*--hard|stash push)', s):
            f = [x for x in g('status', '--short') if x]; verb = 'Puts aside (git stash pop brings them back)' if 'stash' in s else 'Throws away for good'
            return ([f'{verb}: changes in {len(f)} file{"s" * (len(f) != 1)}:'] + ['  ' + x for x in f[:5]]) if f else ['There are no uncommitted changes'], None
        if s.startswith('restore') and '--staged' not in s and '--source' not in s:
            f = [x for x in g('diff', '--stat', '--', *[x for x in a[2:] if x != '--']) if x]
            return (['Throws away these edits for good:'] + ['  ' + x.strip() for x in f[:5]]) if f else ['That file has no edits to throw away'], None
        if s.startswith('clean'):
            f = [x.replace('Would remove ', '') for x in g('clean', '-n', *[x for x in a[2:] if x != '-f' and x != '--force']) if x]
            return listing('Deletes for good', f, cwd) if f else ['Nothing to delete'], len(f)
        m = re.match(r'branch (?:-[dD]|--delete) (\S+)$', s)
        if m:
            f = [x for x in g('log', '--oneline', '-n', '20', m[1], '--not', '--exclude=' + m[1], '--branches', '--remotes') if x]
            return ([f'{len(f)} commit{"s" * (len(f) != 1)} exist only on {m[1]}:'] + ['  ' + x for x in f[:5]]) if f else [f'Every commit on {m[1]} is also on another branch'], None
        m = re.match(r'push (\S+) --delete (\S+)$', s)
        if m: return [f'Deletes {m[2]} on the remote ({m[1]}), for everyone who uses it'], None
    return [], None

def preview(cmds, cwd='.'):
    """Previews for a list of commands, following "cd" as it goes. Later steps are shown as things are now."""
    cwd = os.path.abspath(cwd); res = []
    for c in cmds:
        try: res.append(one(c, cwd))
        except Exception: res.append(([], None))
        m = re.fullmatch(r"cd ((?:~/)?(?:'[^']*'|[^\s'&;|()]+))", c)
        if m: cwd = os.path.join(cwd, os.path.expanduser(shlex.split(m[1])[0]))
    return res
