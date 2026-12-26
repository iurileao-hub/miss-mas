#!/bin/sh
# Puts the committed code on both Sprites and restarts the window.
#   ops/deploy.sh ORG WINDOW_SPRITE WORKSHOP_SPRITE
# With the network locked it works offline, as long as the Sprite already has every package in uv.lock.
set -eu
org=$1 window=$2 workshop=$3
cd "$(git rev-parse --show-toplevel)"
[ -z "$(git status --porcelain)" ] || { echo "commit first: only committed code is deployed" >&2; exit 1; }

send() {
  git archive --format=tar.gz HEAD | fly sprites exec -o "$org" -s "$1" --no-port-forward --stdin -- sh -euc '
    rm -rf app.new && mkdir -p app.new data && chmod 700 data && tar -xzf - -C app.new
    mv app/.venv app.new/.venv 2>/dev/null || true
    rm -rf app.old; [ ! -d app ] || mv app app.old; mv app.new app
    cd app && { uv sync --frozen --no-dev -q --offline $0 2>/dev/null || uv sync --frozen --no-dev -q $0; }' "${2:---quiet}"
  echo "$1 $(git rev-parse --short HEAD)"
}
send "$window" & first=$!
send "$workshop" --extra=workshop
wait $first
for service in http handoff; do
  fly sprites services restart -o "$org" -s "$window" "$service" >/dev/null 2>&1 && echo "$window $service restarted" ||
    echo "$window $service is not registered yet"
done
