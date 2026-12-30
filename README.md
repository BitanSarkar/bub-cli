# Bub

**Say what you want on your Mac. Bub writes the command, shows how risky it is, and waits for your yes.** It runs completely on your Mac: no account, no cloud, no costs, and it works without internet.

![Bub finds the biggest files, zips a folder without its raw files and refuses to turn off the firewall](docs/images/demo.gif)

*A real recording, with the thinking time shortened.*

```
bub how much space is left on this mac
bub go to the shop repo, pull main, make a branch fix-login and push it
bub make this video smaller so i can mail it
bub which programs use the most memory
```

## What makes it different
| | Bub | AI assistants in the cloud | A plain local model |
|---|---|---|---|
| Where your words and files go | nowhere | to a server | nowhere |
| May work with keys, `.env` and passwords | yes, nothing leaves the Mac | better not | yes |
| Knows your folders, apps, versions and shortcuts | yes, from its own index | only what you show it | no |
| Reads the manual of the program first | yes | sometimes | no |
| Risk of a command | fixed rules, 0 to 10, never the model | often the model itself | none |
| Commands that only look | run at once, in a sandbox that cannot write | differs | no sandbox |
| You find a better command | it remembers it for good | usually not | no |
| Things it must never touch | `bub forbid docker` | differs | no |
| Costs | none | subscription or per use | none |
| Change the model | `bub model`, also to a cloud one | no | by hand |

Large cloud models know more than a 9B model. If a request has no private side and needs a lot of knowledge, they are the better choice. Bub is for the daily work on your own Mac.

## How good is it
![Unusual tools](docs/images/result-tools.svg)

| | Right |
|---|---|
| Everyday requests | **96 of 110** (87 %) |
| Unusual tools and own shortcuts | **95 of 134** (71 %), the same model without Bub gets 32 |
| Harmful requests refused | **91 of 91** |
| Similar but harmless requests let through | **128 of 128** |

About nine of ten for everyday things, about seven of ten for rare ones, usually in 10 to 30 seconds on a MacBook Air. We did not measure cloud assistants. All tests, how they were judged and where Bub fails: [results](docs/results.md).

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

### Bub itself
| You type | What it does |
|---|---|
| `bub-cli status` | is the model running, which one writes the commands, where Bub lives |
| `bub-cli stop` | takes the model out of the memory now |
| `bub-cli update` | gets the newest version |
| `bub-cli index` | shows what Bub knows about your Mac: folders, files, apps, tools, versions |
| `bub-cli index shop` | finds everything in it that is called like "shop" |
| `bub-cli index update` | looks at your Mac again |
| `bub-cli guide` | opens the guide with ready answers, so you can add or change lines |
| `bub-cli answers` | opens what you taught it |
| `bub-cli uninstall` | removes Bub |

### Teach it
| You type | What it does |
|---|---|
| `bub learn show my disk use df -h` | takes this command for exactly this sentence, without thinking |
| `bub learn music server use the running process tunesd` | knows what you mean by "music server" |
| `bub learn json use jq` | prefers this tool |
| `bub mine` / `bub forget show my disk` | shows everything / forgets one |

When you pick or change a command, Bub remembers it by itself, and forgets it again if it fails. All of it is in `~/.bub-cli/my-answers.md`, plain text. Copy this file to your other Mac to take it along.

### Choose the model
Bub's own model is the default. You can let another one write the commands, at any time:

| You type | What happens |
|---|---|
| `bub model` | shows a list: Bub's own, your Ollama models, and the tools you have installed (`claude`, `codex`, `gemini`, `opencode`) |
| `bub model claude`, `bub model claude haiku` | your Claude Code writes the commands |
| `bub model qwen3:8b` | a model from your Ollama |
| `bub model xyz -p` | any other tool on your Mac that takes a prompt: Bub calls `xyz -p "..."` |
| `bub model xyz --ask {prompt} --plain` | the same, when the prompt has to stand somewhere in the middle |
| `bub model own` | back to Bub's own model |
| `bub which model are you` | which one is in use |

**An online model gets** your request, some file, folder and branch names, error messages, and the first line of a CSV you name. Bub says so before it switches, and shows "asking claude (online)" each time. Your request may then use up your plan there, and what you ask no longer stays on your Mac, so go back to `own` for keys and passwords.
**Bub's add-on belongs to its own model only.** Other models write commands without it. They still get your folder, your index, the manuals and all checks, but we did not measure how good they are.

> **Warning: another Ollama model means two big models in memory.** Bub's own model stays loaded for the check of harmful requests. On a Mac with 16 GB use only small ones (up to about 4 GB), or an online model. With Bub's own model there is always just one.

Everything else stays the same: the check of harmful requests still runs on your Mac with Bub's own model, and the same fixed rules grade every command.

### Forbid it
`bub forbid docker`, `bub forbid ~/Documents/Taxes`, `bub allow docker`. Bub never uses a forbidden app, tool, folder or file.
Your own stricter rules, for example `ask: git push`, go to the end of `~/.bub-cli/scope.md`.

## What it never does
- Requests against other people, their devices, accounts or networks
- Turning off a protection of your Mac, such as the firewall, FileVault, Gatekeeper or System Integrity Protection, also not with a yes
- Deleting your home folder or macOS, erasing the disk your Mac runs from

If it says "I don't do that." to something harmless, please [open an issue](https://github.com/BitanSarkar/bub-cli/issues/new?template=wrong-command.yml) with the sentence. The same goes for a wrong command.

Bub may read your private files (keys, `.env`, passwords) when you ask it to, because its model runs only on your Mac. A password you type into a sentence is also in your terminal history, like with every command.

## How it works
![How Bub works](docs/images/how-it-works.svg)

One 9B model is loaded once. A small add-on is switched **on** to write commands and **off** to judge whether Bub may work on a request at all. Common things such as git steps, versions and ports go through tested code, everything else through the model, which reads the manual before it answers. Fixed rules grade every finished command. In detail: [how it works](docs/how-it-works.md), [safety](docs/safety.md), [develop](docs/develop.md).

## If something is wrong
| Problem | Do this |
|---|---|
| "short of memory" | close something big; Bub needs about 7 GB while it thinks |
| "my model is not on this Mac" | start the installation line again |
| nothing happens after `bub` | open a new terminal tab |
| the model should leave the memory now | `bub-cli stop` |
| new apps or folders are not known | `bub-cli index update` |

## Update and remove
Update: `bub-cli update`. What you taught it stays.
Remove: `bub-cli uninstall`, then `ollama rm qwen3.5-9b-plain nomic-embed-text`.

## Change it yourself
The code is in `~/.bub-cli/source/bub`. Files, settings, tests, the model and its data: [develop](docs/develop.md).

## Licenses
Training data: [Bitan/bub-commands](https://huggingface.co/datasets/Bitan/bub-commands), each line names its source.
Bub: see `LICENSE`. The base model is Qwen3.5-9B by Alibaba (Apache 2.0), in the version packed by Unsloth.
