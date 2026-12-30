"""Lists every program on this Mac with a one-line description, and what is new since last time.
Reads folders, Homebrew's package list and manual pages. It never runs the programs it finds."""
import os, re, subprocess, sys, glob, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.environ.get('TH_TOOLS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'installed-tools.md'))

def whatis():
    """name -> description, from the manual page index."""
    try: t = subprocess.run(['/usr/bin/apropos', '.'], capture_output=True, text=True, errors='replace', timeout=90).stdout
    except (OSError, subprocess.TimeoutExpired): return {}
    d = {}
    for l in t.split('\n'):
        m = re.match(r'(.+?)\s+-\s+(.+)', l)
        if m:
            for n, sec in re.findall(r'([\w.+@:-]+)\((\w+)\)', m[1]):
                if sec[0] in '18': d.setdefault(n, m[2].strip())
    return d

def scan(path):
    man = whatis(); db = {}
    try:
        import install; db = install.database()
    except Exception: pass
    pre = '/opt/homebrew' if os.path.isdir('/opt/homebrew') else '/usr/local'
    owner = {}
    for n in sorted(os.listdir(pre + '/opt')) if os.path.isdir(pre + '/opt') else []:
        f = db.get('formulae', {}).get(n)
        for x in (f or {}).get('executables') or []: owner.setdefault(x, (n, f.get('desc') or ''))
    out = {}
    for d in path.split(':'):
        try: names = os.listdir(d)
        except OSError: continue
        for n in names:
            p = os.path.join(d, n)
            if n in out or n.startswith('.') or not os.path.isfile(p) or not os.access(p, os.X_OK): continue
            real = os.path.realpath(p); cell = re.search(r'/Cellar/([^/]+)/', real); npm = re.search(r'/node_modules/((?:@[^/]+/)?[^/]+)/', real)
            if d.startswith(('/usr/', '/bin', '/sbin', '/System', '/Library/Apple')) and not d.startswith('/usr/local'): src = 'mac'
            elif cell: src = 'brew ' + cell[1]
            elif npm: src = 'npm ' + npm[1]
            else: src = d.replace(os.path.expanduser('~'), '~')
            desc = man.get(n) or owner.get(n, ('', ''))[1]
            if cell and (n == cell[1] or not desc): desc = (db.get('formulae', {}).get(cell[1]) or {}).get('desc') or desc
            if npm:
                try: desc = json.load(open(real[:npm.end()] + 'package.json')).get('description', '') or desc
                except (OSError, ValueError): pass
            out[n] = (src, (desc or '').strip())
    # tools that live in the shell instead of being a file, such as nvm and sdkman
    for n, f, desc in (('nvm', '~/.nvm/nvm.sh', 'install and switch Node.js versions'), ('sdk', '~/.sdkman/bin/sdkman-init.sh', 'install and switch Java and JVM tool versions'),
                       ('conda', '~/miniconda3/bin/conda', 'python environments and packages'), ('omz', '~/.oh-my-zsh/oh-my-zsh.sh', 'manage oh-my-zsh plugins and themes')):
        if os.path.exists(os.path.expanduser(f)): out.setdefault(n, ('shell', desc))
    for a in sorted(glob.glob('/Applications/*.app') + glob.glob(os.path.expanduser('~/Applications/*.app')) + glob.glob('/System/Applications/*.app')):
        out['app:' + os.path.basename(a)[:-4]] = ('app', '')
    return out

def main():
    new = scan(os.environ['PATH']); old = set()
    try: old = {l.split(' | ')[0] for l in open(LIST) if ' | ' in l}
    except OSError: pass
    with open(LIST + f'.{os.getpid()}.tmp', 'w') as f: f.write('\n'.join(f'{n} | {s} | {d}'.rstrip(' |') if d else f'{n} | {s}' for n, (s, d) in sorted(new.items())) + '\n')
    os.replace(LIST + f'.{os.getpid()}.tmp', LIST)
    if old:
        a, r = sorted(set(new) - old), sorted(old - set(new))
        print('new:', ', '.join(a) or 'none', '| removed:', ', '.join(r) or 'none')
if __name__ == '__main__': main()
