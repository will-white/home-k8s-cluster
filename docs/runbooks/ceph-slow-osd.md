# Slow Ceph OSD (consumer NVMe)

Alerts: `CephOSDCommitLatencyHigh`, `CephOSDCommitLatencySevere`
(`kubernetes/apps/observability/kube-prometheus-stack/app/prometheusrules/ceph-osd-latency.yaml`).

The OSDs are consumer NVMe with no power-loss protection, so a drive can fall into slow
steady-state writes while still reporting healthy SMART. One slow OSD slows every PG it is in.
With size-4 pools on 7 OSDs that reaches most of the cluster.

## What "normal" looks like (measured Dec 2026)
- `ceph osd perf` commit latency: 1-9 ms on all OSDs. Slow ones: 30-60 ms steady, 15m averages of 200-630 ms.
- `ceph tell osd.N bench` (1 GiB, 4 MiB blocks): 1 TB drives 0.7-1.6 GB/s; 250 GB drives 0.3-1 GB/s when
  healthy, 30-55 MB/s when slow. A healthy drive should never be below ~250 MB/s.
- Slow OSDs seen: osd.5 (mj04ew44) and osd.6 (mj0581rw), both 250 GB Kingston NV2. osd.1 and osd.3 (same
  model) were fine, so the model alone does not explain it.

## Already ruled out
- Fullness: every OSD is 20-33% used.
- TRIM: `bdev_enable_discard` / `bdev_async_discard` are already on cluster-wide through `configOverride`
  in `rook-ceph/cluster/helmrelease.yaml`. Note `ceph config get osd bdev_enable_discard` reads the mon
  database, not `ceph.conf`, and reports false; use `ceph tell osd.N config get bdev_enable_discard`.
  Restarting osd.5 / osd.6 with discard active did not change bench or latency.
- Network: Dec 2026 ruled in once (a node negotiated 10 Mbit, see network-link-degraded.md). Check that first.

## Triage
1. `ceph osd perf`, then `ceph tell osd.N bench` on the worst OSD and on a healthy one for comparison.
2. Check the node link first: `ping -c 300 -i 0.02 -q <node-ip>` and node NIC speed/errors.
3. SMART/temperature of the drive (wear, `warning_temp_time`, unsafe shutdowns).

## Mitigation without replacing the drive (applied Dec 2026, live in the OSDMap, not in git)
Lower primary affinity so the slow OSDs hold replicas but do not coordinate writes or serve reads:

    ceph osd primary-affinity osd.5 0.1
    ceph osd primary-affinity osd.6 0.1
    ceph osd primary-affinity osd.1 0.5
    ceph osd primary-affinity osd.3 0.5     # 1.0 (default) for osd.0, osd.2, osd.7 (the 1 TB drives)

Undo with `ceph osd primary-affinity osd.N 1`. The setting lives in the OSDMap, so it survives pod restarts but
not removing and re-adding the OSD; redo it after any rebuild.
Writes still wait for every replica, so this reduces read exposure and primary-side stalls only.

## Longer term (needs approval, see rook-ceph/CLAUDE.md "Pool changes")
- Drive replacement with power-loss-protected NVMe in the same 2280 form factor.
- Place latency-sensitive pools (CephFS metadata, RBD) on the 1 TB drives only via a CRUSH device class.
- Reduce the replicated pools from size 4 to 3 to cut write load by 25%.
