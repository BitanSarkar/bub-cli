#!/bin/zsh -f
# Installs or updates Bub with one line:
#   curl -fsSL https://raw.githubusercontent.com/BitanSarkar/bub-cli/main/get.sh | zsh
# Everything of Bub lives in ~/.bub-cli. Asks before each download. Add  -s -- --yes  after zsh to skip the questions.
main() {
  local home=${BUB_HOME:-$HOME/.bub-cli} repo=https://github.com/BitanSarkar/bub-cli.git b tty=/dev/null
  { : </dev/tty } 2>/dev/null && tty=/dev/tty
  stop() { print -P "%F{red}$1%f"; exit 1 }
  yes() { [[ $YES == 1 ]] && return 0; [[ $tty == /dev/tty ]] || return 1; local a; print -n "$1 [y/N] "; read -r a <$tty; [[ $a == [yY]* ]] }
  [[ $1 == --yes ]] && YES=1
  [[ $(uname -s) == Darwin ]] || stop "Bub only works on macOS."
  [[ $(uname -m) == arm64 ]] || stop "Bub needs a Mac with Apple Silicon (M1 or newer)."
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [[ -x $b ]] && eval "$($b shellenv)"; done
  if ! whence -p brew >/dev/null; then
    yes "Bub needs Homebrew, the usual package manager for the Mac. Install it now? It asks for your Mac password." || stop "Stopped. Nothing was changed."
    NONINTERACTIVE= /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" <$tty || stop "Homebrew was not installed."
    eval "$(/opt/homebrew/bin/brew shellenv)"
  fi
  if ! whence -p ollama >/dev/null; then yes "Install Ollama, which runs the model?" && brew install ollama || stop "Stopped. Bub needs Ollama."; fi
  whence -p git >/dev/null || stop "git is missing. Run:  xcode-select --install   then start this again."
  mkdir -p $home
  if [[ -d $home/source/.git ]]; then print "Getting the newest version"; git -C $home/source pull -q --ff-only || stop "The update did not work. If you changed files in $home/source, save them first."
  else print "Getting Bub"; git clone -q --depth 1 $repo $home/source || stop "The download did not work. Is there internet?"; fi
  BUB_HOME=$home $home/source/install.sh ${YES:+--yes} <$tty
}
main "$@"
