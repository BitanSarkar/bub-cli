# How it works

![How Bub works](images/how-it-works.svg)

One base model (Qwen3.5-9B, 4 bit) is loaded once by `brain.py`, with one LoRA add-on that is switched by its scale: **on** for writing commands, **off** for the check of harmful requests. No second model in memory, except a tiny one for search. It starts at the first question and stops after 3 quiet minutes.

1. **First door** (`refuse.py`). The model says in one line whose things it is about, what happens to them, who would mind, whether the protection of the Mac stays the same, and yes or no. Code lets it pass only when all parts agree. Anything unclear is a no.
2. **What you taught** (`teach.py`, `my-answers.md`). An exact sentence gives its command without thinking. A name becomes a fact. A forbidden thing is refused in the finished command.
3. **Known ways** (`gitsteps.py`, `versions.py`, `aws.py`, parts of `agent.py`). Common things are solved by tested code.
4. **The model writes** (`writer.py`, `learn.py`). It sees the folder, files, branches and shortcuts, writes a first command, reads the manual of the tool, and writes again. A third try decides when two differ.
5. **Second door** (`scope.py`). Fixed rules grade the finished command from 0 to 10. The model has no say here.
6. **You decide** (`screen.py`). All ideas are shown. What you pick or change goes through the second door again and is remembered.

![The screen](images/screen.svg)

Temperature is 0, so the same question gives the same answer. Only "more ideas" is warmer: 0.6, 0.9 and 1.2.
