# Training

- **Base:** Qwen3.5-9B, 4 bit, the file packed by Unsloth.
- **Command add-on:** a LoRA trained on 14,428 lines, on Hugging Face as [`bub-command-lora-f16.gguf`](https://huggingface.co/Bitan/bub-cli-9b-GGUF).
- **Data:** [Bitan/bub-commands](https://huggingface.co/datasets/Bitan/bub-commands) on Hugging Face: 11,904 training lines and 16,586 pairs of request and command. The lines from commandlinefu are left out there, because that site gives no clear open license.
- **Where the lines come from:** tldr pages, commandlinefu, NL2SH-ALFA, Ask Different, manuals and settings of macOS. Commands were written by people.
- **Kinds of lines:** write a command, read a manual first, ask back when something is missing, repair after an error message.

What we learned:
- Train patterns, not names: file and folder names were replaced by many different ones, or the model learns the names.
- The form of the prompt counts. The add-on works best in exactly the form it was trained with: folder, files, manual, request.
- Do not train blindly. Most mistakes of the last weeks were missing facts or a missing tool, and better prompts fixed them without a GPU.
