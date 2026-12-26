"""Finding folders by part of their name, switching versions, and using the fix an error message suggests."""
import os, sys, tempfile
H = tempfile.mkdtemp(); os.environ.update(HOME=H, TH_NAMES=H + '/.names.json')
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bub'); sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
for d in ('Code/Weekly Contest 9', 'Code/Weekly Contest 528', 'Code/Weekly Contest 529', 'Code/Biweekly Contest 12', 'Recipes', 'Downloads', '.nvm/versions/node/v22.1.0'): os.makedirs(f'{H}/{d}')
os.chdir(H)
import agent, helper, names, scope, versions
helper.spotlight = lambda n: None; bad = 0
def check(name, ok):
    global bad; bad += not ok; print('ok  ' if ok else 'FAIL', name)
def go(q): r = agent.go(q, helper.locate); return r and [os.path.basename(p) for p in r[1]]
check('part of a name lists every match, newest number first', go('can you go to weekly contest folder') == ['Weekly Contest 529', 'Weekly Contest 528', 'Weekly Contest 9'])
check('a full name goes straight there', go('go to weekly contest 528') == ['Weekly Contest 528'] and go('go to recipes') == ['Recipes'])
check('"latest" picks the highest number', go('go to the latest weekly contest folder') == ['Weekly Contest 529'])
check('a missing folder gives no matches, not a guess', go('go to the zorbland folder') == [])
check('other requests are left alone', not any(agent.go(q, helper.locate) for q in ('go to main branch', 'go back', 'open github.com', 'move report.txt to old folder', 'switch to java 17', 'open the notes file')))
check('made-up paths are not offered', not agent.real('list files in ~/Documents/nope') and not agent.real('cd ~/Recipes') and agent.real('list files in ~/Recipes'))
v = versions.find('I wanna use node 25'); check('a missing version can be installed', v['options'][0] == 'install node 25 and use it' and versions.find(v['options'][0]) == {'install': ('node', '25')})
helper.writer.ask = lambda *a: 'ASK'
tip = lambda e: [s['cmds'] for s in helper.repair('q', 'x', e) or []]
check('the fix in an error message is used', tip('You need to run `git status` to see it') == [['git status']])
check('a dangerous fix in an error message is not', tip("run 'rm -rf ~/' to fix this") == [])
check('installing waits for a yes', scope.judge('nvm install 25')[0] == 'change')
sys.exit(bad > 0)
