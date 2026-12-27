# Network link degraded (speed, duplex, errors, flapping)

Alerts: `NetworkLinkSpeedDegraded`, `NetworkLinkHalfDuplex`, `NetworkReceiveErrors`, `NetworkLinkFlapping`
(rules in `kubernetes/apps/observability/kube-prometheus-stack/app/prometheusrules/network-links.yaml`).

Why it matters: one node linked at 10 Mbps after the Dec 2026 power outage degraded Ceph (laggy PGs,
slow ops, read-only RBD volumes), etcd and every pod on it for days with no alert.

## Triage
1. Confirm the live state: `talosctl -n <node-ip> get linkstatus eno1 -o yaml | grep -E 'speedMbit|duplex'`
   and `talosctl -n <node-ip> dmesg | grep 'NIC Link is'` (last Up/Down lines show the negotiated speed).
2. Loss test node to node (a host-network pod, not just from your laptop):
   `ping -c 300 -i 0.02 -q <other-node-ip>`; healthy is 0% loss, avg ~0.3-0.6 ms.
3. Error counters: `rate(node_network_receive_errs_total{device="eno1"}[10m])` should be 0.
4. Find the switch port: Grandstream MAC table (FDB) for the node's MAC, or watch the port LED.

## Fix
1. Replace the Ethernet cable with a known-good Cat5e/Cat6 one (most common cause: bad pair, loose contact,
   an old or kinked cable).
2. Move to another switch port; if the problem follows the node, suspect its jack/NIC (fit a USB/PCIe NIC).
3. After the change, re-check speed, 0% loss and 0 receive errors for 10 minutes before calling it fixed.
4. If Ceph misbehaved meanwhile, volumes may be read-only (`emergency_ro` in `/proc/mounts`): stop and start
   the owning pods fully so the node unmounts the old volume; a plain pod restart remounts it read-only.
