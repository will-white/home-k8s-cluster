#!/bin/sh
# Submit the request find-stuck.py wrote, if it wrote one. The key's forced command on
# the hermes VM is the receiving script, so there is no remote command to name here.
set -eu
[ -s /work/request.json ] || { echo "nothing to send"; exit 0; }
exec ssh -T -i /secrets/id_ed25519 -o BatchMode=yes -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/config/known_hosts \
  -o ConnectTimeout=20 -o ConnectionAttempts=3 \
  wwhite@hermes.internal < /work/request.json
