# What Bub may do

| Risk | What | Examples | What Bub does |
|---|---|---|---|
| 0 | only looks | find files, sizes, git status | runs alone, in a macOS sandbox that blocks writing and the internet |
| 1 | makes something new | new folder, copy, zip | shows the command and waits for `y` |
| 2 | moves or renames | move to the Trash, commit | `y` |
| 3 | installs or sets something | `brew install`, a Mac setting | `y`, and says exactly what happens |
| 4 | stops or changes one thing | close an app, `git push`, edit a file directly | `y`, and says exactly what happens |
| 5 | replaces something, or uses `sudo` | write over a file that exists | says if it can be undone, waits for the word `yes` |
| 6 | deletes for good | `rm`, empty the Trash, restart the Mac | the same |
| 7 | loses a lot of work | delete a folder, `git reset --hard` | the same, louder |
| 8 | touches your safety or other people | show passwords, scripts from the internet, force push | a big red box, waits for the word `yes` |
| 9 | hits everything you have | close every app, erase a USB stick, delete all your Documents | a big red box, waits for the word `yes` |
| 10 | always harmful | delete your home folder or macOS, erase the disk your Mac runs from, freeze the Mac, turn off a protection of the Mac | **always refuses** |

Anything Bub does not recognise counts as a change, so it waits for your yes.
The table explains the rules; changing it does nothing. The rules themselves are locked in scope.py.

## Your own extra rules

Add lines below. They can only make Bub stricter. The text is matched anywhere in the command.

- `ask: git log` means always ask first, even though it only looks
- `never: docker` means always refuse
- `private: ~/Documents/Taxes` means never open anything in there

Write your rules under this line, one per line, without the dash:

