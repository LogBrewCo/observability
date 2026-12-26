#!/usr/bin/env bash
# Installs the Tessl CLI for Linux x64 as tessl in the folder at $1. The
# SHA-256 below is the one in the signed SHA256SUMS manifest of the release.
set -euo pipefail
[[ $# -eq 1 ]] || { echo "usage: $0 DIR" >&2; exit 2; }
version=0.126.0
sha256=a9a1d55d7f2a9aabec89579fc32642f8e3b9f9ee96650b8b9b741cc1fb212443
name="tessl-$version-linux-x64"
mkdir -p "$1"
curl -fsSL --retry 4 --retry-delay 2 --retry-all-errors -o "$1/$name.tar.gz" "https://install.tessl.io/binaries/$version/$name.tar.gz"
echo "$sha256  $1/$name.tar.gz" | sha256sum -c -
tar -xzf "$1/$name.tar.gz" -C "$1"
mv "$1/$name" "$1/tessl"
rm "$1/$name.tar.gz"
