#!/bin/zsh
# push前テスト（git の関所が自動で走らせる）。キット本体の点検をそのまま使う
exec zsh "${0:A:h:h}/tests/check.sh"
