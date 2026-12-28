# alert-relay: Alertmanager -> Hermes

Infrastructure alerts (every `critical`, plus `warning` from the Ceph / network / node / NFS /
volume / Frigate families, see the `hermes` routes in the kube-prometheus-stack HelmRelease)
are also sent to the Hermes agent, which triages them read-only in its Discord thread.
Pushover still receives them.

Path: Alertmanager -> `alert-relay` (observability ns; Python receiver + SSH forwarder
sidecar) -> SSH key `HERMES_ALERT_RELAY_SSH_KEY` -> forced command
`/usr/local/bin/alert-request` on hermes.internal (home-lab `ansible/files/hermes/alert-request`,
root-owned, deployed by `ansible/playbooks/hermes.yml`) -> Hermes webhook route
`cluster-alert` -> reply in the Discord thread.

## Limits worth knowing
- **It still depends on the cluster.** Prometheus and Alertmanager keep their volumes on Ceph
  RBD: on 2026-12-28 a node NIC at 10 Mbps stalled Ceph, and Prometheus recorded no data for
  3h40m, so no alert could fire. This path does not cover that. The Healthchecks.io Watchdog
  heartbeat does (it alerts when the pings *stop*); keep a notification on it.
- The receiver forwards one alert (name+instance+pod) at most once an hour and drops
  everything but eight sanitised fields; alert text is untrusted data to the agent.

## Debug
- Receiver pod: `kubectl -n observability logs deploy/alert-relay -c receiver`; forwarder:
  `-c forward` (ssh errors; a spooled file in `/work` is retried for 2 hours).
- On hermes: `~/.hermes/state/alert-request-seen.json` (dedupe), gateway log for the webhook.
- Rotate the key: new keypair, update Bitwarden `HERMES_ALERT_RELAY_SSH_KEY`, put the new
  public key in `ansible/playbooks/hermes.yml` and re-run it.
