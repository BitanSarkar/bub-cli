"""Before anything runs: does every option and every subcommand of a command really exist on this Mac? The exact help of manual6 decides. Silent when it cannot be sure."""
import functools, re, shlex, shutil, sys
import manual6 as M
BUILT = set('cd echo export for do done if then fi while read test alias source eval exec printf type set unset pwd history jobs kill wait trap time [ [[ { } ( ) case esac function return local ulimit umask unalias unset command which whence clear'.split())
def segments(c):
    """The single commands with their words, quotes respected. [] when it cannot be read safely."""
    c = re.sub(r'\$\(|`|<\(', ' ; ', c)  # what runs inside $( ) is a command of its own
    try: L = shlex.shlex(c, posix=True, punctuation_chars='|&;()<>'); L.whitespace_split = True; L.commenters = ''; W = list(L)
    except ValueError: return []
    out = [[]]; skip = False
    for w in W:
        if re.fullmatch(r'[|&;()]+', w): out.append([]); continue
        if re.fullmatch(r'[<>&\d]*[<>]+[<>&\d]*', w): skip = True; continue
        if skip: skip = False; continue
        out[-1].append(w)
    return [w for w in out if w]
@functools.lru_cache(600)
def levels(words):
    """The help of the deepest level and of all levels above it."""
    n, t = M.manual_of(words); up = []; k = n.split()
    for i in range(len(k) - 1, 0, -1): u = M.manual_of(tuple(k[:i])); up.append(u[1])
    if len(k) == 1 and len(t) < 6000: t += '\n' + M.helped((words[0],), '--help')
    return n, t, '\n'.join(up)
def lists_commands(t):
    """Does this help really list subcommands? A heading and at least five lines that start with one word."""
    m = re.search(r'(?im)^\s*(?:available |management |common |basic |core )*(?:sub)?(?:commands|services)\W*$', t)
    return bool(m) and len(re.findall(r'(?m)^\s+(?:[+*o•]\s+)?[a-z][\w-]+(?:\s{2,}\S.*|\s*)$', t[m.end():m.end() + 4000])) >= 5
def missing(c):
    """What does not exist, in one short sentence, or ''."""
    if not c or c.startswith('ASK'): return ''
    for w in segments(c):
        while w and (re.match(r'^\w+=', w[0]) or w[0] in ('sudo', 'time', 'nohup', 'env', 'command', 'xargs', 'do', 'then')): w = w[1:]
        if not w: continue
        t = w[0]
        if t in BUILT or '/' in t or '$' in t or not re.fullmatch(r'[\w.+-]+', t): continue
        if not shutil.which(t): continue  # not installed is another question
        P = M.parts(' '.join(shlex.quote(x) if re.search(r'\s', x) else x for x in w)); words = P[0] if P else (t,)
        n, text, up = levels(words); all_ = text + '\n' + up
        if len(all_) < 700: continue
        k = n.split()
        if len(words) > len(k) and k[0] != 'git' and lists_commands(text):
            x = words[len(k)]; known = re.search(rf'(?<![\w-]){re.escape(x)}(?![\w-])', all_)
            if not known and len(k) >= 2: return f'{n} has no command {x}'
            if not known and w.index(x) == len(k) and re.search(r'(?i)available services|^\s{2,}[a-z-]+\s{2,}\w', all_, re.M) : return f'{n} has no command {x}'
        for o in w[1:]:
            if o in ('--', '-'): break
            if not re.fullmatch(r'--?[A-Za-z][\w-]*(=.*)?', o, re.S): continue
            if re.fullmatch(r'-(SIG)?[A-Z]{2,}\d?', o) and t in ('kill', 'pkill', 'killall'): continue  # a signal
            o = o.split('=')[0]; short = not o.startswith('--')
            if re.search(rf'(?<![\w-]){re.escape(o)}(?![\w-])', all_): continue
            if not short:
                b = re.sub(r'^--(no-)?', '', o)
                if re.search(rf'--\[no-\]{re.escape(b)}(?![\w-])', all_) or t in ('aws',) and o in ('--query', '--output', '--region', '--profile') : continue
                return f'{n} has no option {o}'
            if len(o) > 2 and re.search(rf'(?m)^\s*-{re.escape(o[1:])}\b', all_): continue
            bad = [z for z in o[1:] if not re.search(rf'(?<![\w-])-\w*{re.escape(z)}|\[-[^\]\s]*{re.escape(z)}', all_)]
            if t in ('find', 'ffmpeg', 'ffprobe', 'magick', 'convert', 'openssl', 'java', 'exiftool', 'osascript') or re.search(r'\d', o): continue  # long options with one dash
            if bad: return f'{n} has no option -{bad[0]}'
    return ''
