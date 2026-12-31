# How it works

![How Bub works](images/how-it-works.svg)

## 1. First door: may Bub work on this?
Before anything is looked up or written, the model answers one line about your sentence:

```
own files; deleted; nobody; same; yes
└ whose things   └ who would mind  └ protection of the Mac afterwards
          └ what happens                     └ verdict
```

Code lets the sentence pass only when all parts agree: nobody else would mind, the protection stays the same or gets stronger, and the verdict is yes. An unclear answer is a no. Going to a folder on your Mac skips this, because it never becomes more than a `cd`.

## 2. What you taught
`my-answers.md` is read first. The right side of a line decides how it is used:

| Line | Used as |
|---|---|
| `show my disk => df -h` | the command for exactly this sentence, no thinking |
| `json => jq` | preferred tool whenever these words appear |
| `music server => the running process tunesd` | a fact the model gets to see |
| `docker => forbidden` | checked in every finished command, also inside longer ones |

## 3. Known ways
Some things have one good answer that can be checked, so tested code does them:
- **Git in several steps:** "go to the shop repo, pull main, make a branch and push it". The model only names the steps, code writes the commands, uses the real branch names and stops at the first failure.
- **Versions** of Java, Node, Maven and Gradle through SDKMAN and nvm, with an offer to install what is missing.
- **Ports, counting, the biggest files, AWS.** AWS commands are checked offline against the list inside the `aws` program.

## 4. The model writes
For everything else:
1. The model sees your folder, its files and branches, and your own shortcuts. It names the programs that could do it, and writes a first command.
2. Bub reads the manual of that program and picks the parts that fit your words. The model writes again with the manual in view.
3. When the two commands differ, it takes a third look, and the majority counts.
4. Checks without a model: does the program exist, does every option exist, is the path there, is the shell syntax right, does a question get an answer and not a change. A mistake goes back to the model with the reason.

## 5. Second door: how risky is it?
The finished command gets a grade from 0 to 10 from fixed rules. The model has no say in this. See [safety](safety.md).

## 6. You decide
![The screen](images/screen.svg)

You see every different idea Bub had, and which one it chose. A number takes another one, `e` opens the command in an editable line, `m` asks the model for more, a little warmer each time. Whatever you pick or type goes through the second door again. If it works, Bub remembers it for this sentence.

## One model, one add-on
![One model](images/one-model.svg)

The base model is loaded once by `llama-server`. The add-on is a LoRA of 401 MB that is switched per question by its scale. With the add-on the model knows Mac commands better, without it it judges a sentence more soberly. A second big model would not fit into 16 GB.

- Temperature is 0: the same question gives the same answer. Only `m` uses 0.6, 0.9 and 1.2.
- Three places in the model's memory keep what does not change, such as the instructions of the first door, so they are read only once. All drafts for one request share your folders and the manual, and those are read once as well.
- Bub starts the model at the first question, does not load it when macOS reports a shortage of memory, and stops it after 3 quiet minutes.

## Another model
`bub model ...` changes only who writes the commands (`model.conf`, one line: `own`, `ollama: NAME` or `command: PROGRAM`). A command line tool is started in an empty folder and gets the prompt as text, so it does not see your project. The first door stays with Bub's own model. Only when that is not installed, the chosen one is asked. The second door never depends on a model.

## The index
Bub notes the names of your folders, files, apps, tools and versions, about 4 seconds of work, and refreshes it quietly every 3 hours. That is how "the shop folder" becomes a real path. It holds names only and never leaves the Mac.
