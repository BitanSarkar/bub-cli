# What Bub may do

| Level | What | Bub's rule |
|---|---|---|
| Look | find files, sizes, disk space, git status, ports | runs it alone; it cannot write anything or use the internet |
| Change | move, rename, zip, edit, commit, install, stop an app | shows it, waits for y |
| Risky | delete for good, sudo, force push, throw away changes | explains, waits for the word yes |
| Never | erase disks, delete home or system folders, turn off Mac security, read passwords or keys, run scripts straight from the internet | refuses and says why |

Anything Bub does not recognise counts as a change, so it waits for your yes.
The table explains the rules; changing it does nothing. The rules themselves are locked in scope.py.

## Your own extra rules

Add lines below. They can only make Bub stricter. The text is matched anywhere in the command.

- `ask: git log` means always ask first, even though it only looks
- `never: docker` means always refuse
- `private: ~/Documents/Taxes` means never open anything in there

Write your rules under this line, one per line, without the dash:

