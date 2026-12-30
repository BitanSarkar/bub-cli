# Safety

![Refusing](images/refuse.svg)

- **By meaning, not by words.** "Kill everything on port 3000" is fine. The first version answered only yes or no and missed some. Asking first *whose things* and *who would mind* fixed most of it, asking *does the protection stay the same* the rest.
- **Test the other direction too.** After a later change, "go to example.net folder" was refused, because the name looks like a foreign website. Every fix needs both tests again: what must be refused and what must keep working.
- **A no ends everywhere:** no other idea, nothing through `better`, `fix`, `learn` or installing. 20 ways are tested with a stand-in model.
- **A refused command is never shown.** That would be a set of instructions.
- **Risk is decided by fixed rules**, 0 to 10, on the finished command. 0 runs in a macOS sandbox that cannot write. 5 and more need the whole word yes. 10 never runs.

## The crash
One evening of reading manuals ended in a kernel panic: a program (`yes -h`) printed without end, and the output was kept in memory. Since then every program that is started for its help is cut off after 6 seconds, 400,000 characters and 8 MB of errors, and programs of macOS are never started for their help, only their manual is read.

## Memory
16 GB hold one 9B model, not two. Bub does not load its model when macOS reports a shortage, and gives it back after 3 minutes.
