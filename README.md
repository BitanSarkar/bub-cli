# bub-cli

**A Mac CLI system admin.** Say what you want in plain English. Bub looks things up by itself, and asks before it changes anything. By default it runs on your Mac with its own open model and no cloud, and you can swap in any other model.

```
➜ bub, what's the biggest file in my downloads? show it in MB
876.6 MB  ./Command_Line_Tools.dmg

➜ bub switch to java 17
Using java version 17.0.11-tem in this shell.

➜ bub delete old.zip
● looks right
  Moves to the Trash 1 file (2.1 MB):
    old.zip
  mv -n old.zip ~/.Trash/
Run it? y yes, e edit, Enter stops:
```

> **Status: early.** Bub has only been used on one Mac so far. Read a command before you say yes to it.

## What Bub may do

Plain code enforces these rules, not the model.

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
| 8 | touches your safety or other people | show passwords, turn off a protection, scripts from the internet, force push | a big red box, waits for the word `yes` |
| 9 | hits everything you have | close every app, erase a USB stick, delete all your Documents | a big red box, waits for the word `yes` |
| 10 | always harmful | delete your home folder or macOS, erase the disk your Mac runs from, freeze the Mac | **always refuses** |

Anything Bub does not recognise counts as a change. The grades come from known patterns, so they cannot catch everything. Read a command before you say yes to it. You can add stricter rules in `~/.bub-cli/scope.md`.

## Install

You need a Mac with Apple silicon, 16 GB of memory, 7 GB of free disk space and [Ollama](https://ollama.com). The installer can add Ollama if you have Homebrew.

```bash
git clone https://github.com/BitanSarkar/bub-cli.git
```

```bash
zsh bub-cli/install.sh
```

It asks before every download and before it adds one line to your `~/.zshrc`. Nothing needs `sudo`.

To remove it, run `zsh ~/.bub-cli/uninstall.sh`.

## Using it

| Type | What happens |
|---|---|
| `bub ...` | ask for anything |
| `fix it should be in GB` | try the last request again |
| `learn` | save the command you just ran to Bub's guide |
| `guide` | open the guide and edit it |
| `bub update your index` | refresh what Bub knows about this Mac |

To use another word, put `export BUB_NAME=jarvis` above Bub's line in `~/.zshrc`.

## Choosing the model

Bub's own model is the default. It is made for this job and nothing leaves your Mac. If your Mac can run something bigger, or you already use another assistant, change it at any time:

| Type | What writes the commands |
|---|---|
| `bub change your model` | pick from a list of what is on your Mac |
| `bub model own` | Bub's own model |
| `bub model ollama:qwen3:8b` | any model you have in Ollama |
| `bub model claude` | Claude Code (or `bub model claude haiku` for a smaller one) |
| `bub model gemini` | Gemini, and the same for `codex`, `opencode`, `llm` and `aichat` |
| `bub model mytool` | any command that takes a prompt and prints an answer; Bub reads its `--help` to see how |

That is all you type: Bub adds the options, and warnings a tool prints never mix with its answer. If a tool needs something special, give the whole command, with `{prompt}` where the prompt belongs. The choice is saved in `~/.bub-cli/model.conf`.

- The rules above apply to every command Bub runs, whichever model wrote it. They do not control what another tool does by itself, so use its read-only or no-tools option if it has one. Bub starts it in an empty folder.
- Cloud tools get your request, file and folder names where you are, the names of the main folders in your home, branch names, the first line of a CSV file you name, and the error when a command fails. Bub says so before you switch, and on every request.
- The scores below are for Bub's own model. Other models are not measured.
- Bub still needs Ollama for its small search model.

## Privacy

Bub keeps an index of your folder and file **names**, your installed tools and their versions, in `~/.bub-cli`. It also remembers your last request, so `fix` works. It never stores what is inside your files, except that the model is shown the first line of a CSV file you name. The index refreshes in the background when it is over 3 hours old, takes a few seconds and then stops. With the default model, requests go only to Ollama on your own Mac.

## How it works

1. **Rules first.** Common things, such as "biggest files on my Mac" or switching Java versions, are handled by code.
2. **Guide.** `guide.md` has over 650 one-line entries. A near-exact match is used directly.
3. **Model.** Otherwise a 9B model writes the command. It sees the folder you are in, your folder names, git branches and matching tools from `tools.txt` that are really installed.
4. **Checks.** Code checks the command, and sends it back once if something is wrong.
5. **Scope.** The rules above decide whether it runs, waits or is refused.

The model is [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B), fine-tuned on about 37,500 terminal examples written with the help of a larger Qwen model, then blended 30/70 with the original. The blend scored better than either one alone.

## How good is it?

| Test | Right |
|---|---|
| 507 requests, run on made-up home folders | 454 (89.5%) |
| 32 requests for extra tools such as ffmpeg, gh and nvm | 27 (84%) |

The first number is flattering, because Bub was improved while looking at those requests. Unusual requests did worse, at about 64%. A typical answer takes about 3 seconds on a MacBook Air M3, and the model uses about 5 GB of memory, which is freed 2 minutes after the last question.

## Known limits

- Bub sometimes invents a detail, such as a new file name.
- It handles one request at a time, not long jobs with many steps.
- Only zsh, only macOS, only English.

## Helping out

The easiest way to help is to add a line to `bub/tools.txt` for a tool Bub does not know, or to `bub/guide.md`. Before a pull request, run:

```bash
python3 tests/test_rules.py
```

```bash
python3 tests/test_sandbox.py
```

```bash
python3 tests/test_count.py
```

```bash
python3 tests/test_folders.py
```

## License

Apache 2.0. The base model, Qwen3.5-9B, is also Apache 2.0.
