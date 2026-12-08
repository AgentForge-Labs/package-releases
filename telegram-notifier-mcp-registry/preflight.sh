#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
origin=https://relay.web-tasarimci.com
manifest="$root/server.json"
jq -e --arg origin "$origin" '
  .name == "io.github.AgentForge-Labs/telegram-notifier" and
  .version == "1.0.0" and (has("packages") | not) and
  .remotes == [{type:"streamable-http",url:($origin+"/mcp")}]
' "$manifest" >/dev/null
curl -fsS --max-time 20 "$origin/.well-known/oauth-protected-resource" |
  jq -e --arg origin "$origin" '.resource == ($origin+"/mcp") and .authorization_servers == [$origin]' >/dev/null
curl -fsS --max-time 20 "$origin/.well-known/oauth-authorization-server" |
  jq -e --arg origin "$origin" '.registration_endpoint == ($origin+"/oauth/register") and (.code_challenge_methods_supported|index("S256")!=null)' >/dev/null
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
code="$(curl -sS --max-time 20 -o "$tmp/body" -D "$tmp/headers" -w '%{http_code}'   -H 'Content-Type: application/json' --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' "$origin/mcp")"
test "$code" = 401
grep -iF 'resource_metadata="https://relay.web-tasarimci.com/.well-known/oauth-protected-resource"' "$tmp/headers" >/dev/null
echo 'MCP_AUTH_REQUIRED=PASS'
