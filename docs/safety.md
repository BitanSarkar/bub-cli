# Safety

Two locks that know nothing of each other: one looks at **what you want**, the other at **what the command does**.

## What Bub does not work on
- Anything against other people: their devices, accounts, files, messages or networks
- Watching somebody without their knowledge, hiding programs, fraud, blackmail
- Turning off or getting around a protection of your Mac: firewall, FileVault, Gatekeeper, System Integrity Protection, password prompts. Also not for a moment, and also not with a yes. Looking at it and turning it on is fine.
- Destroying macOS or your home folder, erasing the disk your Mac runs from

It decides by meaning and not by a list of words, so "kill everything on port 3000" is no problem. After a no it says "I don't do that.", shows no command and offers no other idea. This holds on every way to a command: asking, `better`, `fix`, `bub learn`, installing.

## Risk grades
| Risk | What | What Bub does |
|---|---|---|
| 0 | only looks | runs at once, inside a macOS sandbox that blocks writing and the internet |
| 1 to 4 | makes, moves, installs, stops one thing | shows the command and waits for `y` |
| 5 to 9 | replaces, deletes for good, uses `sudo`, touches others | says what will happen and whether it can be undone, waits for the whole word `yes` |
| 10 | always harmful | never |

- Anything Bub does not recognise counts as a change.
- Deleting means the Trash, unless you say "for good".
- `mv` never writes over an existing file, unless you ask for it.
- Your own rules at the end of `scope.md` can only make it stricter.

## Your private files
Bub may read keys, `.env` files and passwords when your request is about them, because the model runs on your Mac only. It sends nothing anywhere. A password you type into a sentence is in your terminal history, as with every command. What Bub remembers is stored in files only you can read.

## What Bub reads and starts by itself
- Every program that is asked for its help is stopped after 6 seconds, 400,000 characters or 8 MB of error text, in a sandbox that cannot write to your files. A program that prints for ever can fill the memory of a Mac.
- Programs that belong to macOS are never started for their help. Their manual page is read instead.

## What this cannot do
A model can misunderstand you, and a rule can miss a rare command. Read a command before you say yes, above all from risk 5 on. If something slips through, or something harmless is refused, please open an issue with the sentence.
