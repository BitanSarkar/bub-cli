# Develop

## Files
| File in `bub/` | What it does |
|---|---|
| `helper.py` | the flow from sentence to command |
| `refuse.py` | first door; the instructions and examples are at the top |
| `scope.py`, `scope.md` | second door, one line per rule |
| `agent.py` | running, asking, warnings |
| `writer.py`, `learn.py`, `knowledge.py` | prompt, manuals, fitting examples |
| `gitsteps.py`, `versions.py`, `aws.py`, `decompose.py` | known ways |
| `names.py`, `index.py`, `scan.py` | the index |
| `screen.py`, `teach.py` | what you see, what you teach |
| `brain.py` | starts, switches and stops the model |

## Settings worth trying
| What | Where |
|---|---|
| How long the model stays loaded | `IDLE = 180` in `brain.py` |
| How different "more ideas" are | `warm=.6 + .3 * k` in `helper.py` |
| Words on the screen | `Thinking.NOW` and `DONE` in `screen.py` |

## Try a change
```
cd ~/.bub-cli/source            # the code; change it in bub/
for t in tests/test_*.py; do python3 $t | tail -1; done
zsh -f tests/test_install.sh     # the installer as on an empty Mac, downloads are pretended
./install.sh --yes              # take it over
```
The tests need no model and run nothing dangerous: 118 risk rules, the sandbox, the screen, warnings, folders and counting.

After a change to `refuse.py` always test both directions: what has to be refused, and what has to keep working.

## Model and data
| Part | What | Where |
|---|---|---|
| Base | Qwen3.5-9B, 4 bit (Q4_K_M), Apache 2.0 | [unsloth/Qwen3.5-9B-GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF) |
| Add-on | LoRA, 401 MB, trained on 14,428 lines | [Bitan/bub-cli-9b-GGUF](https://huggingface.co/Bitan/bub-cli-9b-GGUF) |
| Data | 11,904 training lines and 16,586 pairs that may be shared | [Bitan/bub-commands](https://huggingface.co/datasets/Bitan/bub-commands) |

The commands in the data were written by people: tldr pages, NL2SH-ALFA, Ask Different, commandlinefu and the manuals of macOS. The lines teach more than writing a command: reading a manual first, asking back when something is missing, repairing after an error message.

The add-on works best in the form it was trained with: the folder, files and branches, then the manual (`Help of X, which is installed:`), then `Request:` and the sentence. When you change the prompt, keep that form and add facts to it.

## Credits
[tldr pages](https://tldr.sh) (CC BY 4.0), [Ask Different](https://apple.stackexchange.com) (CC BY-SA 4.0), NL2SH-ALFA, commandlinefu, Qwen by Alibaba, Unsloth, llama.cpp and Ollama.
