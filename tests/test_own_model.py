"""With Bub's own model, every answer comes from the one model that is loaded. Ollama must never be asked for a second one."""
import os, sys, tempfile
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bub'); sys.path.insert(0, D)
f = tempfile.NamedTemporaryFile('w', suffix='.conf', delete=False); f.write('own\n'); f.close(); os.environ['TH_CONF'] = f.name
import brain, engine
bad = 0; asked = []
def no_ollama(*a, **k): asked.append(a); raise AssertionError('Ollama was asked for a second model')
engine.urllib.request.urlopen = no_ollama
for answer, schema, want in [('df -h', None, 'df -h'), ('["a", "b"]', dict(type='array'), ['a', 'b'])]:
    brain.call = lambda *a, **k: answer
    try: got = engine.chat('system', 'user', schema)
    except AssertionError as e: got = str(e)
    if got != want: bad += 1; print('wrong:', got, 'instead of', want)
os.unlink(f.name); print('own model: 2 checks, wrong', bad); sys.exit(bool(bad))
