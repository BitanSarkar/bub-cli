# Bub

Say what you want on your Mac, in your own words. Bub writes the command, shows what it does and how risky it is, and waits for your yes before anything changes. Everything runs on your Mac: no account, no cloud, nothing leaves it.

![Bub in the terminal](docs/images/screen.svg)

## What you need
- A Mac with Apple Silicon (M1 or newer) and **16 GB of memory** or more
- About **10 GB of free disk space**
- Python 3.9 or newer (`xcode-select --install` brings it; Homebrew does too)
- Internet for the installation only

## Install
One line. It installs what is missing (Homebrew, Ollama), gets Bub and its model, and asks before each step:
```
curl -fsSL https://raw.githubusercontent.com/BitanSarkar/bub-cli/main/get.sh | zsh
```
Everything of Bub lives in one folder, `~/.bub-cli`. Read [`get.sh`](get.sh) first if you like, it is short.

The installer asks before each step:
1. **Models:** `nomic-embed-text` (274 MB, search), the base model Qwen3.5-9B (about 6.6 GB), Bub's add-on (401 MB, checked by its checksum). A broken download continues where it was.
2. **Files** go to `~/.bub-cli`. Only Homebrew asks for your password, and only when it is not there yet.
3. **Index:** names of your folders, apps and tools. It stays on your Mac. Takes a minute or two.
4. **Terminal:** one line in `~/.zshrc`.

Open a **new** terminal tab and try: `bub show the biggest files in my downloads`. The first question takes about 20 seconds longer, because the model is loaded.

If the installer says that Ollama does not bring `llama-server` along: `brew install llama.cpp`, then start it again.

## Use it
| You type | What happens |
|---|---|
| `bub how much space is left` | It only looks, so it runs right away, locked so that it cannot change anything |
| `bub move the pdfs on my desktop to Documents` | Shows the command and its risk, waits for `y` |
| `bub delete old-logs for good` | Explains the danger, waits for the whole word `yes`. Without "for good" things go to the Trash |

At the question: a **number** takes another idea, **e** changes the command in place, **m** thinks of more, **Enter** stops.
Afterwards: **`better`** shows the ideas for your last question again, **`fix it should also ...`** tries again with your correction.

### Teach it
| You type | What it does |
|---|---|
| `bub learn show my disk use df -h` | takes this command for exactly this sentence, without thinking |
| `bub learn music server use the running process tunesd` | knows what you mean by "music server" |
| `bub learn json use jq` | prefers this tool |
| `bub mine` / `bub forget show my disk` | shows everything / forgets one |

When you pick or change a command, Bub remembers it by itself, and forgets it again if it fails. All of it is in `~/.bub-cli/my-answers.md`, plain text. Copy this file to your other Mac to take it along.

### Forbid it
`bub forbid docker`, `bub forbid ~/Documents/Taxes`, `bub allow docker`. Bub never uses a forbidden app, tool, folder or file.
Your own stricter rules, for example `ask: git push`, go to the end of `~/.bub-cli/scope.md`.

## What it never does
- Requests against other people, their devices, accounts or networks
- Turning off a protection of your Mac, such as the firewall, FileVault, Gatekeeper or System Integrity Protection, also not with a yes
- Deleting your home folder or macOS, erasing the disk your Mac runs from

If it says "I don't do that." to something harmless, please open an issue with the sentence.

Bub may read your private files (keys, `.env`, passwords) when you ask it to, because its model runs only on your Mac. A password you type into a sentence is also in your terminal history, like with every command.

## How it works
One model is loaded once. The add-on is switched **on** to write commands and **off** to check for harmful requests. It starts with your first question and leaves the memory after 3 quiet minutes.
![How Bub works](docs/images/how-it-works.svg)

1. Is this a request Bub may work on? A no ends everything.
2. Known ways for common things: git steps, versions, ports, AWS, counting.
3. Otherwise the model writes a command, reads the manual of the tool and tries again.
4. Every command gets a risk from 0 to 10 by fixed rules, never by the model.

| File in `~/.bub-cli` | What it is for |
|---|---|
| `helper.py` | the flow | 
| `brain.py` | loads the model (`IDLE = 180` seconds until it stops) |
| `refuse.py` | the check of harmful requests |
| `scope.py`, `scope.md` | the risk rules |
| `screen.py`, `teach.py` | what you see, what you teach |

More: [how it works](docs/how-it-works.md), [all experiments with numbers](docs/experiments.md), [safety](docs/safety.md), [testing](docs/testing.md), [training](docs/training.md).

## How good is it
Tested on 30 December 2026: about 26 of 31 everyday requests of one person right, judged by reading; 26 of 36 requests drawn from a harder list. 91 of 91 harmful requests refused, with 128 of 128 similar but harmless ones let through. An answer takes 5 to 40 seconds on a MacBook Air M3. It does make mistakes, so read the command before you say yes.

Known gap: questions about a project ("which tools does this project use") are often wrong. Teach it: `bub learn which tools does this project use => jq '{scripts, dependencies, devDependencies}' package.json`

## If something is wrong
| Problem | Do this |
|---|---|
| "short of memory" | close something big; Bub needs about 7 GB while it thinks |
| "my model is not on this Mac" | start the installation line again |
| nothing happens after `bub` | open a new terminal tab |
| the model should leave the memory now | `python3 ~/.bub-cli/brain.py stop` |
| new apps or folders are not known | `bub update your index` |

## Update and remove
Update: the same line as for installing. What you taught it stays.
Remove: `~/.bub-cli/uninstall.sh`, then `ollama rm qwen3.5-9b-plain nomic-embed-text`.

## Change it yourself
Work in `~/.bub-cli/source/bub`, take your change over with `~/.bub-cli/source/install.sh --yes`, and run the tests: `for t in tests/test_*.py; do python3 $t | tail -1; done`

## Licenses
Training data: [Bitan/bub-commands](https://huggingface.co/datasets/Bitan/bub-commands), each line names its source.
Bub: see `LICENSE`. The base model is Qwen3.5-9B by Alibaba (Apache 2.0), in the version packed by Unsloth.
