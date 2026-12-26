"""Switching Java, Maven, Gradle or Node versions with the tool that manages them here (SDKMAN or nvm).
Only versions that are really installed are ever used."""
import os, re
HOME = os.path.expanduser('~')
TOOL = r'\b(java_home|java|jdk|node(?:js)?|maven|mvn|gradle)\b'
NAME = dict(java_home='java', jdk='java', java='java', maven='maven', mvn='maven', gradle='gradle', node='node', nodejs='node')
key = lambda v: [int(x) for x in re.findall(r'\d+', v)]

def installed(tool):
    d = f'{HOME}/.nvm/versions/node' if tool == 'node' else f'{os.environ.get("SDKMAN_DIR", HOME + "/.sdkman")}/candidates/{tool}'
    try: return sorted((x for x in os.listdir(d) if x != 'current' and x[:1] != '.' and os.path.isdir(f'{d}/{x}')), key=key, reverse=True)
    except OSError: return []

def match(have, want):
    """17 matches 17.0.11-tem, newest first, and never 1.17 or 170."""
    return [v for v in have if re.match(re.escape(want) + r'(?![0-9])', v.lstrip('v'))]

def command(tool, v, always):
    if tool == 'node': return f'nvm {"alias default" if always else "use"} {v}'
    return f'sdk {"default" if always else "use"} {tool} {v}'

def find(req):
    """(command, note), a question with options, or None when this is not about versions."""
    low = req.lower().strip(' ?.!'); m = re.search(TOOL, low)
    if not m or re.search(r'\band then\b|\bthen\b|\b(compile|build|run|install|uninstall|remove|delete|project|pom|file|process|using port|kill|download|upgrade|update)\b|\.(java|js|xml|gradle|json)\b', low): return None
    tool = NAME[m[1]]; have = installed(tool)
    if not have: return None
    if re.search(r'\b(list|show|which|what)\b.*\bversions\b|\bwhat (?:javas|jdks)\b|\bversions\b.*\b(have|installed)\b', low):
        return dict(cmd='ls ' + ('~/.nvm/versions/node' if tool == 'node' else f'~/.sdkman/candidates/{tool}'), note='')
    asks = re.match(r"(what|which|whats|what's|show|tell|is|print|see|check)\b", low)
    if asks:
        if tool == 'java' and re.search(r'version|java_home|using|current|active', low) and not re.search(r'\d', low):
            return dict(cmd='echo "JAVA_HOME: $JAVA_HOME" && "$JAVA_HOME/bin/java" -version' if os.path.exists(os.environ.get('JAVA_HOME', '') + '/bin/java') else 'echo "JAVA_HOME is not set in this tab" && java -version', note='')
        return None
    if not re.search(r'\b(move|switch|change|use|set|go|make|want|need|put|select|activate|point|default)\b', low): return None
    always = bool(re.search(r'\b(default|permanent\w*|always|every (?:new )?tab|everywhere|globally?|from now on|for good)\b', low))
    n = re.search(r'\bv?(\d+(?:\.\d+)*)\b', low)
    if not n: return dict(ask=f'Which {tool} version?', options=[f'use {tool} {v}' + (' as default' if always else '') for v in have[:6]])
    got = match(have, n[1])
    if not got: return dict(ask=f'{tool} {n[1]} is not installed here. Use one you have instead?', options=[f'use {tool} {v}' + (' as default' if always else '') for v in have[:6]])
    exact = next((v for v in got if v.lower() in low), got[0])
    return dict(cmd=command(tool, exact, always), note='new tabs will use this too' if always else f'only in this tab. For every new tab: {(os.environ.get("BUB_NAME") or "bub").split()[0]} make {tool} {n[1]} the default')
