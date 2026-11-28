#!/usr/bin/env bash
# Publishes the plugin and its eval scenarios to the Tessl registry with the
# signed-in tessl CLI, unless the registry already has this version. The
# registry then runs the scenarios. Arguments go to `tessl plugin publish`,
# so --dry-run runs every check and publishes nothing.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
plugin="$tmp/tessl-plugin"
python3 "$root/scripts/tessl_plugin.py" "$plugin"
version="$(jq -r .version "$plugin/.tessl-plugin/plugin.json")"
if tessl plugin info "logbrew/logbrew@$version" --json > /dev/null 2>&1; then
  echo "logbrew/logbrew@$version is already on the Tessl registry"
  exit 0
fi
tessl plugin publish "$@" "$plugin"
