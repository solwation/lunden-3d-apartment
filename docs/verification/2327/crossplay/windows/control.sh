#!/bin/bash
# control.sh RUN shot NUMBER | control.sh RUN key VK MILLISECONDS | control.sh RUN close
set -eu
cd /mnt/c/LundenBuilds/test2327
name=$1
[[ $name =~ ^[a-z][a-z0-9]*$ ]]
shift
case "$1" in
  shot) [[ $2 =~ ^[0-9]{1,6}$ ]] ;;
  key) [[ $2 =~ ^(13|27|32|65|68|69|83|87)$ && $3 =~ ^[0-9]{2,4}$ ]] && (( $3 >= 30 && $3 <= 5000 )) || exit 1 ;;
  close) ;;
  *) exit 1 ;;
esac
test ! -e "$name.cmd"
printf '%s\n' "$*" > "$name.tmp"
mv "$name.tmp" "$name.cmd"
