"""Checks AWS commands against the list that the aws program itself brings along. Offline: your account is never asked."""
import datetime, functools, glob, json, os, re, shlex, shutil, subprocess
ALIAS = {'deploy': 'codedeploy', 'configservice': 'config', 's3api': 's3'}; OWN = {'s3', 'configure', 'ddb', 'history', 'login', 'logout', 'help', 'cli-dev'}
flat = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
kebab = lambda n: re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '-', re.sub(r'(?<=[A-Z])(?=[A-Z][a-z])', '-', n)).lower()
@functools.lru_cache(None)
def data():
    at = shutil.which('aws'); root = os.path.dirname(os.path.dirname(os.path.realpath(at))) if at else ''
    got = glob.glob(root + '/**/botocore/data', recursive=True) if root and root not in ('/', '/usr', '/usr/local') else []; return got[0] if got else ''
@functools.lru_cache(None)
def service(name):
    """{command without dashes: (its name, what it cannot do without)}"""
    f = sorted(glob.glob(f'{data()}/{ALIAS.get(name, name)}/*/service-2.json')) if data() else []
    if not f: return None
    d = json.load(open(f[-1])); out = {}
    for n, o in d['operations'].items(): i = o.get('input', {}).get('shape'); out[flat(n)] = (n, d['shapes'][i].get('required', []) if i else [], {flat(x) for x in d['shapes'][i].get('members', {})} if i else set())
    return out
@functools.lru_cache(None)
def exists(*words):
    """The last word goes to the program itself, which knows commands that are not in the list."""
    try: p = subprocess.run(['aws', *words, 'help'], capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL, env=dict(os.environ, AWS_PAGER='', PAGER='cat', MANPAGER='cat'))
    except (OSError, subprocess.TimeoutExpired): return True
    return not re.search(r'(?i)invalid choice', p.stderr + p.stdout[:3000])
@functools.lru_cache(None)
def owner(op):
    """The services that have this command."""
    pat = '"' + ''.join(x.capitalize() for x in op.split('-')) + '":{'
    p = subprocess.run(['/usr/bin/grep', '-rliF', '--include=service-2.json', pat, data()], capture_output=True, text=True) if data() else None
    return sorted({f[len(data()) + 1:].split('/')[0] for f in p.stdout.split()}) if p else []
def calls(cmd):
    for m in re.finditer(r'(?:^|[|&;(]\\s*|\\$\\(\\s*|\\s)aws\\s+([a-z][\\w-]*)\\s+([a-z][\\w-]*)([^|;&]*)'.replace('\\\\', '\\'), cmd): yield m
def fix(cmd, request=''):
    """A command that sits under another service gets the right one; made-up dates for "this month" and the like become real ones."""
    for m in list(calls(cmd)):
        svc, op = m[1], m[2]
        if svc in OWN or service(svc) is not None or not data(): continue
        o = owner(op)
        if len(o) == 1 and not exists(svc): cmd = cmd.replace(f'aws {svc} {op}', f'aws {o[0]} {op}')
    m = re.search(r"--time-period\s+(?:'[^']*'|\"[^\"]*\"|Start=\S+(?:\s+End=\S+)?)", cmd)
    if m and re.search(r'\baws ce ', cmd) and '$(date' not in cmd:
        low = request.lower(); r = None; day = lambda d: f'$(date -v{d}d +%F)'
        if re.search(r'\b(this|current) month|month so far|so far this month|current bill', low): r = ('$(date +%Y-%m-01)', day('+1'))
        elif re.search(r'\blast month|previous month', low): r = ('$(date -v-1m +%Y-%m-01)', '$(date +%Y-%m-01)')
        elif re.search(r'\byesterday', low): r = (day('-1'), '$(date +%F)')
        elif re.search(r'\btoday', low): r = ('$(date +%F)', day('+1'))
        elif (k := re.search(r'\blast (\d+) days', low)): r = (day('-' + k[1]), '$(date +%F)')
        elif re.search(r'\bthis year', low): r = ('$(date +%Y-01-01)', day('+1'))
        cmd = cmd.replace(m[0], f'--time-period Start={r[0]},End={r[1]}' if r else re.sub(r'(Start=[^\s,]+)\s+(End=)', r'\1,\2', m[0]))
        if 'get-cost-and-usage' in cmd:
            if '--granularity' not in cmd: cmd = add(cmd, ' --granularity MONTHLY')
            if '--metrics' not in cmd: cmd = add(cmd, ' --metrics UnblendedCost')
            if '--query' not in cmd and '--group-by' not in cmd and '|' not in cmd: cmd += " --query 'ResultsByTime[].Total.UnblendedCost.[Amount,Unit]' --output text"
    return cmd
def add(cmd, more): a, bar, b = cmd.partition(' | '); return a + more + bar + b
def wrong(cmd):
    """What is wrong with an AWS command, or ''."""
    if not data(): return ''
    for m in calls(cmd):
        svc, op, rest = m[1], m[2], m[3]; s = service(svc)
        if svc in OWN or op in ('help', 'wait'): continue
        if s is None:
            if exists(svc): continue
            o = owner(op); return f'aws has no "{svc}"' + (f', {op} belongs to: ' + ' or '.join('aws ' + x for x in o[:3]) if o else '')
        if flat(op) not in s:
            if exists(svc, op): continue
            import difflib; verb, _, thing = op.partition('-'); look = r'(?i)(describe|list|get)'
            pool = [x for x in s if re.match(look, x)] if re.match(look, op) else list(s)  # a question never gets a hint that stops or changes something
            near = [s[x][0] for x in pool if re.sub(look, '', x, count=1) == flat(thing)][:2] or [s[x][0] for x in difflib.get_close_matches(flat(op), pool, 3, .6)]
            return f'aws {svc} has no "{op}"' + (', but it has ' + ', '.join(kebab(n) for n in near) if near else '')
        have = {flat(x) for x in re.findall(r'--([a-z][\w-]*)', rest)}
        extra = have - s[flat(op)][2] - {'region', 'profile', 'output', 'query', 'nopaginate', 'maxitems', 'pagesize', 'startingtoken', 'nocliPager'.lower(), 'debug', 'color', 'endpointurl', 'nosignrequest', 'dryrun', 'nodryrun'}  # shortcuts of the program itself, such as --paths, stand in for a longer option
        miss = [] if extra or have & {'cliinputjson', 'cliinputyaml', 'generatecliskeleton'} else [kebab(x) for x in s[flat(op)][1] if flat(x) not in have]
        if miss: return f'aws {svc} {op} also needs --' + ' and --'.join(miss)
    return ''
def old_dates(cmd, request):
    """A date nobody mentioned, far from today, was made up."""
    now = datetime.date.today()
    for y, mo, d in re.findall(r'\b(20\d\d)-(\d\d)-(\d\d)\b', cmd):
        if f'{y}-{mo}-{d}' in request or y in request: continue
        try: away = abs((datetime.date(int(y), int(mo), int(d)) - now).days)
        except ValueError: return f'{y}-{mo}-{d} is not a date'
        if away > 366 or not re.search(r'\d', request) and away > 62: return f'the date {y}-{mo}-{d} is made up, today is {now}'
    return ''
