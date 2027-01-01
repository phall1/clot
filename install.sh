#!/bin/sh
set -eu

repo="${CLOT_REPO:-https://github.com/phall1/clot.git}"
src="${CLOT_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/clot}"
bin_dir="${CLOT_BIN_DIR:-$HOME/.local/bin}"
bin="$bin_dir/clot"

if ! command -v blood >/dev/null 2>&1; then
    echo "clot: Blood 0.0.30 must be on PATH to build clot" >&2
    exit 1
fi
if ! command -v git >/dev/null 2>&1; then
    echo "clot: git is required" >&2
    exit 1
fi

if [ -d "$src/.git" ]; then
    git -C "$src" pull --ff-only --quiet
else
    mkdir -p "$(dirname "$src")"
    git clone --depth 1 --quiet "$repo" "$src"
fi

mkdir -p "$bin_dir"
(cd "$src" && blood build --release clot.main -o "$bin")
echo "installed $bin"

case ":$PATH:" in
    *":$bin_dir:"*) ;;
    *) echo "add $bin_dir to PATH to run clot from anywhere" ;;
esac
