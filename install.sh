#!/bin/zsh -f
# Installs bub-cli for the current user. Nothing here needs sudo. Use --yes to skip the questions.
setopt no_nomatch; SRC=${0:A:h}; HOME_DIR=${BUB_HOME:-$HOME/.bub-cli}; RC=${ZDOTDIR:-$HOME}/.zshrc; MODEL=${BUB_MODEL:-bub-cli}
[[ $1 == --yes ]] && YES=1
ask() { [[ -n $YES ]] && return 0; read -q "?$1 [y/N] "; local r=$?; print; return $r }
stop() { print -P "%F{red}$1%f"; exit 1 }
print -P "%Bbub-cli, a Mac CLI system admin%b\n"
[[ $(uname -s) == Darwin ]] || stop "Bub only works on macOS."
[[ $(uname -m) == arm64 ]] || print "Note: this Mac has an Intel chip, so Bub will be slow."
(( $(sysctl -n hw.memsize) >= 15000000000 )) || print "Note: Bub needs about 5 GB of memory while answering. 16 GB or more is best."
xcode-select -p &>/dev/null || whence -p python3 | grep -qv '^/usr/bin' || stop "Bub needs python3. Run:  xcode-select --install   then start this again."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || stop "Bub needs Python 3.9 or newer."
if ! whence -p ollama >/dev/null; then
  whence -p brew >/dev/null || stop "Bub needs Ollama to run its model. Get it from https://ollama.com and start this again."
  ask "Bub needs Ollama to run its model. Install it with Homebrew?" && brew install ollama || stop "Stopped. Nothing was changed."
fi
curl -s -m 3 localhost:11434/api/version >/dev/null || { ollama serve &>/dev/null &!; for i in {1..40}; do sleep .3; curl -s -m 1 localhost:11434/api/version >/dev/null && break; done }

print "1/4  Models"
fetch() {  # a broken download continues where it was
  local i; for i in {1..5}; do
    ollama pull $1 && return 0
    (( i < 5 )) && { print "     The download stopped. It goes on in 5 seconds (try $((i + 1)) of 5)."; sleep ${BUB_WAIT:-5} }
  done
  print "     If the message above says that Ollama is too old:  brew upgrade ollama   (or update the Ollama app), then restart Ollama."; return 1
}
has() { ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -qx "$1\(:latest\)\{0,1\}" }
has nomic-embed-text || { ask "     Download nomic-embed-text (274 MB)? Bub uses it to find matches in its guide." && fetch nomic-embed-text || stop "Stopped. Bub needs this model." }
PARTS=(${(f)"$(grep -vE '^[[:space:]]*(#|$)' $SRC/model.txt)"}); BASE=qwen3.5-9b-plain; ADD=$HOME_DIR/brain/adapters/lora2-f16.gguf
if ! has $BASE; then
  (( $(df -k $HOME | awk 'END {print $4}') > 9000000 )) || stop "Bub's model needs 7 GB and there is not enough free space."
  ask "     Download the base model from $PARTS[1] (about 6.6 GB)?" && fetch $PARTS[1] && ollama cp $PARTS[1] $BASE && ollama rm $PARTS[1] >/dev/null || stop "The model was not installed. Start this again, it continues where it was."
fi
mkdir -p ${ADD:h}; good() { [[ -f $ADD && $(shasum -a 256 $ADD | cut -c1-64) == $PARTS[3] ]] }
if ! good; then
  ask "     Download Bub's add-on (401 MB)?" && curl -fL -C - --retry 20 --retry-delay 5 -o $ADD $PARTS[2] || stop "The add-on was not downloaded. Start this again, it continues where it was."
  good || { rm -f $ADD; stop "The add-on arrived damaged. Start this again." }
fi
print "     ready"

print "2/4  Files, in $HOME_DIR"
mkdir -p $HOME_DIR
cp -R $SRC/bub/brain $HOME_DIR/
for f in $SRC/bub/*(.); do
  [[ ${f:t} == (guide.md|scope.md|tools.txt) && -e $HOME_DIR/${f:t} ]] && ! cmp -s $f $HOME_DIR/${f:t} && { cp $f $HOME_DIR/${f:t}.new; print "     kept your ${f:t}; the new one is ${f:t}.new"; continue }
  cp $f $HOME_DIR/
done
cp $SRC/uninstall.sh $HOME_DIR/

python3 -c "import sys; sys.path.insert(0, '$HOME_DIR'); import brain; sys.exit(not brain.program())" || stop "Your Ollama does not bring llama-server along. Run:  brew install llama.cpp   then start this again."
print "3/4  Indexing this Mac (names only, never file contents, and it stays here)"
( source $HOME_DIR/bub.zsh 2>/dev/null; python3 $TH_DIR/index.py --talk; python3 $TH_DIR/helper.py warm - "" ) || stop "The index could not be built."

print "4/4  Your terminal"
if ! grep -qsF "${HOME_DIR:t}/bub.zsh" $RC; then
  LINE="[[ -f ${HOME_DIR/#$HOME/~}/bub.zsh ]] && source ${HOME_DIR/#$HOME/~}/bub.zsh"
  if ask "     Add one line to ${RC/#$HOME/~} so Bub is in every new tab?"; then print -r -- $'\n# bub-cli\n'"$LINE" >> $RC; else print "     To use Bub in a tab, run:  source ${HOME_DIR/#$HOME/~}/bub.zsh"; fi
fi
print -P "\n%F{green}Done.%f Open a new tab and type:  bub show the biggest files in my downloads"
