#!/bin/sh
# install_pinned.sh [--check] PINS FOLDER: puts each program that PINS names into FOLDER.
# It refuses a download whose sha256 is not the pinned one, and keeps what was there.
# A program that is there already, with the right sha256, is not downloaded again.
# With --check it downloads nothing, and fails if a program is missing or another one.
set -eu

is_check=
[ "${1:-}" != --check ] || { is_check=yes; shift; }
pins=$1
folder=$2

sum() {
  if command -v sha256sum >/dev/null; then line=$(sha256sum <"$1"); else line=$(shasum -a 256 <"$1"); fi
  printf '%s' "${line%% *}"
}

has_pinned() {
  [ -f "$folder/$1" ] && [ -x "$folder/$1" ] && [ "$(sum "$folder/$1")" = "$2" ]
}

download=
trap '[ -z "$download" ] || rm -f "$download"' EXIT
# dash leaves out the line above when a signal ends it.
trap 'exit 130' INT
trap 'exit 143' TERM

# The last line may lack its line break.
while read -r name version sha256 address rest || [ -n "$name" ]; do
  case $name in '' | '#'*) continue ;; esac
  if [ -z "$address" ] || [ -n "$rest" ]; then
    printf '%s: the line for %s needs a name, a version, a sha256 and an address\n' "$pins" "$name" >&2
    exit 1
  fi
  ! has_pinned "$name" "$sha256" || continue
  if [ -n "$is_check" ]; then
    printf '%s is not the %s that %s pins; run just install-tools\n' "$folder/$name" "$version" "$pins" >&2
    exit 1
  fi
  if [ -d "$folder/$name" ]; then
    printf '%s is a folder, and a program belongs there\n' "$folder/$name" >&2
    exit 1
  fi
  mkdir -p "$folder"
  # Beside its place, so that the move replaces the old program in one step.
  download=$(mktemp "$folder/.$name.XXXXXX")
  # file: is for the tests. A redirect may go to https only.
  curl -fsSL --proto '=https,file' --proto-redir '=https' -o "$download" "$address"
  found=$(sum "$download")
  if [ "$found" != "$sha256" ]; then
    printf '%s %s has the sha256 %s, and %s pins %s; not installed\n' "$name" "$version" "$found" "$pins" "$sha256" >&2
    exit 1
  fi
  chmod 755 "$download"
  mv -f "$download" "$folder/$name"
  download=
  printf 'installed %s %s\n' "$name" "$version"
done <"$pins"
