#!/usr/bin/env bash
set -euo pipefail
out=${1:?publisher output directory required}
mkdir -p "$out"
url=https://github.com/modelcontextprotocol/registry/releases/download/v1.8.23/mcp-publisher_linux_amd64.tar.gz
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
curl -fsSL --max-time 60 "$url" > "$tmp/mcp-publisher.tgz"
printf '%s  %s\n' d338561760933e87af6dfce4673b0b9e76d2bb7b954f8d090a9285a77a2d449c "$tmp/mcp-publisher.tgz" | sha256sum --strict -c -
tar -xzf "$tmp/mcp-publisher.tgz" -C "$out" mcp-publisher
