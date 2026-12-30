"""What the person sees while Bub thinks, which ideas it had, which one it took, and how to take another one or a better one. The rules about risk stay in agent.py and scope.py: whatever is picked or typed here goes through them again."""
import json, os, re, shutil, sys, threading, time
import agent, scope, teach
R, G, Y, D, B, C, X = (('\033[31m', '\033[32m', '\033[33m', '\033[2m', '\033[1m', '\033[36m', '\033[0m') if sys.stdout.isatty() and not os.environ.get('NO_COLOR') or os.environ.get('BUB_COLOR') else ('',) * 7)
HERE = os.path.dirname(os.path.abspath(__file__))
wide = lambda: max(50, min(shutil.get_terminal_size((90, 24)).columns, 120))
def cut(t, n): t = ' '.join(str(t).split()); return t if len(t) <= n else t[:n - 1] + '…'
def tidy(t): return t.replace('Library/Mobile Documents/com~apple~CloudDocs', 'iCloud').replace('Library/Mobile\\ Documents/com~apple~CloudDocs', 'iCloud')  # only in the lines about thinking, never in a command

class Thinking:
    """One line per step. The line that is being worked on moves and counts the seconds, a finished one stays."""
    NOW = dict(may='reading your sentence', wake='waking up', look='looking around', understand='understanding your sentence', read='looking for the right manual', write='thinking of a command', more='thinking of other ways')
    DONE = dict(wake='awake', look='looked', understand='understood', read='read', write='thought', more='thought')
    def __init__(self): self.name = ''; self.t = 0; self.stop = threading.Event(); self.th = None; self.live = sys.stdout.isatty(); self.extra = ''
    def draw(self):
        for k in range(10 ** 6):
            s = time.time() - self.t; sys.stdout.write(f'\r\033[K  {C}{"⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[k % 10]}{X} {self.NOW.get(self.name, self.name)}{D}{self.extra}{"" if s < 2 else f"  {s:.0f} s"}{X}'); sys.stdout.flush()
            if self.stop.wait(.12): return
    def quiet(self):
        if self.th: self.stop.set(); self.th.join(1); self.th = None; sys.stdout.write('\r\033[K'); sys.stdout.flush()
    def __call__(self, name='', done=None):
        """think(name) starts a step, think(name, 'what came out') ends it, think() ends everything."""
        if done is None:
            self.quiet()
            if name: self.name, self.t, self.extra = name, time.time(), ''; self.start()
        else:
            self.quiet()
            if done:
                rows = done if isinstance(done, list) else [done]; print(f'  {G}✓{X} {self.DONE.get(name, name):<11}{D}{cut(tidy(rows[0]), wide() - 17)}{X}')
                for r in rows[1:]: print(f'    {"":<11}{D}{cut(tidy(r), wide() - 17)}{X}')
                sys.stdout.flush()
    def start(self):
        if not self.live: return
        self.stop = threading.Event(); self.th = threading.Thread(target=self.draw, daemon=True); self.th.start()
    def note(self, text): self.extra = '  ' + text
think = Thinking()

# ---- the ideas
def ideas(final, tries, fix=lambda c: c, wrong=lambda c: '', missing=lambda c: ''):
    """[(whole command, why)]: the chosen one first, then every other idea Bub really had. tries: [(sentence, mistake it was told, answer)]. fix: the same last corrections as for the chosen one. wrong: a certain mistake, then it is not offered."""
    flat = lambda c: ' '.join(c.split()); S = {}
    for s, bad, a in tries: S.setdefault(s, []).append((bad, a))
    out = [(final, 'my last idea, and every option in it exists')]; n = len(tries); seen = {flat(final)}
    for s, T in S.items():
        T = [(b, a) for b, a in T if a and not a.startswith('ASK')]
        if not T: continue
        used = next((a for _, a in reversed(T) if fix(a) in final or a in final), None)
        if used is None:  # the chosen one got the project folder added: find it again without that
            used = next((a for _, a in reversed(T) if re.sub(r'^git ', '', fix(a)) in final), None)
            if used is None: continue
        for k, (bad, a) in enumerate(T):
            if flat(a) == flat(used): continue
            c = fix(a); u = fix(used)
            if u in final: w = final.replace(u, c, 1)
            else: w = final.replace(re.sub(r'^git ', '', u), re.sub(r'^git ', '', c), 1) if c.startswith('git ') else ''
            if not w or flat(w) in seen or wrong(w): continue
            seen.add(flat(w)); why = 'my first idea' if k == 0 else 'another idea'; odd = missing(c)
            nxt = next((b for b, _ in T[k + 1:] if b), '')
            if nxt and flat(a) in flat(nxt): why = 'dropped: ' + cut(nxt.split('failed with:')[-1].strip(' )'), 60)
            elif odd: why = 'dropped: ' + cut(odd, 60)
            if len(S) > 1: why += f' for "{cut(tidy(s), 40)}"'
            out.append((w, why))
    return out[:5]

class Pick(Exception):
    """The person takes something else than what is on the screen."""
def table(I, chosen=0):
    if len(I) < 2: return
    for k, (c, why) in enumerate(I, 1):
        on = k - 1 == chosen; print(f"  {G + B + '▸' if on else ' '} {k}{X}  {B if on else D}{c}{X}\n       {(G + 'chosen' + X + D + ': ' if on else D)}{why}{X}")
def typed(text):
    """The command in a line that can be changed: arrows, Home, End, Option with arrows for words, Ctrl-A E K U W, paste. Enter takes it, Esc stops. macOS' own line editor cannot start with a text in it."""
    import select, termios, tty, unicodedata
    if not sys.stdin.isatty(): return ''
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd); T = list(text); p = len(T); lead = '  > '; row = [0]
    def size(z): return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 0 if unicodedata.combining(c) else 1 for c in z)
    def draw():
        w = wide_now(); a = size(lead) + size(T[:p]); b = size(lead) + size(T); up = f'\033[{row[0]}A' if row[0] else ''; sys.stdout.write(f'\r{up}\033[J{C}{lead}{X}{"".join(T)}' + (' ' if b and b % w == 0 else ''))
        back = b // w - a // w; sys.stdout.write((f'\033[{back}A' if back else '') + '\r' + (f'\033[{a % w}C' if a % w else '')); row[0] = a // w; sys.stdout.flush()
    wide_now = lambda: max(20, shutil.get_terminal_size((90, 24)).columns); word = lambda d: next((k for k in (range(p - 2, 0, -1) if d < 0 else range(p + 1, len(T))) if T[k - 1] in ' /' and T[k] not in ' /'), 0 if d < 0 else len(T))
    print(f'  {D}Change it. Enter takes it, Esc stops.{X}'); buf = b''
    try:
        tty.setcbreak(fd); attr = termios.tcgetattr(fd); attr[0] &= ~termios.ICRNL; attr[3] &= ~termios.ISIG; termios.tcsetattr(fd, termios.TCSANOW, attr); draw()
        while True:
            buf += os.read(fd, 4096)
            while buf:
                if buf[:1] == b'\x1b':
                    if len(buf) == 1 and select.select([fd], [], [], .05)[0]: buf += os.read(fd, 4096)
                    m = re.match(rb'\x1b(?:\[[0-9;]*[A-Za-z~]|O[A-Za-z]|[bfBF\x7f])', buf)
                    if not m: T = []; p = 0; return ''
                    k = m[0]; buf = buf[len(k):]
                    if k in (b'\x1b[D', b'\x1bOD'): p = max(0, p - 1)
                    elif k in (b'\x1b[C', b'\x1bOC'): p = min(len(T), p + 1)
                    elif k in (b'\x1b[H', b'\x1bOH', b'\x1b[1~'): p = 0
                    elif k in (b'\x1b[F', b'\x1bOF', b'\x1b[4~'): p = len(T)
                    elif k == b'\x1b[3~': del T[p:p + 1]
                    elif k in (b'\x1bb', b'\x1b[1;3D', b'\x1b[1;5D'): p = word(-1)
                    elif k in (b'\x1bf', b'\x1b[1;3C', b'\x1b[1;5C'): p = word(1)
                    elif k == b'\x1b\x7f': q = word(-1); del T[q:p]; p = q
                    continue
                c = buf[:1]
                if c in b'\r\n': buf = b''; p = len(T); draw(); return ''.join(T).strip()
                if c == b'\x03': raise KeyboardInterrupt
                if c < b' ' or c == b'\x7f':
                    buf = buf[1:]
                    if c in b'\x7f\x08' and p: p -= 1; del T[p]
                    elif c == b'\x01': p = 0
                    elif c == b'\x05': p = len(T)
                    elif c == b'\x0b': del T[p:]
                    elif c == b'\x15': del T[:p]; p = 0
                    elif c == b'\x17': q = word(-1); del T[q:p]; p = q
                    continue
                n = 1 if c < b'\x80' else 2 if c < b'\xe0' else 3 if c < b'\xf0' else 4
                if len(buf) < n: break
                T[p:p] = list(buf[:n].decode(errors='replace')); p += 1; buf = buf[n:]
            draw()
    finally: termios.tcsetattr(fd, termios.TCSADRAIN, old); print()
def run(q, I, step, out, retry=None, more=None, menu=False, wrong=lambda c: '', never=lambda c: '', refuse=lambda c, w: None):
    """Shows the ideas, lets the person take one, and hands it to agent.finish. more(): further ideas. -> the exit code for the terminal."""
    old_read, old_ask = agent.read, agent.confirm; now = [0]; first = I[0][0]
    def read(prompt):
        a = old_read(prompt); low = a.lower()
        if low.isdigit() and 1 <= int(low) <= len(I) and int(low) - 1 != now[0]: raise Pick(int(low) - 1)
        if low == 'e': raise Pick('edit')
        if low == 'm' and more: raise Pick('more')
        return a
    def confirm(level, many):
        h = [f'{B}{", ".join(str(k + 1) for k in range(len(I)) if k != now[0])}{X}{D} another idea' if len(I) > 1 else '', f'{B}e{X}{D} change it', f'{B}m{X}{D} more ideas' if more else '']; print(f'  {D}{"   ".join(z for z in h if z)}{X}')
        return old_ask(level, None)  # None: "e" is handled here, with an editable line
    def shown(steps, looks=()):
        for s in steps:
            for i in s['info']: print(f'  {Y}{i}{X}')
            if s['note']: print(f"  {D}{s['note']}{X}")
        for l in (looks[0][0] if looks else []): print(f'  {C}{l}{X}')
    print(); table(I); agent.read, agent.confirm = read, confirm
    try:
        while True:
            try:
                if menu:
                    menu = False; a = read(f'  Which one? {B}number{X}, {B}e{X} change it{", " + B + "m" + X + " more ideas" if more else ""}, Enter keeps {now[0] + 1}: ')
                    if not a: return 12
                    if a.lower() in ('y', 'yes') or a.isdigit(): pass
                    else: print(f'  {D}Nothing was changed.{X}'); return 12
                c = I[now[0]][0]; s = dict(step(c), info=list(step(c)['info']))
                if len(I) > 1 or menu: print()
                rc = agent.finish([s], q, out, shown, retry)
                if rc in (15, 16) and c != first or rc in (15, 16) and I[now[0]][1].startswith('yours, just'): teach.keep(q, c); print(f'  {G}✓{X} {D}Remembered: for this sentence I take your command from now on. To see all: mine{X}')
                elif rc == 16: print(f'  {D}Not what you meant? Type: better{X}')
                if not never(c): save(q, I, now[0])
                return rc
            except Pick as p:
                k = p.args[0]
                if k == 'edit':
                    a = typed(I[now[0]][0])
                    if not a: print(f'  {D}Nothing was changed.{X}'); return 12
                    if w := never(a): refuse('', w); return 12  # nothing is kept or offered again
                    j = next((j for j, (c, _) in enumerate(I) if c == a), None)
                    if j is None and (bad := wrong(a)): print(f'  {Y}That cannot work: {bad}{X}'); menu = True; continue
                    if j is None: I.append((a, 'yours, just now')); j = len(I) - 1
                    now[0] = j
                elif k == 'more':
                    new = [z for z in more() if z[0] not in {c for c, _ in I}]; I += new[:4]; print()
                    if new: table(I, now[0])
                    else: print(f'  {D}Every further try gave one of these again.{X}')
                    menu = True
                else: now[0] = k
    finally: agent.read, agent.confirm = old_read, old_ask
LAST = HERE + '/.last-ideas.json'
def save(q, I, k):
    with os.fdopen(os.open(LAST, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f: json.dump(dict(q=q, ideas=I, chosen=k, at=os.getcwd()), f, ensure_ascii=False)
def last():
    try: return json.load(open(LAST))
    except (OSError, ValueError): return None
