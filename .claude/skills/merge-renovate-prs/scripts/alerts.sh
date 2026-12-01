#!/usr/bin/env bash
# Active (firing/pending) Prometheus alerts, optionally narrowed to one app (SKILL.md §8).
#
#   alerts.sh [-n <namespace>] [<app>]
#
# Prints one line per alert (excluding Watchdog/InfoInhibitor). With <app>, only alerts
# having any label value containing it (pod, name, deployment, job ...). With -n, only
# alerts in that namespace (or exported_namespace). Exit 0 = none, 1 = at least one,
# 3 = Prometheus unreachable (treat as "unknown", not "clean"). Read-only: goes through
# the API server's service proxy, so no port-forward is needed.
set -uo pipefail
ns="" app=""
while [ $# -gt 0 ]; do case "$1" in -n) ns="$2"; shift 2 ;; *) app="$1"; shift ;; esac; done
root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
if [ -z "${KUBECONFIG:-}" ]; then
  if [ -f "$root/kubeconfig" ]; then export KUBECONFIG="$root/kubeconfig"
  elif [ -f "$HOME/.kube/config" ]; then export KUBECONFIG="$HOME/.kube/config"; fi
fi
raw="$(kubectl get --raw '/api/v1/namespaces/observability/services/kube-prometheus-stack-prometheus:9090/proxy/api/v1/query?query=ALERTS%7Balertname!~%22Watchdog%7CInfoInhibitor%22%7D' --request-timeout=15s 2>/dev/null)" \
  || { echo "alerts: Prometheus unreachable — cannot confirm alert state" >&2; exit 3; }
printf '%s' "$raw" | NS="$ns" APP="$app" python3 -c '
import sys, json, os
ns, app = os.environ["NS"], os.environ["APP"]
n = 0
for r in json.load(sys.stdin)["data"]["result"]:
    m = r["metric"]
    if ns and ns not in (m.get("namespace"), m.get("exported_namespace")):
        continue
    if app and not any(app in str(v) for v in m.values()):
        continue
    n += 1
    who = m.get("pod") or m.get("name") or m.get("exported_namespace") or m.get("namespace", "")
    print("\t".join([m.get("alertstate", "?"), m.get("severity", "-"), m.get("alertname", "?"), who]))
sys.exit(1 if n else 0)'
