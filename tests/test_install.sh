#!/bin/zsh -f
# The whole installer as on a Mac without any model. Downloads are pretended: a stand-in for ollama and curl writes down what it was asked for.
# Needs Bub's add-on on this Mac (BUB_ADDON), because its checksum is really checked.
SRC=${0:A:h:h}; T=$(mktemp -d); ADDON=${BUB_ADDON:-$HOME/.bub-cli/brain/adapters/lora2-f16.gguf}; bad=0; mkdir $T/bin $T/rc; : >$T/models; : >$T/log
[[ -f $ADDON ]] || { print "skipped: no add-on on this Mac"; exit 0 }
ok() { if eval "$2"; then print "ok  $1"; else print "BAD $1"; bad=$((bad + 1)); fi }
cat >$T/bin/ollama <<X
#!/bin/zsh -f
print -r -- "ollama \$*" >>$T/log
case \$1 in
  list) print NAME; cat $T/models ;;
  pull) [[ \$2 == hf.co* && ! -f $T/broke ]] && { touch $T/broke; print "Error: connection lost"; exit 1 }; [[ -f $T/never ]] && exit 1; print -r -- "\${2}:latest" >>$T/models ;;
  cp) print -r -- "\${3}:latest" >>$T/models ;;
  rm) grep -vF -- "\$2" $T/models >$T/m2; mv $T/m2 $T/models ;;
esac
X
cat >$T/bin/curl <<X
#!/bin/zsh -f
if [[ "\$*" == *huggingface.co* ]]; then print -r -- "curl add-on" >>$T/log; while [[ \$1 != -o ]]; do shift; done; cp $ADDON \$2; else exec /usr/bin/curl "\$@"; fi
X
chmod +x $T/bin/*; run() { PATH=$T/bin:$PATH BUB_HOME=$T/home ZDOTDIR=$T/rc BUB_WAIT=0 zsh -f $SRC/install.sh --yes >$T/out 2>&1 }
run; rc=$?
ok "empty Mac: goes through to the end" '[[ $rc == 0 ]] && grep -q "Done\." $T/out'
ok "nothing is called that does not exist" '! grep -qE "command not found|not defined|no such file" $T/out'
ok "search model, base model and add-on were fetched" 'grep -q "pull nomic-embed-text" $T/log && grep -q "pull hf.co" $T/log && grep -q "curl add-on" $T/log'
ok "a broken download goes on by itself" '[[ $(grep -c "pull hf.co" $T/log) == 2 ]] && grep -q "try 2 of 5" $T/out'
ok "the base model has the name Bub looks for" 'grep -q "^qwen3.5-9b-plain:latest" $T/models && ! grep -q "^hf.co" $T/models'
ok "one line in .zshrc" '[[ $(grep -c "bub.zsh ]]" $T/rc/.zshrc) == 1 ]]'
: >$T/log; run; ok "a second time: downloads nothing, no second line" '! grep -qE "pull|curl" $T/log && [[ $(grep -c "bub.zsh ]]" $T/rc/.zshrc) == 1 ]]'
: >$T/models; touch $T/never; run; rc=$?; ok "download impossible: stops and says what to do" '[[ $rc == 1 ]] && grep -q "was not installed\|Bub needs this model" $T/out && grep -q "too old" $T/out'
(( bad )) && tail -15 $T/out; rm -rf $T; print "bad $bad"; exit $(( bad > 0 ))
