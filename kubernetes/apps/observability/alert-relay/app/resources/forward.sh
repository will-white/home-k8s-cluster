#!/bin/sh
# Send each spooled notification to Hermes. The key's forced command on the hermes VM is
# /usr/local/bin/alert-request, so there is no remote command to name here. A file is only
# removed once Hermes accepted it; otherwise it is retried (and expires after 2 hours).
while true; do
  for f in /work/*.json; do
    [ -e "$f" ] || continue
    if ssh -T -i /secrets/id_ed25519 -o BatchMode=yes -o IdentitiesOnly=yes \
         -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/config/known_hosts \
         -o ConnectTimeout=20 wwhite@hermes.internal < "$f"; then
      rm -f "$f"
    elif [ -n "$(find "$f" -mmin +120 2>/dev/null)" ]; then
      rm -f "$f"
    fi
  done
  sleep 5
done
