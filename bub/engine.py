"""Which model writes the commands: Bub's own (default), any Ollama model, or another command-line tool such as `claude -p`.
The choice is one line in model.conf. Whatever is chosen only writes text: scope.py still decides what may run."""
import json, os, re, shlex, shutil, subprocess, tempfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); CONF = os.environ.get('TH_CONF', os.path.join(HERE, 'model.conf')); URL = 'http://localhost:11434/api/'
OWN = os.environ.get('TH_MODEL', 'bub-cli')
# tools that can answer one prompt and stop. {prompt} is replaced; without it the prompt goes last
KNOWN = [('claude', 'claude --tools "" -p', 'Anthropic'), ('codex', 'codex exec --sandbox read-only --skip-git-repo-check', 'OpenAI'), ('gemini', 'gemini -p', 'Google'), ('opencode', 'opencode run', 'the provider you set in it'), ('llm', 'llm', 'the provider you set in it'), ('aichat', 'aichat', 'the provider you set in it')]

def current():
    """('own' | 'ollama' | 'command', model name or command)"""
    try: l = next(x.strip() for x in open(CONF) if x.strip() and not x.startswith('#'))
    except (OSError, StopIteration): return 'own', OWN
    kind, _, v = l.partition(':'); v = plain(v) if kind == 'command' else v.strip()
    return (kind, v) if kind in ('ollama', 'command') and v else ('own', OWN)
def save(kind, v=''):
    with open(CONF + '.tmp', 'w') as f: f.write("# Which model writes Bub's commands. One of:\n#   own\n#   ollama: qwen3:8b\n#   command: claude -p\n" + (f'{kind}: {v}' if v else 'own') + '\n')
    os.replace(CONF + '.tmp', CONF)
def name():
    k, v = current(); v = re.sub(r' --tools ""| -p$|--model ', '', v); return "Bub's own model" if k == 'own' else f'{v} (Ollama)' if k == 'ollama' else v
def cloudy(kind=None, v=None):
    """True when requests may leave this Mac."""
    if kind is None: kind, v = current()
    return kind == 'command' or kind == 'ollama' and bool(re.search(r'[:-]cloud$', v))

def local_models():
    try: return [m['name'].removesuffix(':latest') for m in json.load(urllib.request.urlopen(URL + 'tags', timeout=5))['models'] if 'embed' not in m['name']]
    except (OSError, ValueError, KeyError): return []
def choices():
    out = [("Bub's own model (made for this, stays on your Mac)", 'own', '')]
    out += [(f'{m} (Ollama)', 'ollama', m) for m in local_models() if m != OWN][:6]
    return out + [(f'{t} (sends your request to {who})', 'command', c) for t, c, who in KNOWN if shutil.which(t)]

def clean(t):
    """The bare command, when a model wraps it in markdown or explanations."""
    t = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', t).split('</think>')[-1].strip(); m = re.search(r'```[\w-]*\n(.*?)\n?```', t, re.S)
    return (m[1] if m else t).strip().strip('`').strip()
TELL = False
def announce():
    """Said once, right before something is sent to another model."""
    global TELL
    if TELL and current()[0] != 'own': TELL = False; print(f"\r\033[K\033[2masking {name()}{' (online)' if cloudy() else ''}\033[0m", flush=True)
def run(cmd, prompt):
    announce()
    a = shlex.split(cmd); a = [x.replace('{prompt}', prompt) for x in a] if '{prompt}' in cmd else a + [prompt]
    if not shutil.which(a[0]): raise RuntimeError(f'{a[0]} is not installed. Choose another model with: bub change your model')
    with tempfile.TemporaryDirectory(prefix='bub-') as d:  # an empty folder, so the tool does not read or touch your project
        try: p = subprocess.run(a, cwd=d, capture_output=True, text=True, errors='replace', timeout=120, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired: raise RuntimeError(f'{a[0]} did not answer within 2 minutes')
    if p.returncode or not p.stdout.strip(): raise RuntimeError(f'{a[0]} stopped: ' + ((p.stderr.strip() or p.stdout.strip()).split('\n')[-1][:200] or f'exit code {p.returncode}'))
    return p.stdout

def chat(system, user, schema=None, n=300, ctx=4096):
    """One answer from the chosen model. With a schema the answer is parsed JSON."""
    announce(); kind, v = current()
    if kind == 'command':
        t = clean(run(v, f'{system}\n\nDo not run anything and do not use tools. Only answer with text.' + (f'\nAnswer with only JSON that fits this schema: {json.dumps(schema)}' if schema else '') + f'\n\n{user}'))
        if not schema: return t
        m = re.search(r'[\[{].*[\]}]', t, re.S); return json.loads(m[0] if m else t)
    if kind == 'own':  # the base model that is loaded already, both add-ons off
        import brain
        r = brain.call(f'<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n', 0, brain.COMMAND, n, schema=schema)  # with the add-on, as today's Bub always had it; return json.loads(r) if schema else clean(r)
    b = dict(model=v, stream=False, think=False, keep_alive='2m', options=dict(temperature=0, num_ctx=ctx, num_predict=n), messages=[dict(role='system', content=system), dict(role='user', content=user)])
    if schema: b['format'] = schema
    for go in range(3):
        try: d = json.load(urllib.request.urlopen(urllib.request.Request(URL + 'chat', json.dumps(b).encode(), {'Content-Type': 'application/json'}), timeout=120)); break
        except urllib.error.HTTPError as e:
            why = e.read().decode(errors='replace')
            if 'think' in why and 'think' in b: del b['think']; continue  # models without a thinking switch
            raise RuntimeError(f'Ollama could not use {v}: {why[:160]}')
        except TimeoutError:
            if go: raise
    s = d['message']['content']; return json.loads(s.split('</think>')[-1]) if schema else clean(s)

ASKED = re.compile(r"""(?ix)^(?:please\s+|can\ you\s+)?(?:
  (?P<which>(?:which|what)\s+(?:ai\s+)?model\s+(?:are\s+you|do\s+you|is\s+bub|does\s+bub|r\s+u)\b.*)
  |(?:change|switch|choose|pick|set)\s+(?:your|bub'?s|the\s+bub|my\s+bub)\s+(?:ai\s+)?(?:model|brain)(?:\s+(?:to|as)\s+(?P<to>.+))?
  |model(?:\s+(?P<m>.+))? )[?.!\s]*$""")
def plain(v):
    """A command as people type it, such as: claude -p "<prompt>" 2>/dev/null. Warnings are always kept out of the answer, so that part is not needed."""
    v = re.sub(r'\s*(?:2>\s*/dev/null|2>&1)\s*$', '', v.strip()); v = re.sub(r'(["\']?)<(?:your )?(?:prompt|request|question)>\1', '{prompt}', v).strip()
    v = re.sub(r'\s*\{prompt\}$', '', v)  # last is where it goes anyway
    return 'claude --tools "" -p' if v == 'claude -p' else v  # Claude only has to write text here
def guess(tool):
    """How an unknown tool takes one prompt, from its own help text."""
    try: p = subprocess.run([tool, '--help'], capture_output=True, text=True, errors='replace', timeout=15, stdin=subprocess.DEVNULL); t = p.stdout + p.stderr
    except (OSError, subprocess.TimeoutExpired): return tool
    m = re.search(r'(?m)^\s*(?:(-p)\b,?\s*)?(--(?:print|prompt))\b', t); return f'{tool} {m[1] or m[2]}' if m else f'{tool} -p' if re.search(r'(?m)^\s*-p\b.*(?:prompt|print)', t) else tool
def who(cmd): return next((w for t, _, w in KNOWN if cmd.split()[0] == t), 'whoever runs it')
def parse(req):
    """None, ('which',), ('menu',) or ('set', kind, value)"""
    m = ASKED.match(req.strip())
    if not m: return None
    if m['which']: return ('which',)
    v = (m['to'] or m['m'] or '').strip().strip('\'"`')
    if not v: return ('menu',)
    if re.fullmatch(r"(?i)(own|default|bub|bub'?s own( model)?|your own( model)?|bub-cli)", v): return ('set', 'own', '')
    if v.lower().startswith('ollama:'): return ('set', 'ollama', v[7:].strip())
    v = plain(v)
    if not v: return ('menu',)
    first = v.split()[0]; known = next((c for t, c, _ in KNOWN if t == v.lower()), None)
    if known: return ('set', 'command', known)
    m = re.fullmatch(r'(?i)claude (?:code )?([a-z][\w.-]*)', v)  # bub model claude haiku
    if m: return ('set', 'command', f'claude --model {m[1]} --tools "" -p')
    if len(v.split()) == 1 and (v in local_models() or ':' in v or not shutil.which(first)): return ('set', 'ollama', v)
    return ('set', 'command', guess(v) if len(v.split()) == 1 else v)
