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

CONF=$HOME_DIR/model.conf; OWN=1
[[ -f $CONF ]] && grep -qE '^(ollama|command):' $CONF && OWN=
if [[ -n $OWN && -z $YES && ! -f $CONF ]]; then
  print "Which model should write the commands?\n  1. Bub's own model: made for this, stays on your Mac, 5.8 GB (default)\n  2. Another Ollama model\n  3. Another command-line tool, such as claude (your requests leave this Mac)"
  read "PICK?Type 1, 2 or 3 [1]: "
  case $PICK in
    2) ollama list; read "V?Name of the model: "; [[ -n $V ]] || stop "Stopped."; NEW="ollama: $V"; OWN= ;;
    3) read "V?Name of the tool, for example claude: "; whence -p ${V%% *} >/dev/null || stop "${V%% *} is not installed."; NEW="command: $(cd $SRC/bub && python3 -B -c "import engine,sys; print(engine.parse('model ' + sys.argv[1])[2])" "$V")"; OWN= ;;
  esac
fi

print "1/4  Models"
has() { ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -qx "$1\(:latest\)\{0,1\}" }
has nomic-embed-text || { ask "     Download nomic-embed-text (274 MB)? Bub uses it to find matches in its guide." && ollama pull nomic-embed-text || stop "Stopped. Bub needs this model." }
if [[ $NEW == ollama:* ]] && ! has ${NEW#ollama: }; then ask "     Download ${NEW#ollama: } with Ollama?" && ollama pull ${NEW#ollama: } || stop "The model was not installed."; fi
if [[ -n $OWN ]] && ! has $MODEL; then
  FROM=${BUB_MODEL_SOURCE:-$(grep -vE '^[[:space:]]*(#|$)' $SRC/model.txt | head -1)}
  [[ -n $FROM ]] || stop "model.txt does not say where to download Bub's model from yet."
  (( $(df -k $HOME | awk 'END {print $4}') > 8000000 )) || stop "Bub's model needs 6 GB and there is not enough free space."
  ask "     Download Bub's model from $FROM (5.8 GB)?" && ollama pull $FROM && ollama cp $FROM $MODEL && ollama rm $FROM >/dev/null || stop "The model was not installed."
fi
print "     ready"

print "2/4  Files, in $HOME_DIR"
mkdir -p $HOME_DIR
for f in $SRC/bub/*; do
  [[ ${f:t} == (guide.md|scope.md|tools.txt) && -e $HOME_DIR/${f:t} ]] && ! cmp -s $f $HOME_DIR/${f:t} && { cp $f $HOME_DIR/${f:t}.new; print "     kept your ${f:t}; the new one is ${f:t}.new"; continue }
  cp $f $HOME_DIR/
done
cp $SRC/uninstall.sh $HOME_DIR/
[[ -n $NEW ]] && print -r -- $NEW > $CONF

print "3/4  Indexing this Mac (names only, never file contents, and it stays here)"
( source $HOME_DIR/bub.zsh 2>/dev/null; python3 $TH_DIR/index.py --talk; python3 $TH_DIR/helper.py warm - "" ) || stop "The index could not be built."

print "4/4  Your terminal"
if ! grep -qsF 'bub-cli/bub.zsh' $RC; then
  LINE="[[ -f ${HOME_DIR/#$HOME/~}/bub.zsh ]] && source ${HOME_DIR/#$HOME/~}/bub.zsh"
  if ask "     Add one line to ${RC/#$HOME/~} so Bub is in every new tab?"; then print -r -- $'\n# bub-cli\n'"$LINE" >> $RC; else print "     To use Bub in a tab, run:  source ${HOME_DIR/#$HOME/~}/bub.zsh"; fi
fi
print -P "\n%F{green}Done.%f Open a new tab and type:  bub show the biggest files in my downloads"
