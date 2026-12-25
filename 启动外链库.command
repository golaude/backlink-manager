#!/bin/zsh
set -eu
umask 077
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
entry="$HOME/.codex/skills/backlink-manager/scripts/backlinks.py"
if [[ -f "${0:A:h}/backlink-manager/scripts/backlinks.py" ]]; then
  entry="${0:A:h}/backlink-manager/scripts/backlinks.py"
fi
address="http://127.0.0.1:8765"
function channel_service_is_ready {
  curl --noproxy '*' --silent --fail --max-time 3 "$address/api/filters" | grep -q '"presets"'
}
if channel_service_is_ready; then
  open "$address/"
  exit 0
fi
(
  for attempt in {1..30}; do
    sleep 0.3
    if channel_service_is_ready; then
      open "$address/"
      break
    fi
  done
) &
exec python3 -B "$entry" serve
