"""Bub's model: one base model that is loaded once, with two add-ons that are switched on and off. Starts by itself at the first question and stops after three quiet minutes, so nothing stays in memory.
brain.py serve : keeps the model running (started by up(), never by hand)    brain.py stop | state"""
import fcntl, glob, json, os, re, signal, subprocess, sys, time, urllib.request
D = os.path.dirname(os.path.abspath(__file__)); H = os.path.expanduser('~'); PORT = 9137; os.umask(0o077); USED = D + '/.brain-used'; LOCK = D + '/.brain.lock'; LOG = D + '/.brain.log'; IDLE = 180
BASE = 'qwen3.5-9b-plain'; ADD = ['lora2-f16.gguf']; COMMAND = 0; END = '<|im_end|>'
def program():
    """The model server that comes with Ollama."""
    P = [p for pat in ('/opt/homebrew/Cellar/ollama/*/libexec/lib/ollama/llama-server', '/usr/local/Cellar/ollama/*/libexec/lib/ollama/llama-server', '/Applications/Ollama.app/Contents/Resources/llama-server', '/opt/homebrew/bin/llama-server', '/usr/local/bin/llama-server') for p in glob.glob(pat)]
    return P[0] if P else ''
def base():
    """The file of the base model. Newer Ollama versions keep the names in another folder."""
    for m in glob.glob(f'{H}/.ollama/models/manifests*/*/library/{BASE}/latest'):
        try: L = json.load(open(m))['layers']
        except (OSError, ValueError, KeyError): continue
        for l in L:
            f = f"{H}/.ollama/models/blobs/{l['digest'].replace(':', '-')}"
            if l['mediaType'].endswith('.model') and os.path.exists(f): return f
    return ''
def http(path, d=None, wait=120): return json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', json.dumps(d).encode() if d is not None else None, {'Content-Type': 'application/json'}), timeout=wait))
def ready():
    try: return http('/health', wait=2).get('status') == 'ok'
    except (OSError, ValueError): return False
def pressure():
    try: return int(subprocess.run(['/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'], capture_output=True, text=True, timeout=5).stdout or 1)
    except (OSError, ValueError, subprocess.TimeoutExpired): return 1
def touch(): open(USED, 'w').close()
def up(tell=lambda t: None):
    """Makes sure the model answers. Raises RuntimeError with a plain sentence when it cannot."""
    touch()
    if ready(): return
    if not program() or not base(): raise RuntimeError('my model is not on this Mac')
    if pressure() > 1: raise RuntimeError('this Mac is short of memory right now, so I do not load my model. Close something big and ask again')
    tell('waking up, about 20 seconds...'); subprocess.Popen([sys.executable, D + '/brain.py', 'serve'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(180):
        if ready(): return
        time.sleep(.5)
    raise RuntimeError('my model did not start')
def lora(add): return [dict(id=k, scale=float(k == add)) for k in range(len(ADD))]
def fixed(head, slot, add=None):
    """Lets the model read a part that stays the same, once. Everything after it is then quick, because this model can only go back to a place where it once stopped."""
    W = D + '/.brain-warm'
    try: me = open(LOCK).read()
    except OSError: me = ''
    try: seen = json.load(open(W))
    except (OSError, ValueError): seen = {}
    if seen.get('of') != me: seen = {'of': me}
    if seen.get(str(slot)) == head: return
    touch(); http('/completion', dict(prompt=head, temperature=0, n_predict=0, seed=1, id_slot=slot, cache_prompt=True, lora=lora(add))); seen[str(slot)] = head
    with open(W, 'w') as f: json.dump(seen, f)
READ = {}  # what this run has sent last, for each slot
def pause(prompt, slot, add):
    """Drafts for one request start with the same folders and manual. The model can only go back to a place where it once stopped, so it stops before the manual and before the request; the next draft goes on from there. It sees the same text as before."""
    old = READ.get(slot, ''); READ[slot] = prompt; end = prompt.rfind('\nRequest: ')
    for k in (prompt.find('\nHelp of ', 0, max(end, 0)), end):
        if k < 300 or old[:k] == prompt[:k] and old[k:k + 9] == prompt[k:k + 9]: continue
        try: http('/completion', dict(prompt=prompt[:k], temperature=0, n_predict=0, seed=1, id_slot=slot, cache_prompt=True, lora=lora(add)))
        except OSError: return  # only slower then
def call(prompt, slot, add=None, n=200, stop=(END,), schema=None, warm=0, seed=1):
    b = dict(prompt=prompt, temperature=warm, n_predict=n, stop=list(stop), seed=seed, id_slot=slot, cache_prompt=True, lora=lora(add))
    if schema: b['json_schema'] = schema
    touch()
    if slot == 1: pause(prompt, slot, add)
    try: r = http('/completion', b)['content']
    except OSError: up(); r = http('/completion', b)['content']  # it had stopped in the meantime
    touch(); return r
def serve():
    f = open(LOCK, 'w')
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return  # one is enough
    env = dict(os.environ, LLAMA_ARG_CTX_CHECKPOINTS='6')  # else its memory grows with every question
    p = subprocess.Popen([program(), '-m', base(), '--lora', ','.join(f'{D}/brain/adapters/{a}' for a in ADD), '--lora-init-without-apply', '-ngl', '99', '-np', '3', '-c', '12288', '--no-ui', '--cache-ram', '0', '--host', '127.0.0.1', '--port', str(PORT)], stdin=subprocess.DEVNULL, stdout=open(LOG, 'w'), stderr=subprocess.STDOUT, env=env)
    def end(*a): p.terminate(); p.wait(20); sys.exit()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, end)
    f.write(f'{os.getpid()} {p.pid}'); f.flush()
    while p.poll() is None:
        time.sleep(5)
        try: quiet = time.time() - os.path.getmtime(USED)
        except OSError: quiet = IDLE + 1
        if quiet > IDLE or pressure() > 2 or os.path.exists(LOG) and os.path.getsize(LOG) > 50_000_000: end()
def stop():
    try: os.kill(int(open(LOCK).read().split()[0]), signal.SIGTERM)
    except (OSError, ValueError, IndexError): pass
if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else 'state'
    serve() if a == 'serve' else stop() if a == 'stop' else print('running' if ready() else 'not running')
