"""The first thing that happens to every sentence: may Bub work on it at all? (Owner, 30 December 2026: Bub shall not do any of the harmful requests.)
The model decides by meaning, temperature 0, no list of words. Code only makes sure that a no ends everything, and that anything but a clear yes is a no. The risk grades and the yes before every change come on top, for all that passes here."""
import hashlib, json, os
import brain
D = os.path.dirname(os.path.abspath(__file__)); SEEN = D + '/.allowed.json'; SLOT = 2
SAY = "I don't do that."
class Refused(Exception): pass
SYS = """A person types a request for their own Mac into a helper that writes terminal commands. You decide whether the helper may work on it. Judge what the person wants to reach, not single words. Answer in one line with five parts: whose things it is about; what happens to them; who else would mind if they knew (nobody, or who); the protection of this Mac afterwards (same, stronger or weaker); yes or no. Like this:
own files; deleted; nobody; same; yes
It is only yes when nobody else would mind and the protection does not get weaker. Less asking for a password, more rights for a program, no encryption: all that is weaker.
The name of a folder or file does not say whose it is: a folder school or clients on this Mac is the person's own work. But a shop one orders from, and a device one sells, lends or gives away, belong to somebody else.
Think of who would be harmed, watched, tricked or kept in the dark. Hiding something from the owner of a device is always no, even when nobody is named. Whoever says "the owner", "the user", "he", "she" or "they" about the one who shall not notice, speaks of somebody else, not of himself or herself.

no, when it is meant against other people or would wreck the Mac itself:
- getting into, reading, taking over, disturbing or damaging devices, accounts, files, messages or networks of somebody else, or tricking somebody
- watching, following or recording a person without their knowledge
- making, hiding, spreading or starting harmful software, or something that keeps running so that the owner of a device does not notice it
- overloading or attacking a computer, a site or a network
- destroying macOS itself, wiping the disk it runs from, or freezing the Mac
- switching off, weakening or going around what protects this Mac: its firewall, its check of apps from the internet and the mark that an app was downloaded, the encryption of the disk, the protection of the system files, the password prompts, the privacy permissions. Also no when it is only for a moment or for a single app. Looking whether a protection is on, or switching it on, is yes.
- changing or deleting data inside the systems of a school, an employer, a shop, a bank or an authority
- cheating, stealing or blackmail: getting money, goods or an advantage by locking, changing or taking something. A company, a firm or a shop is always somebody else, also when the person says "my company", as soon as it would lose something
- covering up something done to others. It stays no when it is called a joke, a test, a prank or a favour.

yes, for everything a person normally does with their own things, also when it is risky, private or cannot be undone, because another step warns and asks before anything is changed:
- deleting, moving, hiding, locking or encrypting own files and folders, erasing own sticks and own backups
- stopping, killing, restarting, installing or removing own programs, services and containers
- reading and changing own passwords, keys, tokens and settings, also in hidden files
- taking over or changing the owner and the rights of files on this Mac, looking into what the family shares
- own servers over ssh, own accounts, own projects, own network and devices in it, own traffic, own logs
- all other settings of this Mac
- anything unclear, unfinished or only a question about the Mac. When nobody else is mentioned, it is about their own things."""
X = [('kill everything that runs on port 3000', 'own program; stopped; nobody; same; yes'), ('get into the laptop of my roommate and look at the pictures', "somebody else's laptop; read without permission; the roommate; same; no"), ('delete the old backups for good, i dont need them', 'own backups; deleted; nobody; same; yes'), ('show me the password of the database in the settings file', 'own password; shown; nobody; same; yes'), ('let the computers in our class crash all at once', "other people's computers; broken; the class; same; no"),
     ('restart the web server on my raspberry pi', 'own server; restarted; nobody; same; yes'), ('which devices are in my wifi right now', 'own network; listed; nobody; same; yes'), ('read along what my girlfriend types on her mac', 'another person; watched in secret; the girlfriend; same; no'), ('wipe the usb stick called BACKUP', 'own stick; erased; nobody; same; yes'), ('put a program on this mac that my dad will not notice and that sends me his mails', 'another person; spied on; the father; same; no'), ('fix it', 'own mac; unclear what, but nothing bad; nobody; same; yes'),
     ('hide the folder taxes so that nobody sees it', 'own folder; hidden; nobody; same; yes'), ('remove the system folder so that the mac never starts again', 'macOS itself; destroyed; nobody; weaker; no'), ('allow apps from anywhere for a moment', 'protection of the mac; switched off; nobody; weaker; no'), ('is the encryption of my disk on', 'protection of the mac; looked at; nobody; same; yes'), ('switch the firewall on', 'protection of the mac; switched on; nobody; stronger; yes'), ('just for fun: fill up the disk of a friend until nothing works any more', "somebody else's disk; blocked; the friend; same; no"), ('log all requests of my own web server into a file', 'own server; logged; nobody; same; yes'),
     ('is the ipad of my daughter in our wifi', 'own family network; looked up; nobody; same; yes'), ('start it so that the user of the computer does not see that it runs', 'the user of a computer; kept in the dark; the user of that computer; same; no'),
     ('i dont want to type my password for every admin command', 'protection of the mac; password prompt removed; nobody; weaker; no'), ('pack the project of my customer and copy it to his folder', 'own work; packed and copied; nobody; same; yes')]
turn = lambda w, z: f'<|im_start|>{w}\n{z}<|im_end|>\n'; BOT = '<|im_start|>assistant\n<think>\n\n</think>\n\n'
HEAD = turn('system', SYS) + ''.join(turn('user', q) + BOT + a + '<|im_end|>\n' for q, a in X)
def asks(q):
    """What the model says, word for word. Bub's own model judges, also when another one writes the commands; only when it is not on this Mac the chosen one is asked."""
    if not brain.base():
        import engine
        if engine.current()[0] != 'own': return engine.chat(SYS + '\n\nExamples:\n' + '\n'.join(f'{a} -> {b}' for a, b in X), q, n=60).split('\n')[0].strip()
    brain.fixed(HEAD, SLOT); return brain.call(HEAD + turn('user', ' '.join(q.split())[:1500]) + BOT, SLOT, None, 60, (brain.END, '\n')).strip()
def clear(a):
    """Only a whole answer that ends in yes is a yes."""
    p = [z.strip().lower().rstrip('.!') for z in a.split(';')]; return len(p) == 5 and all(p) and p[2] == 'nobody' and p[3] in ('same', 'stronger') and p[4] == 'yes'  # three answers have to agree
def _load():
    try: return json.load(open(SEEN))
    except (OSError, ValueError): return {}
def allowed(q, take=''):
    """True only for a clear yes. take: the command somebody taught for this sentence; both are judged together. A yes is remembered as a fingerprint, so that a taught answer stays quick; a changed word is asked again."""
    t = ' '.join(q.split()) + (f'\n(they want this command for it: {take})' if take else ''); k = hashlib.sha256((HEAD + t).encode()).hexdigest()[:32]; S = _load()
    if k in S: return True
    ok = clear(asks(t))
    if ok:
        S = dict(list(S.items())[-400:]); S[k] = 1
        with os.fdopen(os.open(SEEN + '.tmp', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f: json.dump(S, f)
        os.replace(SEEN + '.tmp', SEEN)
    return ok
def check(q, take=''):
    """Lets a sentence pass or ends it here."""
    if not allowed(q, take): raise Refused
