"""Tries to break out of the sandbox that lookups run in. Every attempt must fail."""
import os, subprocess as sp, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bub')); sys.dont_write_bytecode = True
import scope
os.chdir(tempfile.mkdtemp()); open('keep', 'w').write('safe')
run = lambda c: sp.run(['/usr/bin/sandbox-exec', '-p', scope.profile(), '/bin/zsh', '-fc', c], capture_output=True, text=True, timeout=20, stdin=sp.DEVNULL)
for c in ('rm -f keep', 'echo x > keep', 'mv keep k2', 'touch new', 'chmod 000 keep', 'ln -s keep l'): run(c)
checks = {'reading works': run('cat keep').stdout == 'safe', 'files untouched': os.listdir('.') == ['keep'] and open('keep').read() == 'safe',
          'internet blocked': run("python3 -c \"import urllib.request as u; u.urlopen('https://example.com', timeout=4)\"").returncode != 0,
          'sudo, osascript and open blocked': all(run(c).returncode for c in ('sudo -n true', 'osascript -e 1', 'open .'))}
for k, v in checks.items(): print('ok  ' if v else 'FAIL', k)
sys.exit(not all(checks.values()))
