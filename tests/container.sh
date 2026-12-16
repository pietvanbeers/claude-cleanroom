#!/usr/bin/env bash
# Name:    container.sh
# Purpose: Build the template image and check the firewall in a real container.
# How:     Starts it with a short refresh interval and tries allowed and blocked
#          destinations as the vscode user. Removes container and image after.
# Usage:   bash tests/container.sh     (needs Docker and internet)
set -euo pipefail
cd "$(dirname "$0")/../tools/.template/.devcontainer"
image=cleanroom-test
name=cleanroom-test-$$
trap 'docker rm -f "$name" >/dev/null 2>&1; docker rmi "$image" >/dev/null 2>&1' EXIT

docker build -q -t "$image" . >/dev/null
docker run -d --name "$name" --cap-add=NET_ADMIN --cap-add=NET_RAW "$image" sleep 600 >/dev/null

inside() { docker exec -u vscode "$name" bash -c "$1"; }
reach() { inside "curl -s -o /dev/null --max-time 10 $1"; }
expect() {
  if "${@:2}"; then echo "ok    $1"; else echo "FAIL  $1"; exit 1; fi
}
blocked() { ! reach "$1"; }
# shellcheck disable=SC2016  # expands in the container
refresher() { inside 'p=$(cat /run/firewall-refresh.pid) && grep -qa init-firewall /proc/$p/cmdline'; }
size() { docker exec "$name" ipset list allowed | grep -c 'tcp:'; }

# REFRESH_SECONDS only passes sudo as root, so run it as root here
docker exec -e REFRESH_SECONDS=2 "$name" /usr/local/bin/init-firewall.sh
expect "allowed host is reachable" reach https://pypi.org
expect "other host is blocked" blocked https://example.com
expect "refresher keeps running" refresher

docker exec "$name" ipset flush allowed
sleep 8
expect "addresses are added again" test "$(size)" -gt 0

# With a terminal, sudo may hang up on background processes when it ends
docker exec -t -u vscode "$name" sudo /usr/local/bin/init-firewall.sh >/dev/null
sleep 2
expect "vscode can apply it again" refresher
# The [l] keeps grep from finding itself
expect "only one refresher runs" test \
  "$(docker exec "$name" bash -c 'grep -la "bin/init-firewal[l]" /proc/[0-9]*/cmdline 2>/dev/null | wc -l')" -eq 1
expect "claude is installed at the pinned version" inside \
  "claude --version | grep -qF $(sed -n 's/^ARG CLAUDE_VERSION=//p' Dockerfile)"
expect "vscode has no general sudo" inside '! sudo -n true 2>/dev/null'
