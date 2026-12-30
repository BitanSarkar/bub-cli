#!/bin/zsh -f
# Removes bub-cli. Bub's folder goes to the Trash, so your guide can still be rescued.
HOME_DIR=${BUB_HOME:-$HOME/.bub-cli}; RC=${ZDOTDIR:-$HOME}/.zshrc
read -q "?Remove bub-cli from this Mac? [y/N] " || { print "\nNothing was changed."; exit 1 }; print
[[ -f $RC ]] && python3 - $RC <<'P'
import sys
p = sys.argv[1]; old = open(p).read()
new = '\n'.join(l for l in old.split('\n') if l.strip() != '# bub-cli' and 'bub-cli/bub.zsh' not in l)
if new != old: open(p, 'w').write(new)
P
[[ -d $HOME_DIR ]] && mkdir -p ~/.Trash && mv -n $HOME_DIR ~/.Trash/bub-cli-$(date +%Y%m%d-%H%M%S)
print "Bub is gone. The models are still there. To delete them too:\n  ollama rm qwen3.5-9b-plain nomic-embed-text"
