"""Git facts are looked up, not guessed: a folder without a server, a branch git cannot place, a branch open in a second folder. Everything happens in made-up folders."""
import os, subprocess, sys, tempfile, shutil
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bub'))
import gitsteps, helper, scope
bad = 0; T = os.path.realpath(tempfile.mkdtemp()); E = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t.t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t.t')
def t(n, ok, more=''):
    global bad; bad += not ok; print('ok ' if ok else 'BAD', n, '' if ok else more)
def sh(c, at): return subprocess.run(c, shell=True, cwd=at, env=E, capture_output=True, text=True)
def repo(n): os.mkdir(f'{T}/{n}'); sh('git init -q -b main && git commit -q --allow-empty -m start', f'{T}/{n}'); return f'{T}/{n}'
def ask(q, at): os.chdir(at); return gitsteps.plan(q, lambda *a: None)
a = repo('alone')
g = ask('take a pull from main and create a branch feature-testing', a); t('no server: the pull is left out and said', g and g['cmds'] == ['git switch -c feature-testing'] and 'leave out: pull' in g['note'], g)
g = ask('take a pull from main', a); t('no server, only a pull: a reason and no command', g and not g['cmds'] and 'no server' in g['bad'], g)
g = ask('commit everything with message "x" and push', a); t('no server: the push is left out', g and g['cmds'] == ['git add -A', "git commit -m x"] and 'push' in g['note'], g)
c, why = gitsteps.trouble('git pull', 'There is no tracking information', ['git switch -c n']); t('a pull that failed without a server: goes on with the rest', c == ['git switch -c n'] and 'no server' in why, (c, why))
b = repo('mine'); sh(f'git init -q --bare {T}/far.git && git remote add upstream {T}/far.git && git push -q upstream main', b)
g = ask('take a pull from main and create a branch n1', b); t('server with another name, branch not placed', g and g['cmds'] == ['git pull upstream main', 'git switch -c n1'] and not g.get('note'), g)
if g: r = sh(' && '.join(g['cmds']), b); t('and it really works', r.returncode == 0, r.stderr)
g = ask('create a branch n2 and push it', b); t('push names the server that is there', g and g['cmds'][-1] == 'git push -u upstream n2', g)
sh('git switch -q main && git branch -q -u upstream/main', b); g = ask('take a pull from main and create a branch n3', b); t('a placed branch is pulled plainly', g and g['cmds'][0] == 'git pull', g)
w = repo('two'); sh(f'git switch -q -c side && git worktree add -q {T}/second main', w); os.chdir(w); err = sh('git switch main', w).stderr
c, why = gitsteps.trouble('git switch main', err, ['git pull']); t('second folder is there: named, removed by git, rest goes on', c[0] == f'git worktree remove {T}/second' and c[1:] == ['git switch main', 'git pull'] and 'deletes that folder' in why, (c, why))
l = scope.judge(c[0], helper.risks(c[0])); t('and it needs the whole word yes', l[0] == 'risky', l); l = scope.judge('git worktree prune', helper.risks('git worktree prune')); t('removing only the note is a small change', l[0] == 'change', l)
open(f'{T}/second/new.txt', 'w').write('x'); r = sh(c[0], w); t('git keeps a folder with unsaved files', r.returncode != 0 and os.path.exists(f'{T}/second/new.txt'), r.stderr)
shutil.rmtree(f'{T}/second'); err = sh('git switch main', w).stderr; c, why = gitsteps.trouble('git switch main', err); t('second folder is gone: only the note is removed', c == ['git worktree prune', 'git switch main'], (c, why, err))
r = sh(' && '.join(c or ['false']), w); t('and it really works too', r.returncode == 0, r.stderr); t('other errors stay with the model', gitsteps.trouble('git switch x', 'fatal: invalid reference: x') is None)
os.chdir('/'); shutil.rmtree(T); print('bad', bad); sys.exit(bool(bad))
