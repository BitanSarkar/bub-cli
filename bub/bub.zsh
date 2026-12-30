# bub-cli. Type:  bub what you want   then press Enter.
#   fix what you expected     try the last request again
#   better                    see Bub's ideas for the last request, take another one or change it
#   mine                      what you taught Bub
#   bub learn X use Y         teach Bub       bub forget X
#   bub forbid X              an app, tool, folder or file Bub must never use       bub allow X
#   learn [description]       save what you just ran to the guide
#   guide                     open the guide to edit it
#   bub-cli                   Bub itself: stop, status, update, index, uninstall
#   What Bub may do: scope.md. Looks run alone, changes wait for your yes.
TH_DIR=${${(%):-%x}:A:h}
export TH_GUIDE=$TH_DIR/guide.md TH_TOPICS=$TH_DIR/topics.md TH_TOOLS=$TH_DIR/installed-tools.md TH_CACHE=$TH_DIR/.cache.json TH_NAMES=$TH_DIR/.names.json TH_TOOLVEC=$TH_DIR/.tools.json TH_MODEL=${BUB_MODEL:-bub-cli}

_th_run() {  # mode, text
  local f=$(mktemp) rc
  python3 $TH_DIR/helper.py $1 $f "$2"; rc=$?
  _th_result $rc $f 0
  rm -f $f
}
_th_result() {  # exit code, file with commands, how many fixes were already tried
  local rc=$1 f=$2 line err at=$PWD st _th_var _th_old match mbegin mend MATCH MBEGIN MEND
  if (( rc == 0 )); then
    _TH_PLAN=; print -z -- "$(<$f)"          # you chose to edit it
  elif (( rc == 16 )); then
    _TH_PLAN=$(<$f); print -s -- "${(j: && :)${(@f)$(<$f)}}"   # Bub looked it up; keep the command in history
  elif (( rc == 15 )); then                  # you said yes, or it only moves to a folder
    _TH_PLAN=failed; err=$(mktemp)
    for line in "${(@f)$(<$f)}"; do
      [[ $line == cd\ * || $line == (sdk\ use|nvm\ use|history|alias|jobs|dirs|open)* ]] || print -r -- $'\e[2m'"$line"$'\e[0m'  # never print -P here: it would run $(...)
      _th_var=; [[ $line =~ '^export ([A-Za-z_][A-Za-z0-9_]*)=.*[$`]' ]] && { _th_var=$match[1]; _th_old=${(P)_th_var} }
      { eval "$line" } 2> >(tee $err >&2); st=$?
      if [[ $st == 0 && -n $_th_var && -z ${(P)_th_var} ]]; then  # export hides a failed $(...)
        st=1; export $_th_var=$_th_old; print -r -- "$_th_var came out empty, so I put the old value back." | tee -a $err
      fi
      if (( st )); then
        sleep .1; print -P "%F{red}● That did not work.%f"
        if (( $3 < 2 )); then
          print -r -- "$(<$err)" >$f
          python3 $TH_DIR/helper.py failed $f "$line"; _th_result $? $f $(( $3 + 1 ))
        fi
        rm -f $err; return
      fi
      print -s -- "$line"
    done
    rm -f $err; _TH_PLAN=$(<$f)
    [[ $_TH_PLAN == sdk\ (use|default)\ java* ]] && print -r -- "JAVA_HOME: $JAVA_HOME" && "$JAVA_HOME/bin/java" -version 2>&1 | head -1
    [[ $_TH_PLAN == (sdk\ use|nvm\ use|cd|history|alias|jobs|dirs|open)* ]] || python3 $TH_DIR/helper.py done $f "$at"
  elif (( rc == 11 )); then
    _TH_PLAN=
    read -q "?Install now? [y/N] " && { print; _th_install $f } || print "\nNothing was installed."
  fi
}
_th_install() {  # file of: command <tab> check
  local line cmd check log=$(mktemp) out=$(mktemp)
  for line in "${(@f)$(<$1)}"; do
    cmd=${line%%$'\t'*} check=${line#*$'\t'}
    print -r -- $'\e[36m'"$cmd"$'\e[0m'
    if script -q $log /bin/zsh -fc "$cmd" && eval "$check" >$out 2>/dev/null; then
      rehash; print -P "%F{green}Installed and working:%f"; print -r -- "$(<$out)"
    else
      print -P "%F{red}That did not work.%f"
      python3 $TH_DIR/helper.py diagnose $log "$cmd" && print -z -- "$(<$log)"
      break
    fi
  done
  rm -f $log $out
}
typeset -ga _TH_NAMES=(${=${(L)BUB_NAME:-bub}//[^a-z0-9 ]/})  # set BUB_NAME before loading this file to use another word, or several
typeset -gx BUB_NAME="$_TH_NAMES"
unalias fix better mine learn guide $_TH_NAMES 2>/dev/null
_th_ask() {  # the Enter key puts your words in _TH_REQ first, so quotes and ? are safe
  [[ -n $_TH_ASKED ]] || { print "Tell me what you want, like:  $_TH_NAMES[1] show my biggest files"; return 1 }
  _TH_ASKED=; _th_run plan "$_TH_REQ"
}
for _th_n in $_TH_NAMES; do functions[$_th_n]=$functions[_th_ask]; done; unset _th_n
fix() { _th_run fix "$*" }
bub-cli() {                                 # Bub itself: stop, status, update, index, guide, answers, uninstall
  case $1 in
    stop) python3 $TH_DIR/brain.py stop; print "Bub's model has left the memory. It comes back with your next question." ;;
    status)
      print "model      $(python3 $TH_DIR/brain.py state)"
      print "writes     $(grep -v '^#' $TH_DIR/model.conf 2>/dev/null | head -1 | grep . || print own)"
      print "folder     ${TH_DIR/#$HOME/~}"
      [[ -d $TH_DIR/source/.git ]] && print "version    $(git -C $TH_DIR/source log -1 --format='%h, %cd' --date=short)"
      print "learned    $(grep -c '^[^#].* => ' $TH_DIR/my-answers.md 2>/dev/null || true)" ;;
    update) curl -fsSL https://raw.githubusercontent.com/BitanSarkar/bub-cli/main/get.sh | BUB_HOME=$TH_DIR zsh -s -- ${@:2} ;;
    index) if [[ $2 == update ]]; then python3 $TH_DIR/index.py --talk; else python3 $TH_DIR/index.py --show ${@:2}; fi ;;
    guide) open -t $TH_GUIDE; print "The guide is open. One line per task:  what you want => command. Saved changes count from your next question on." ;;
    answers) [[ -f $TH_DIR/my-answers.md ]] && open -t $TH_DIR/my-answers.md || print "You have not taught Bub anything yet. Like this:  bub learn show my disk use df -h" ;;
    uninstall) BUB_HOME=$TH_DIR $TH_DIR/uninstall.sh ${@:2} ;;
    *) print "bub-cli stop        take the model out of the memory now\nbub-cli status      is the model running, which one writes, where Bub lives\nbub-cli update      get the newest version, what you taught it stays\nbub-cli index       what Bub knows about this Mac;  bub-cli index shop  finds everything called shop\nbub-cli index update  look at your folders, apps and tools again\nbub-cli guide       open the guide with its ready answers, to change it\nbub-cli answers     open what you taught it, to change it\nbub-cli uninstall   remove Bub\n\nTo ask something:   bub show the biggest files in my downloads"
       [[ -z $1 || $1 == (help|-h|--help) ]] ;;
  esac
}
better() { _th_run better "" }            # the ideas of your last request: take another one, change it, or ask for more
mine() { python3 $TH_DIR/helper.py plan /dev/null mine; [[ -f $TH_DIR/my-answers.md ]] && print -P "  %F{8}To change them by hand: open -t ${TH_DIR/#$HOME/~}/my-answers.md%f" }
guide() { open -t $TH_GUIDE }
learn() {                                   # learn X use Y: teach Bub.  learn alone: the command you just ran, for your last sentence
  local st=$?
  [[ "$*" == *' use '* || "$*" == *' => '* ]] && { _th_run plan "learn $*"; return }
  local cmd=${_TH_PLAN:-$(fc -ln -1)} head=${*:-$_TH_REQ}
  [[ $_TH_PLAN == failed || ( -z $_TH_PLAN && $st != 0 ) ]] && { print "Not saved: the last command did not succeed."; return 1 }
  [[ -z $head || -z $cmd ]] && { print "Nothing to save yet."; return 1 }
  python3 $TH_DIR/helper.py learn - "$head"$'\n'"$cmd"
}
_th_accept() {
  [[ $CONTEXT == start ]] || { zle accept-line; return }  # inside a loop, a quote or a <<EOF block: leave every line alone
  local line=$BUFFER
  [[ $BUFFER == [[:space:]]* ]] && line=${BUFFER#"${BUFFER%%[^[:space:]]*}"}  # a space before bub is fine
  local name=${${(L)line%%[[:space:]]*}%,}
  if [[ -n $name && -n ${_TH_NAMES[(r)$name]} && $line == *[[:space:]]*[^[:space:]]* && $line != *$'\n'* ]]; then
    BUFFER=$line
    typeset -g _TH_REQ=${line#*[[:space:]]}
    _TH_REQ=${_TH_REQ#"${_TH_REQ%%[^[:space:]]*}"}
    print -s -- "$line"; typeset -g _TH_ASKED=1
    BUFFER=" $name" CURSOR=$(( $#name + 1 )) POSTDISPLAY=${line[$#name + 1,-1]}  # runs only the name, but your whole sentence stays on screen
    zle .accept-line; return
  elif [[ $BUFFER == (fix|learn)' '[^\'\"]* && $BUFFER != *$'\n'* ]]; then
    BUFFER="${BUFFER%% *} ${(qq)BUFFER#* }"  # plain words, so ' and ? are safe
  elif [[ -n $BUFFER && $BUFFER != (learn|fix)* ]]; then
    _TH_PLAN=  # a different command was run since the plan
  fi
  zle accept-line
}
_th_refresh() {  # after a command, when the index is over 3 hours old: update it quietly, then stop
  local -a s; local f=$TH_DIR/.index.json
  (( EPOCHSECONDS - ${_TH_CHECKED:-0} > 300 )) || return 0
  typeset -g _TH_CHECKED=$EPOCHSECONDS
  [[ -e $f ]] && { zstat -A s +mtime $f 2>/dev/null; (( EPOCHSECONDS - ${s[1]:-0} < 10800 )) && return 0 }
  python3 $TH_DIR/index.py </dev/null &>/dev/null &!
}
zmodload zsh/datetime; zmodload -F zsh/stat b:zstat
autoload -Uz add-zsh-hook && add-zsh-hook precmd _th_refresh
zle -N _th_accept
bindkey '^M' _th_accept
