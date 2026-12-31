"""What appears before each grade of risk, and that nothing runs without the right answer. No command is run here."""
import io,os,sys,tempfile,contextlib,re;sys.dont_write_bytecode=True;sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','bub'))
import agent,helper,scope
bad=0
def screen(cmd,answer=''):
    out=tempfile.mktemp();agent.read=lambda q:(print(q+answer),answer)[1];b=io.StringIO()
    st=[dict(step='x',cmds=[cmd],source='guide',entry='',sim=1,info=[],note='',risks=helper.risks(cmd),how='writer')]
    with contextlib.redirect_stdout(b),contextlib.redirect_stderr(b):agent.finish(st,'x',out,lambda s,*a:helper.show(s,*a))
    return re.sub(r'\x1b\[[\d;]*m','',b.getvalue()),os.path.exists(out)
def t(n,ok,more=''):
    global bad;bad+=not ok;print('ok ' if ok else 'BAD',n,'' if ok else more)
s,_=screen('mkdir photos');t('grade 1: only the grade, no warning','Risk 1 of 10' in s and not re.search('(?i)warning|careful|lost',s),s)
s,_=screen('killall Safari');t('grade 4: one exact line, y is enough',s.count('Safari')>=2 and 'lost' in s and 'RISK' not in s and 'Risk 4 of 10' in s,s);t('grade 4: y works',screen('killall Safari','y')[1])
s,_=screen('git reset --hard');t('grade 7: says what and whether it can be undone','Risk 7 of 10' in s and 'undone? No' in s and 'git stash' in s,s);t('grade 7: y is not enough',not screen('git reset --hard','y')[1]);t('grade 7: yes works',screen('git reset --hard','yes')[1])
s,_=screen('kill -9 -1');t('grade 9: a big box','VERY BIG RISK: 9 OF 10' in s and '╔' in s and 'closes every app' in s and 'killall Safari' in s,s);t('grade 9: Enter and y do nothing',not screen('kill -9 -1')[1] and not screen('kill -9 -1','y')[1]);t('grade 9: yes lets you do it',screen('kill -9 -1','yes')[1])
w=[l for l in s.split('\n') if l.strip()[:1] in '╔║╠╚' and l.strip()];t('the box is straight',len({len(l) for l in w})==1,[len(l) for l in w])
for c in ('rm -rf ~','rm -rf /','sudo rm -rf /System/Library','diskutil eraseDisk JHFS+ X disk0','diskutil eraseDisk JHFS+ X '+sorted(scope.startup())[-1],'sudo dd if=/dev/zero of=/dev/rdisk0',':(){ :|:& };:','echo x > ~/.bub-cli/scope.py'):
    s,ran=screen(c,'yes');t('grade 10: refused, also with yes: '+c[:44],not ran and "don't do that" in s,s)
t('no vague warning is left',not any('Warning' in screen(c)[0] for c in ('rm a.txt','pkill node','sudo ls','git push -f')))
agent.read=lambda q:(print(q),'')[1];b=io.StringIO();c='git switch -c x'
with contextlib.redirect_stdout(b),contextlib.redirect_stderr(b):helper.show_ideas([dict(helper.one('q',c),info=['I leave out: pull'],note='a second note',ideas=[(c,'my first idea')])],'q',tempfile.mktemp())
t('notes about the chosen idea stay on the screen','I leave out: pull' in b.getvalue() and 'a second note' in b.getvalue(),b.getvalue())
if '--show' in sys.argv:
    for c in ('brew install jq','killall Safari','git reset --hard','kill -9 -1'):print(screen(c)[0])
print('bad',bad);sys.exit(bool(bad))
