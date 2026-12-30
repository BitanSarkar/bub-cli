# Testing

1. One change at a time.
2. `for t in tests/test_*.py; do python3 $t | tail -1; done` needs no model: risk rules, sandbox, screen, warnings.
3. Ask real sentences and read the commands. Never run what a model wrote outside a sandbox.
4. Judge by what a command does, not by its spelling. `df -h` and `df -h /` can both be right.
5. Keep three sets apart: sentences you improve on, sentences you check on, and an exam you touch last.
6. Write down which help a number had, and the bad numbers too.

Two ways of counting are easy to mix up. "Strict" compares with the answer word for word, "by effect" asks whether the command does the job. The same add-on has 136 strict and 164 by effect.
