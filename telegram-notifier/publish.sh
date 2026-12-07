#!/usr/bin/env bash
set -euo pipefail

packages=(agentforge-telegram-notifier agentforge-telegram-notifier-cli agentforge-telegram-notifier-mcp)
stable_version='^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'

if [[ "$1" == qualify ]]; then
  test "$GITHUB_REPOSITORY" = AgentForge-Labs/package-releases
  test "$GITHUB_EVENT_NAME" = release
  release_id="$(jq -er 'select(.action == "published" and .sender.id == 47687438) | .release.id' "$GITHUB_EVENT_PATH")"
  [[ "$release_id" =~ ^[1-9][0-9]*$ ]]
  [[ "$GITHUB_REF" == refs/tags/telegram-notifier-v* ]]
  version="${GITHUB_REF#refs/tags/telegram-notifier-v}"
  [[ "$version" =~ $stable_version ]]
  test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
  gh api "repos/$GITHUB_REPOSITORY/branches/main" |
    jq -e --arg sha "$GITHUB_SHA" '.protected and .commit.sha == $sha' >/dev/null
  gh api "repos/$GITHUB_REPOSITORY/releases/$release_id" > "$RUNNER_TEMP/telegram-notifier-release.json"
  jq -e --arg tag "telegram-notifier-v$version" --argjson id "$release_id" \
    '.id == $id and .tag_name == $tag and .author.id == 47687438 and .immutable == true and .draft == false and .prerelease == false and (.assets | length) == 3' \
    "$RUNNER_TEMP/telegram-notifier-release.json" >/dev/null
  mkdir sealed
  for name in "${packages[@]}"; do
    file="$name-$version.tgz"
    asset="$(jq -cer --arg name "$file" '[.assets[] | select(.name == $name and .state == "uploaded" and .size > 0 and .size <= 10000000)] | select(length == 1) | .[0] | select(.digest | test("^sha256:[0-9a-f]{64}$"))' "$RUNNER_TEMP/telegram-notifier-release.json")"
    asset_id="$(jq -er '.id' <<< "$asset")"
    [[ "$asset_id" =~ ^[1-9][0-9]*$ ]]
    digest="$(jq -er '.digest | sub("^sha256:"; "")' <<< "$asset")"
    gh api -H 'Accept: application/octet-stream' "repos/$GITHUB_REPOSITORY/releases/assets/$asset_id" > "sealed/$file"
    printf '%s  %s\n' "$digest" "sealed/$file" | sha256sum --strict -c -
  done
  python3 telegram-notifier/verify.py sealed "$version" > SHA256SUMS
  echo "version=$version" >> "$GITHUB_OUTPUT"
  exit 0
fi

test "$1" = publish
[[ "$VERSION" =~ $stable_version ]]
unset NODE_AUTH_TOKEN NPM_TOKEN
export npm_config_registry=https://registry.npmjs.org/
python3 telegram-notifier/verify.py sealed "$VERSION" | cmp SHA256SUMS -
cd sealed

lookup() {
  local name="$1" code
  code="$(curl --retry 2 -sS --max-time 20 -o "$RUNNER_TEMP/telegram-notifier-npm-metadata.json" -w '%{http_code}' "https://registry.npmjs.org/@agentforge%2f${name#agentforge-}/$VERSION")"
  if [[ "$code" == 404 ]]; then return 44; fi
  if [[ "$code" != 200 ]]; then echo "Registry HTTP $code" >&2; return 75; fi
  jq -er '.dist.integrity | select(test("^sha512-[A-Za-z0-9+/]+={0,2}$"))' "$RUNNER_TEMP/telegram-notifier-npm-metadata.json"
}

declare -A digests needed
for name in "${packages[@]}"; do
  file="$name-$VERSION.tgz"
  digests[$name]="sha512-$(openssl dgst -sha512 -binary "$file" | openssl base64 -A)"
  if remote="$(lookup "$name")"; then
    test "$remote" = "${digests[$name]}"
    needed[$name]=false
  else
    status=$?
    test "$status" -eq 44
    needed[$name]=true
  fi
done

for name in "${packages[@]}"; do
  if [[ "${needed[$name]}" == true ]]; then
    npm publish "./$name-$VERSION.tgz" --access public --ignore-scripts
  fi
done

# The registry may queue a new version for scanning before it is downloadable.
# Never infer a failed publish from a short period of public 404s.
declare -A verified
for ((pass=1; pass<=31; pass++)); do
  pending=0
  for name in "${packages[@]}"; do
    [[ "${verified[$name]:-false}" == true ]] && continue
    if remote="$(lookup "$name")"; then
      if [[ "$remote" != "${digests[$name]}" ]]; then
        echo "::error::Existing $name@$VERSION has a different registry digest"
        exit 1
      fi
      verified[$name]=true
      echo "Verified $name@$VERSION"
    else
      ((pending+=1))
    fi
  done
  if [[ "$pending" == 0 ]]; then exit 0; fi
  if [[ "$pass" == 1 ]]; then echo "Waiting for $pending package version(s) to become downloadable"; fi
  if [[ "$pass" != 31 ]]; then sleep 10; fi
done
echo "::error::npm accepted publish requests, but $pending version(s) did not become verifiable within the polling window. Check registry processing before retrying."
exit 1

