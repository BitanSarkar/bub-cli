"""Runs the built-in searches for real on a small made-up folder."""
import os, subprocess as sp, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bub')); sys.dont_write_bytecode = True
import agent, scope
os.chdir(tempfile.mkdtemp())
for f in ('a.txt', 'my file.txt', '.hidden', 'sub/b.txt', 'sub/deep/c.txt', 'sub/.git/config'):
    os.makedirs(os.path.dirname(f) or '.', exist_ok=True); open(f, 'w').write('x')
none = lambda t: (t, None, []); bad = 0
def check(name, ok):
    global bad; bad += not ok; print('ok  ' if ok else 'FAIL', name)
def run(c): p = sp.run(['/bin/zsh', '-fc', c], capture_output=True, text=True); return p.stdout + p.stderr
cmd = agent.count('how many files are here?', none)[0]; out = run(cmd)
check('counts everything, direct, in subfolders and hidden', '4 files' in out and '2 directly' in out and '2 in its subfolders' in out and '2 hidden files' in out)
check('counting only looks', scope.judge(cmd)[0] == 'look')
os.remove('.hidden'); check('one hidden file', '1 hidden file\n' in run(cmd))
check('a missing folder is reported', agent.count('how many files in Zorbland', none) == (None, 'Zorbland'))
check('other questions are left alone', not any(agent.count(q, none) for q in ('how many pdf files are here', 'count files in each folder', 'how many files changed in the last commit')))
import socket
l = socket.socket(); l.bind(('127.0.0.1', 0)); l.listen(); port = str(l.getsockname()[1])
c = agent.ports("just show me the open port number and the pid associated and the command, that's it"); out = run(c).split('\n'); row = [x.split() for x in out if x.startswith(port)]
check('open ports show only the columns asked for', out[0].split() == ['PORT', 'PID', 'COMMAND'] and len(row) == 1 and row[0][1] == str(os.getpid()))
check('listing ports only looks', scope.judge(c)[0] == 'look' and len(set(out)) == len(out))
check('only ports and pids', run(agent.ports('only the open ports and pids')).split('\n')[0].split() == ['PORT', 'PID'])
check('other port requests are left alone', not any(agent.ports(q) for q in ('what is using port 3000', 'kill whatever is on port 8080', 'free up port 9000', 'open the port settings')))
for q in ('biggest files on my mac', 'top 5 largest folders on my mac', 'biggest videos on my mac in GB'):
    c = agent.whole(q).replace(agent.DATA, '.').replace(' -size +20M', ''); check(f'"{q}" is a valid command that only looks', scope.judge(c)[0] == 'look' and 'error' not in run(c).lower())
sys.exit(bad > 0)
