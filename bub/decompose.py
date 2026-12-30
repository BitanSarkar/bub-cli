"""The model breaks a sentence into simple steps, in any wording. It never writes the commands: code does that, and checks every name against the sentence."""
import re
DO = ['go_to_folder', 'switch_branch', 'pull', 'new_branch', 'add_line', 'commit', 'push', 'merge', 'other']
SCHEMA = dict(type='array', minItems=1, maxItems=10, items=dict(type='object', properties=dict(do=dict(type='string', enum=DO), name=dict(type='string'), base=dict(type='string'), text=dict(type='string')), required=['do', 'name', 'base', 'text']))
PROMPT = """Break the request into the steps a careful person would do, in the right order. Do not write commands. Use only names and texts from the request, copied exactly. Leave a field empty when it does not apply.
go_to_folder: name = folder, base = the folder it is in, if said
switch_branch: name = an existing branch to work on
pull: get the newest version of the branch
new_branch: name = the new branch, base = the branch it starts from
add_line: name = file, text = the line
commit: text = the message, if given
push: send it to the server
merge: name = the branch to merge in
other: anything else, text = what it is
When a branch must be up to date first: switch_branch to it, then pull, then go on.

Request: inside the shop repo bring develop up to date and start hotfix-7 from it
[{"do":"go_to_folder","name":"shop","base":"","text":""},{"do":"switch_branch","name":"develop","base":"","text":""},{"do":"pull","name":"","base":"","text":""},{"do":"new_branch","name":"hotfix-7","base":"","text":""}]
Request: write "v2 is out" into NEWS.md, save that as "announce v2" and upload it
[{"do":"add_line","name":"NEWS.md","base":"","text":"v2 is out"},{"do":"commit","name":"","base":"","text":"announce v2"},{"do":"push","name":"","base":"","text":""}]"""
def sentence(request, chat):
    """The same request in the plain words the step rules understand, or None when a step is something else or a name was made up."""
    S = chat(PROMPT, 'Request: ' + request, SCHEMA, n=420); low = re.sub(r'\s+', ' ', request.lower()); out = []
    for s in S:
        n, b, t = (s.get(k, '').strip() for k in ('name', 'base', 'text')); d = s['do']
        if not n and b and d != 'commit': n, b = b, ''  # the right name in the wrong field
        if d in ('switch_branch', 'pull', 'merge', 'add_line', 'commit', 'push'): b = ''
        if d == 'go_to_folder' and b and not re.search(rf'(?i)\b(?:in|inside|under|of|within)\s+(?:the |my )?{re.escape(b)}\b', request): extra, b = b, ''
        else: extra = ''
        if d == 'other' or any(x and x.lower() not in low for x in (n, b)) or t and d in ('add_line', 'commit') and t.lower() not in low: return None, S
        if d in ('go_to_folder', 'switch_branch', 'new_branch', 'add_line', 'merge') and not n: return None, S
        out.append(dict(go_to_folder=f'go to {n} folder' + (f' in {b}' if b else ''), switch_branch=f'switch to the {n} branch', pull='pull', new_branch=f'create branch {n}' + (f' from {b}' if b else ''), add_line=f'add line "{t}" to {n}', commit='commit' + (f' with message "{t}"' if t else ''), push='push', merge=f'merge {n}').get(d))
        if extra and len(S) > len(out) and not any(x['do'] == 'switch_branch' for x in S): out.append(f'switch to the {extra} branch')
    return ', '.join(out), S
MORE = re.compile(r'(?i)\b(?:and|then|after|before|from|off|with|based)\b|,|;')
ABOUT = re.compile(r'(?i)\b(?:branch\w*|commit\w*|push\w*|pull\w*|merge\w*|checkout|git\w*|repo\w*|main|master|develop|origin|upstream)\b')
