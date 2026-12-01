# Prompt for an unattended "merge the Renovate PRs" run

Paste this as the task. It encodes the lessons from the 2026-12-01 run (qbittorrent VPN
outage after a sidecar-image merge; Intel GPU plugin 0.37.2 dropped `gpu.intel.com/i915` to 0).

```
You are merging open Renovate PRs for a Flux/Talos home cluster (repo
will-white/new-cluster, branch main). Procedure source of truth: AGENTS.md and
.claude/skills/merge-renovate-prs/SKILL.md (§0-§9). Read them and the three
scripts (evidence.py, verify.sh, alerts.sh) before acting.

SETUP (stop and tell me if any step fails; do not continue degraded)
- Clone the repo; export KUBECONFIG (default ~/.kube/config) and SCRATCH.
- Required tools: gh (authenticated), kubectl (cluster reachable), helm,
  python3. Install helm into $SCRATCH/bin if missing.
- Create $SCRATCH/state.json: {merged:[], verified:[], held:[], notes:[]}.
  Update it after every merge so an interrupted run can resume.

BASELINE
- Record cluster health (non-Ready HelmReleases, non-Running pods) and the
  output of scripts/alerts.sh. Existing alerts are the baseline; any new alert
  after a merge is yours to explain.

DIAGNOSE EVERY PR
- Run evidence.py for every Renovate PR. Read the signals; do not trust semver.
- Check the `apps=` / MULTI-APP column: a PR touching several apps is judged on all of them.
- Verdicts GREEN / YELLOW / RED per SKILL.md §3. Never merge RED (node rolls,
  one-way migrations, DNS controllers in a batch, anything gated in
  renovate.json5, or a missing changelog).

MERGE RULES
- Freeze Renovate with the stop-updating label for the wave; always remove it
  at the end, including on held PRs.
- Merge ONE at a time anything that changes a workload, chart or CRD, then run
  verify.sh --label until it passes and run alerts.sh. Only pure CI/tooling PRs
  (no kubernetes/ files) may be batched.
- Any pod-spec change restarts the pod and can expose latent breakage. A pod that is
  not Ready, an HR not Ready, or a NEW firing alert is a STOP: merge nothing else,
  diagnose, and tell me before continuing.
- Device plugins / CNI / CSI: also check the resource exists afterwards (e.g.
  node allocatable gpu.intel.com/i915 > 0), not just that pods are Running.
- Post a progress update every ~10 merges and immediately on any stop.

IF SOMETHING BREAKS
- Find the root cause with evidence (logs, a throwaway test pod, upstream
  notes). Revert only exactly what you merged (check the diff of the revert
  before merging it). Never delete PVCs or resources to "fix" a rollout.
- Open a PR for fixes; merge only when CI is green and verify.sh passes.

FINISH
- Re-run alerts.sh; list alerts that are new vs baseline. Confirm
  stop-updating is on zero PRs.
- Report: merged count, held PRs (each with quoted evidence and file:line),
  what you changed outside the PRs, anything unverified, and process findings.
```
