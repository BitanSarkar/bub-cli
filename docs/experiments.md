# Experiments

## Add facts, never replace words
Real names in the sentence, a look into folders, git and the project's own tools, and only the facts that matter. No training.

![Adding facts](images/context.svg)

It got better exactly where facts had been missing. Two flaws were fixed on the project questions first, so 24 of 24 is a little flattering.

Then we let the model reword every sentence into an "exact task". It sounded right and was worse: "force kill all node processes" became "kill all processes named node", and force was gone.

![Translator](images/translator.svg)

**Lesson:** count what a perfect choice between two ways could reach (here 98 against 97) before building one.

## The add-on only knows the words it was trained with
"Files **directly** in the folder" was ignored. The word appears in 0 of 14,428 training lines. "Do not search in sub directories" worked in 15 of 16. Look into the training data before blaming the model.

## Wrong context hurts more than none
- Similar solved examples turned "what time is it and where am I" into four time zones.
- A look-up of "java home" found the app Home, and Bub wanted to change that too.
- "make a folder" was taken for a file called `make.py`.
- "database password" was taken for a project called passwordless-something.

## Finding the right tool is the bottleneck
Our exam had always handed over the manual of the right tool. We noticed it late.

![Tool](images/tool.svg)

When Bub found the tool itself, it was as good as with the hint: 98 against 99 of 130. What did not help: a hint from its own first draft (8 against 9 of 11), 18,118 solved examples as a hint (2 of 12), a search over one-line tool descriptions (right tool first in 10 of 87). The descriptions say things like "text utility". Next idea: an index that says in everyday words what each tool is for.

## Known ways still beat the model alone
A version without any fixed ways, only the model, facts and manuals, lost against the Bub that was already installed.

![Comparison](images/compare.svg)

**Lesson:** always compare with the whole thing people use today, not with one part of it, and do it early.

## Other things that brought nothing
Warmer tries with a choice (64 against 64 of 87), a big shared prompt instead of the trained form, a small extra model for rewording (not built, same problem as above).
